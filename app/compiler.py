"""C++ compile-and-test tool used by the C++ Code Doctor.

Design goals
------------
* Cross-platform: uses g++ on Linux/macOS and MSVC (cl.exe) on Windows.
* Deterministic: source is written to a fresh temporary directory, compiled, and
  executed against the supplied stdin/stdout test cases.
* Defensive: source is size-limited and scanned for obviously dangerous process,
  network and OS APIs; execution is time-limited and output is truncated.

The module can be used directly from Python (the experiment runner does so) or
through the HTTP API.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TMP_ROOT = ROOT / "tmp"
TMP_ROOT.mkdir(parents=True, exist_ok=True)
MSVC_ENV_FILE = ROOT / "data" / "msvc_env.json"

COMPILE_TIMEOUT = float(os.environ.get("CPP_COMPILE_TIMEOUT", "25"))
RUN_TIMEOUT = float(os.environ.get("CPP_RUN_TIMEOUT", "5"))
MAX_SOURCE_BYTES = int(os.environ.get("CPP_MAX_SOURCE_BYTES", "160000"))
MAX_SOURCE_LINES = int(os.environ.get("CPP_MAX_SOURCE_LINES", "600"))
MAX_OUTPUT_CHARS = int(os.environ.get("CPP_MAX_OUTPUT_CHARS", "20000"))

# Obvious attempts to escape the teaching sandbox.  This is a defence-in-depth
# measure, not a replacement for OS/container isolation.
BLOCK_PATTERNS: list[tuple[str, str]] = [
    ("system()", r"\b(?:std::)?system\s*\("),
    ("popen()", r"\bpopen\s*\("),
    ("fork()", r"\bfork\s*\("),
    ("exec*()", r"\bexec(?:l|le|lp|v|ve|vp|vpe)?\s*\("),
    ("socket()", r"\bsocket\s*\("),
    ("connect()", r"\bconnect\s*\("),
    ("WinExec()", r"\bWinExec\s*\("),
    ("ShellExecute()", r"\bShellExecute(?:A|W)?\s*\("),
    ("CreateProcess()", r"\bCreateProcess(?:A|W)?\s*\("),
    ("windows.h", r"#\s*include\s*[<\"](?:windows|winsock2|ws2tcpip)\.h[>\"]"),
    ("unistd/sys/net headers", r"#\s*include\s*[<\"](?:unistd|sys/|netinet/|arpa/|pthread)"),
]


SENSITIVE_ENV_RE = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)", re.IGNORECASE)


def _sanitize_env(env: dict[str, str]) -> dict[str, str]:
    """Do not pass application secrets to compiler/visitor-code subprocesses."""
    return {k: v for k, v in env.items() if not SENSITIVE_ENV_RE.search(k)}


def _decode(data: bytes) -> str:
    """Decode compiler/program output that may be UTF-8 or GBK on Windows."""
    for enc in ("utf-8", "gbk", "mbcs"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def normalize_output(text: str) -> str:
    """Canonical output comparison: ignore CRLF, trailing spaces, outer blank lines."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def scan_source(source: str) -> list[str]:
    blocked: list[str] = []
    for name, pattern in BLOCK_PATTERNS:
        if re.search(pattern, source):
            blocked.append(name)
    return blocked


def _portable_gpp() -> Path | None:
    """Bundled w64devkit g++ (used when Visual Studio's cl.exe is unavailable)."""
    candidates = [
        Path(os.environ.get("CPP_DOCTOR_GPP", "")) if os.environ.get("CPP_DOCTOR_GPP") else None,
        ROOT / "tools" / "w64devkit" / "w64devkit" / "bin" / "g++.exe",
        ROOT / "tools" / "w64devkit" / "bin" / "g++.exe",
    ]
    for c in candidates:
        if c and c.exists():
            return c
    return None


