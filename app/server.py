"""HTTP server for the C++ Code Doctor web application (standard library only)."""

from __future__ import annotations

import argparse
import json
import logging
import mimetypes
import os
import re
import sys
import threading
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import config, db, kb, llm  # noqa: E402
from app.compiler import toolchain_info  # noqa: E402
from app.pipeline import DEFAULT_VARIANT, AnalysisError, analyze  # noqa: E402

STATIC_DIR = Path(__file__).resolve().parent / "static"
logger = logging.getLogger("cpp-code-doctor")

RATE_LOCK = threading.Lock()
RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _client_ip(handler: BaseHTTPRequestHandler) -> str:
    return handler.client_address[0] if handler.client_address else "unknown"


def _rate_limit(ip: str) -> tuple[bool, int]:
    """Simple sliding-window limiter; returns (allowed, seconds_to_wait)."""
    window = 60.0
    limit = max(1, config.MAX_REQUESTS_PER_MINUTE)
    now = time.monotonic()
    with RATE_LOCK:
        q = RATE_BUCKETS[ip]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            wait = int(window - (now - q[0])) + 1
            return False, wait
        q.append(now)
        # opportunistic cleanup
        if len(RATE_BUCKETS) > 5000:
            for key in list(RATE_BUCKETS)[:2000]:
                if not RATE_BUCKETS[key] or now - RATE_BUCKETS[key][-1] > window:
                    RATE_BUCKETS.pop(key, None)
    return True, 0


class BodyTooLarge(Exception):
    pass