@lru_cache(maxsize=1)
def _detect_toolchain() -> dict[str, Any]:
    """Find a C++ compiler.  Cached because VS environment discovery is slow."""
    gpp = shutil.which("g++") or shutil.which("g++-13") or shutil.which("g++-12")
    if gpp:
        return {"kind": "g++", "path": gpp, "env": os.environ.copy()}
    portable = _portable_gpp()
    if portable:
        env = os.environ.copy()
        bin_dir = str(portable.parent)
        env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")
        return {"kind": "g++", "path": str(portable), "env": env}

    if os.name == "nt":
        vcvars = _find_vcvars()
        env = _capture_vs_env(vcvars)
        cl = _find_cl_from_env(env)
        if not cl and vcvars:
            # Fallback: search the standard toolchain tree next to vcvars.
            cl = _find_cl_on_disk(vcvars)
        if not cl:
            # Last resort: locate cl.exe anywhere in the Visual Studio tree and
            # reuse the captured environment (works even if vcvars batch files
            # are temporarily unavailable in a sandbox/repair state).
            cl = _find_cl_glob()
        if cl:
            return {"kind": "msvc", "path": cl, "env": env, "vcvars": vcvars}
    raise RuntimeError(
        "未找到 C++ 编译器。Linux/macOS 请安装 g++；Windows 请安装 Visual Studio 的 "
        "“使用 C++ 的桌面开发”工作负载。"
    )