class Handler(BaseHTTPRequestHandler):
    server_version = "CppCodeDoctor/1.0"
    protocol_version = "HTTP/1.1"

    # ---------- helpers ----------
    def _headers(self, content_type: str, content_length: int, *, no_store: bool = False) -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(content_length))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        if no_store:
            self.send_header("Cache-Control", "no-store")
        else:
            self.send_header("Cache-Control", "public, max-age=300")

    def _send_json(self, obj: Any, status: int = 200, *, extra_headers: dict[str, str] | None = None) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._headers("application/json; charset=utf-8", len(body), no_store=True)
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_error_json(self, message: str, status: int = 400, *, detail: str = "", extra: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"error": message, "ok": False}
        if detail:
            payload["detail"] = detail[:500]
        if extra:
            payload.update(extra)
        self._send_json(payload, status=status)

    def _send_file(self, path: Path, *, no_store: bool = False) -> None:
        if not path.exists() or not path.is_file():
            self._send_error_json("Not found", status=404)
            return
        try:
            data = path.read_bytes()
        except OSError:
            self._send_error_json("无法读取文件", status=500)
            return
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        if path.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif path.suffix in {".html", ".htm"}:
            ctype = "text/html; charset=utf-8"
        elif path.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif path.suffix == ".svg":
            ctype = "image/svg+xml"
        self.send_response(200)
        self._headers(ctype, len(data), no_store=no_store)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _read_json(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Content-Length 无效")
        if length <= 0:
            return {}
        if length > config.MAX_BODY_BYTES:
            raise BodyTooLarge()
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise ValueError("请求体不是合法的 JSON") from exc
        if not isinstance(data, dict):
            raise ValueError("请求体必须是 JSON 对象")
        return data

    def _query(self) -> dict[str, list[str]]:
        parsed = urlparse(self.path)
        return parse_qs(parsed.query)

    def _path(self) -> str:
        return urlparse(self.path).path.rstrip("/") or "/"

    # ---------- GET ----------
    def do_GET(self) -> None:  # noqa: N802
        try:
            self._handle_get()
        except BrokenPipeError:
            pass
        except Exception as exc:
            logger.exception("GET %s failed", self.path)
            try:
                self._send_error_json("服务器内部错误", status=500, detail=str(exc))
            except Exception:
                pass

    def _handle_get(self) -> None:
        path = self._path()
        q = self._query()

        if path == "/":
            self._send_file(STATIC_DIR / "index.html", no_store=True)
            return
        if path in {"/review", "/review/"}:
            if not config.REVIEW_PAGE_ENABLED:
                self._send_error_json("人工评估页面未启用", status=404)
                return
            self._send_file(STATIC_DIR / "review.html", no_store=True)
            return
        if path == "/favicon.ico":
            self._send_file(STATIC_DIR / "favicon.svg")
            return
        if path == "/favicon.svg":
            self._send_file(STATIC_DIR / "favicon.svg")
            return

        if path.startswith("/static/"):
            rel = path[len("/static/") :]
            # Prevent path traversal.
            target = (STATIC_DIR / rel).resolve()
            try:
                target.relative_to(STATIC_DIR.resolve())
            except ValueError:
                self._send_error_json("Forbidden", status=403)
                return
            self._send_file(target)
            return

        if path == "/api/health":
            self._send_json(
                {
                    "ok": True,
                    "app": config.APP_NAME,
                    "version": config.APP_VERSION,
                    "llm": {
                        "provider": config.LLM_PROVIDER,
                        "model": config.DEEPSEEK_MODEL,
                        "configured": llm.is_configured(),
                        "mock": config.LLM_MOCK,
                    },
                    "compiler": toolchain_info(),
                    "counts": db.stats(),
                    "daily": {"used": db.app_runs_last_24h(), "limit": config.DAILY_LLM_LIMIT},
                    "review_enabled": config.REVIEW_PAGE_ENABLED,
                    "read_only": config.READ_ONLY_MODE,
                    "execution_enabled": not config.READ_ONLY_MODE,
                }
            )
            return

        if path == "/api/stats":
            self._send_json({"ok": True, "counts": db.stats(), "compiler": toolchain_info()})
            return

        if path == "/api/cases":
            cases = db.list_cases()
            category = (q.get("category") or [""])[0].strip()
            if category:
                cases = [c for c in cases if c.get("category") == category]
            self._send_json(
                {
                    "ok": True,
                    "count": len(cases),
                    "cases": [db.public_case(c) for c in cases],
                }
            )
            return

        m = re.fullmatch(r"/api/cases/([A-Za-z0-9_-]+)", path)
        if m:
            case = db.get_case(m.group(1))
            if not case:
                self._send_error_json("案例不存在", status=404)
                return
            self._send_json({"ok": True, "case": db.public_case(case)})
            return

        if path == "/api/runs":
            limit = _to_int((q.get("limit") or ["50"])[0], 50)
            starred_raw = (q.get("starred") or [""])[0]
            starred = None if starred_raw == "" else starred_raw in {"1", "true", "yes"}
            origin = (q.get("origin") or [""])[0].strip() or None
            variant = (q.get("variant") or [""])[0].strip() or None
            case_id = (q.get("case_id") or [""])[0].strip() or None
            full = (q.get("full") or ["0"])[0] in {"1", "true", "yes"}
            runs = db.list_runs(
                limit=limit,
                starred=starred,
                origin=origin,
                case_id=case_id,
                variant=variant,
                include_result=full,
            )
            if full:
                for r in runs:
                    r["evaluations"] = db.get_evaluations(r["id"])
            self._send_json({"ok": True, "count": len(runs), "runs": runs})
            return

        m = re.fullmatch(r"/api/runs/(\d+)", path)
        if m:
            run = db.get_run(int(m.group(1)))
            if not run:
                self._send_error_json("记录不存在", status=404)
                return
            self._send_json({"ok": True, "run": run})
            return

        if path == "/api/evaluations":
            origin = (q.get("origin") or [""])[0].strip() or None
            evaluator = (q.get("evaluator") or [""])[0].strip() or None
            rows = db.list_evaluations(origin=origin, evaluator=evaluator)
            self._send_json({"ok": True, "count": len(rows), "evaluations": rows})
            return

        if path == "/api/kb/search":
            query = (q.get("q") or [""])[0].strip()
            if not query:
                self._send_error_json("缺少查询参数 q", status=400)
                return
            results = kb.get_kb().search(query, _to_int((q.get("top_k") or ["5"])[0], 5))
            self._send_json({"ok": True, "query": query, "results": _public_sources(results)})
            return

        self._send_error_json("接口不存在", status=404)

    # ---------- POST ----------
    def do_POST(self) -> None:  # noqa: N802
        try:
            self._handle_post()
        except BrokenPipeError:
            pass
        except Exception as exc:
            logger.exception("POST %s failed", self.path)
            try:
                self._send_error_json("服务器内部错误", status=500, detail=str(exc))
            except Exception:
                pass

    def _handle_post(self) -> None:
        path = self._path()
        try:
            payload = self._read_json()
        except BodyTooLarge:
            self._send_error_json("请求体过大", status=413)
            return
        except ValueError as exc:
            self._send_error_json(str(exc), status=400)
            return

        if config.READ_ONLY_MODE:
            # Public deployment hardening: never execute visitor code or write
            # to SQLite from the public demo.  Read-only views (cases, runs,
            # review) remain available over GET.
            self._send_error_json(
                "当前为只读演示：线上代码执行与写入已关闭。",
                status=403,
                extra={"read_only": True},
            )
            return

        if path == "/api/analyze":
            self._handle_analyze(payload)
            return

        m = re.fullmatch(r"/api/runs/(\d+)/star", path)
        if m:
            run_id = int(m.group(1))
            starred = payload.get("starred") if "starred" in payload else None
            res = db.toggle_star(run_id, starred)
            if res is None:
                self._send_error_json("记录不存在", status=404)
                return
            self._send_json({"ok": True, **res})
            return

        if path == "/api/evaluate":
            self._handle_evaluate(payload)
            return

        self._send_error_json("接口不存在", status=404)

    def _handle_analyze(self, payload: dict[str, Any]) -> None:
        ip = _client_ip(self)
        allowed, wait = _rate_limit(ip)
        if not allowed:
            self._send_error_json(
                "请求过于频繁，请稍后再试。",
                status=429,
                extra={"retry_after": wait},
            )
            return
        if not config.LLM_MOCK and not config.DEEPSEEK_API_KEY:
            self._send_error_json(
                "服务尚未配置 DeepSeek API Key。请管理员在 .env 中设置 DEEPSEEK_API_KEY 后重启服务。",
                status=503,
            )
            return
        used = db.app_runs_last_24h()
        if config.DAILY_LLM_LIMIT > 0 and used >= config.DAILY_LLM_LIMIT:
            self._send_error_json(
                "今日演示次数已达上限，请明天再试。",
                status=429,
                extra={"daily_limit": config.DAILY_LLM_LIMIT},
            )
            return

        code = str(payload.get("code") or "")
        case_id = str(payload.get("case_id") or "").strip() or None
        if not code.strip() and case_id:
            case = db.get_case(case_id)
            if case:
                code = case.get("buggy_code", "")
        error_text = str(payload.get("error_text") or "")
        description = str(payload.get("description") or "")
        # Public requests always use the final (v2_full) configuration.  Ablation
        # variants are run by scripts/run_experiments.py directly against the
        # pipeline and are not exposed as a public switch.
        try:
            result = analyze(
                code,
                case_id=case_id,
                error_text=error_text,
                description=description,
                variant=DEFAULT_VARIANT,
                origin="app",
                save=True,
            )
            self._send_json({"ok": True, "result": result})
        except AnalysisError as exc:
            self._send_error_json(str(exc), status=400)
        except llm.LLMError as exc:
            status = 503 if (exc.status == 401 or not config.DEEPSEEK_API_KEY) else 502
            self._send_error_json(str(exc), status=status, detail=exc.detail)
        except Exception as exc:
            logger.exception("analyze failed")
            self._send_error_json("诊断失败，请稍后重试。", status=500, detail=str(exc))

    def _handle_evaluate(self, payload: dict[str, Any]) -> None:
        try:
            run_id = int(payload.get("run_id") or 0)
        except (TypeError, ValueError):
            self._send_error_json("run_id 无效", status=400)
            return
        if not run_id:
            self._send_error_json("缺少 run_id", status=400)
            return
        required = ["correctness", "minimality", "explanation", "learning", "safety"]
        missing = [f for f in required if payload.get(f) in (None, "")]
        if missing:
            self._send_error_json("请完成全部评分项：" + "、".join(missing), status=400)
            return
        try:
            saved = db.save_evaluation(run_id, payload)
        except ValueError as exc:
            self._send_error_json(str(exc), status=400)
            return
        self._send_json({"ok": True, "evaluation": saved})

    # ---------- misc ----------
    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        logger.info("%s - %s", self.address_string(), fmt % args)


def _to_int(value: str, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _public_sources(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in results:
        out.append(
            {
                "doc": r.get("doc"),
                "title": r.get("title"),
                "section": r.get("section"),
                "score": r.get("score"),
                "tags": r.get("tags", []),
                "content": r.get("content", ""),
            }
        )
    return out


def run_server(host: str | None = None, port: int | None = None) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    host = host or config.APP_HOST
    port = int(port or config.APP_PORT)
    db.init_db(sync=True)
    kb.get_kb(refresh=True)
    counts = db.stats()
    info = toolchain_info()
    logger.info("Knowledge base: %s docs / %s chunks", counts["kb_docs"], counts["kb_chunks"])
    logger.info("Cases: %s | Compiler: %s", counts["cases"], info)
    if config.READ_ONLY_MODE:
        logger.warning("READ_ONLY_MODE=1: 只读演示已开启；/api/analyze 与所有写接口返回 403。")
    if config.LLM_MOCK:
        logger.warning("LLM_MOCK=1: 演示模式已开启，不会调用 DeepSeek，也不会产生真实实验数据。")
    elif not config.DEEPSEEK_API_KEY:
        logger.warning("未配置 DEEPSEEK_API_KEY；/api/analyze 将返回 503，请编辑 .env 后重启。")
    else:
        logger.info("LLM: %s / %s", config.LLM_PROVIDER, config.DEEPSEEK_MODEL)
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    print(f"\n{config.APP_NAME} 已启动: http://{host}:{port}\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在停止服务...")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="C++ Code Doctor web server")
    parser.add_argument("--host", default=None, help="listen host (default: APP_HOST or 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="listen port (default: APP_PORT or 8000)")
    args = parser.parse_args()
    run_server(args.host, args.port)


if __name__ == "__main__":
    main()