def _find_vcvars() -> str | None:
    candidates: list[Path] = []
    env_path = os.environ.get("CPP_DOCTOR_VCVARS")
    if env_path:
        candidates.append(Path(env_path))
    vswhere = Path(r"C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe")
    if vswhere.exists():
        try:
            out = subprocess.run(
                [
                    str(vswhere),
                    "-latest",
                    "-products",
                    "*",
                    "-requires",
                    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                    "-property",
                    "installationPath",
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
            install = (out.stdout or "").strip().splitlines()
            if install:
                candidates.append(Path(install[0]) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat")
        except Exception:
            pass
    candidates.extend(
        [
            Path(r"C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"),
            Path(r"C:\Program Files\Microsoft Visual Studio\2022\Professional\VC\Auxiliary\Build\vcvars64.bat"),
            Path(r"C:\Program Files\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"),
            Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"),
        ]
    )
    # Also accept any "Visual Studio/<version>/<edition>" install.
    vs_root = Path(r"C:\Program Files\Microsoft Visual Studio")
    if vs_root.exists():
        for p in vs_root.glob("*/*/VC/Auxiliary/Build/vcvars64.bat"):
            candidates.append(p)
    for c in candidates:
        if c.exists():
            return str(c)
    return None


def _capture_vs_env(vcvars: str | None) -> dict[str, str]:
    """Build a Windows environment suitable for cl.exe.

    On a normal desktop ``cmd /c call vcvars64.bat && set`` works.  In some
    restricted environments a child cmd.exe is not allowed to run the batch
    file (or the batch file is temporarily missing), so a previously captured
    ``data/msvc_env.json`` is used as a fallback (only toolchain/PATH
    variables, no secrets).
    """
    env: dict[str, str] = {k.upper(): v for k, v in os.environ.items()}
    if vcvars:
        try:
            proc = subprocess.run(
                ["cmd.exe", "/d", "/c", f'call "{vcvars}" >nul 2>&1 && set'],
                capture_output=True,
                timeout=40,
                env=os.environ.copy(),
            )
            for line in _decode(proc.stdout).splitlines():
                if "=" not in line:
                    continue
                key, value = line.split("=", 1)
                if key:
                    env[key.upper()] = value
        except Exception:
            pass

    if "INCLUDE" not in env:
        try:
            import json

            saved = json.loads(MSVC_ENV_FILE.read_text(encoding="utf-8-sig"))
            for key, value in saved.items():
                env[str(key).upper()] = str(value)
        except Exception:
            pass
    # Prefer English compiler diagnostics when the language pack is available.
    env.setdefault("VSLANG", "1033")
    return env


def _find_cl_from_env(env: dict[str, str]) -> str | None:
    vt = env.get("VCToolsInstallDir") or env.get("VCINSTALLDIR")
    if vt:
        base = Path(vt)
        if base.name.lower() == "vc":
            base = base / "Tools" / "MSVC"
        candidates = list(base.glob("*/bin/Hostx64/x64/cl.exe")) + list(
            base.glob("bin/Hostx64/x64/cl.exe")
        )
        for c in candidates:
            if c.exists():
                return str(c)
    return None


def _find_cl_on_disk(vcvars: str) -> str | None:
    try:
        install = Path(vcvars).parents[3]  # .../<edition>/
        for c in install.glob("VC/Tools/MSVC/*/bin/Hostx64/x64/cl.exe"):
            return str(c)
    except Exception:
        pass
    return None


def _find_cl_glob() -> str | None:
    """Last-resort search for cl.exe in Visual Studio installations."""
    roots = [
        Path(r"C:\Program Files\Microsoft Visual Studio"),
        Path(r"C:\Program Files (x86)\Microsoft Visual Studio"),
    ]
    for root in roots:
        if not root.exists():
            continue
        for c in root.glob("**/VC/Tools/MSVC/*/bin/Hostx64/x64/cl.exe"):
            return str(c)
    return None


@lru_cache(maxsize=1)
def toolchain_info() -> dict[str, str]:
    tc = _detect_toolchain()
    return {"kind": tc["kind"], "path": str(tc["path"])}


def _run_process(
    args: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    timeout: float,
    stdin_bytes: bytes | None = None,
) -> tuple[int, bytes, bytes, bool, int]:
    """Run a process and return (returncode, stdout, stderr, timed_out, elapsed_ms)."""
    start = time.perf_counter()
    proc = subprocess.Popen(
        args,
        cwd=str(cwd),
        env=env,
        stdin=subprocess.PIPE if stdin_bytes is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    timed_out = False
    try:
        stdout, stderr = proc.communicate(input=stdin_bytes, timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        try:
            stdout, stderr = proc.communicate(timeout=2)
        except Exception:
            stdout, stderr = b"", b""
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return proc.returncode if proc.returncode is not None else -1, stdout, stderr, timed_out, elapsed_ms


def _compile_command(tc: dict[str, Any], source_name: str) -> tuple[list[str], Path]:
    if tc["kind"] == "g++":
        exe = Path("program.exe") if os.name == "nt" else Path("program")
        cmd = [
            str(tc["path"]),
            "-std=c++17",
            "-O2",
            "-pipe",
            "-finput-charset=UTF-8",
            "-o",
            str(exe),
            source_name,
        ]
        return cmd, exe
    exe = Path("program.exe")
    cmd = [
        str(tc["path"]),
        "/nologo",
        "/EHsc",
        "/std:c++17",
        "/O2",
        "/utf-8",
        f"/Fe:{exe}",
        source_name,
    ]
    return cmd, exe


def compile_and_test(
    source: str,
    tests: list[dict[str, Any]] | None = None,
    *,
    run_tests: bool = True,
    compile_timeout: float | None = None,
    run_timeout: float | None = None,
) -> dict[str, Any]:
    """Compile a C++ source string and run optional stdin/stdout tests.

    Each test is a dict with ``stdin`` (str), ``expected_stdout`` (str) and an
    optional ``name``.  Returns structured results; never raises for user-code
    errors (only for missing compiler infrastructure).
    """
    tests = tests or []
    source = source or ""
    started = time.perf_counter()
    base: dict[str, Any] = {
        "compiled": False,
        "compile_output": "",
        "compile_time_ms": 0,
        "tests": [],
        "tests_passed": 0,
        "tests_total": len(tests),
        "run_time_ms": 0,
        "blocked": [],
        "toolchain": "",
        "error": "",
    }

    if len(source.encode("utf-8", errors="replace")) > MAX_SOURCE_BYTES:
        base["error"] = f"代码过长（上限 {MAX_SOURCE_BYTES} 字节）。"
        return base
    if len(source.splitlines()) > MAX_SOURCE_LINES:
        base["error"] = f"代码行数过多（上限 {MAX_SOURCE_LINES} 行）。"
        return base
    if not source.strip():
        base["error"] = "代码为空。"
        return base

    blocked = scan_source(source)
    if blocked:
        base["blocked"] = blocked
        base["error"] = "代码包含被禁止的高风险调用：" + "、".join(blocked)
        return base

    tc = _detect_toolchain()
    base["toolchain"] = tc["kind"]
    # Some sandboxes point TMP/TEMP at an inaccessible platform directory; the
    # MSVC linker then fails with D8018 (cannot create response file).  Always
    # give compiler/linker subprocesses a writable project-local temp directory.
    # Never expose the web service's API keys/tokens to the compiler or the
    # visitor program's environment.  (Read-only mode in server.py is the
    # primary public-deployment control; this is defence in depth.)
    child_env = _sanitize_env(dict(tc["env"]))
    cltmp = TMP_ROOT / "cltmp"
    cltmp.mkdir(parents=True, exist_ok=True)
    for key in ("TMP", "TEMP", "TMPDIR"):
        child_env[key] = str(cltmp)
    # Do not use tempfile.mkdtemp here: on this Windows target it creates a
    # directory whose ACL is not writable by the sandboxed Python process.
    tmpdir = TMP_ROOT / f"run-{uuid.uuid4().hex[:12]}"
    tmpdir.mkdir(parents=True, exist_ok=False)
    try:
        source_name = "main.cpp"
        (tmpdir / source_name).write_text(source, encoding="utf-8")
        cmd, exe = _compile_command(tc, source_name)
        rc, stdout, stderr, timed_out, elapsed = _run_process(
            cmd,
            cwd=tmpdir,
            env=child_env,
            timeout=compile_timeout or COMPILE_TIMEOUT,
        )
        base["compile_time_ms"] = elapsed
        compile_text = (_decode(stdout) + "\n" + _decode(stderr)).strip()
        base["compile_output"] = compile_text[-MAX_OUTPUT_CHARS:]
        base["compile_timed_out"] = timed_out
        if timed_out:
            base["error"] = "编译超时。"
            return base
        if rc != 0 or not (tmpdir / exe).exists():
            base["error"] = "编译失败。"
            return base
        base["compiled"] = True
        if not run_tests:
            return base

        exe_path = tmpdir / exe
        for idx, t in enumerate(tests, 1):
            name = str(t.get("name") or f"测试{idx}")
            stdin_text = str(t.get("stdin", ""))
            expected = str(t.get("expected_stdout", ""))
            rc2, out_b, err_b, to2, run_ms = _run_process(
                [str(exe_path)],
                cwd=tmpdir,
                env=child_env,
                timeout=run_timeout or RUN_TIMEOUT,
                stdin_bytes=stdin_text.encode("utf-8"),
            )
            base["run_time_ms"] += run_ms
            actual_raw = _decode(out_b)
            actual = normalize_output(actual_raw)
            exp_norm = normalize_output(expected)
            passed = (not to2) and rc2 == 0 and actual == exp_norm
            base["tests"].append(
                {
                    "name": name,
                    "stdin": stdin_text,
                    "expected_stdout": exp_norm,
                    "actual_stdout": actual[:MAX_OUTPUT_CHARS],
                    "stderr": _decode(err_b)[:MAX_OUTPUT_CHARS],
                    "returncode": rc2,
                    "timed_out": to2,
                    "passed": bool(passed),
                    "run_time_ms": run_ms,
                }
            )
            if passed:
                base["tests_passed"] += 1
        base["tests_total"] = len(tests)
        return base
    finally:
        base["total_time_ms"] = int((time.perf_counter() - started) * 1000)
        shutil.rmtree(tmpdir, ignore_errors=True)
