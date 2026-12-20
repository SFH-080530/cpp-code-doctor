"""End-to-end analysis pipeline: compile -> retrieve -> LLM -> validate -> repair."""

from __future__ import annotations

import difflib
import json
import time
from typing import Any

from . import config, db, kb, llm
from .compiler import compile_and_test
from .prompts import build_initial_messages, build_repair_messages

# Variant definitions used by both the web app and the experiment runner.
VARIANTS: dict[str, dict[str, Any]] = {
    "v1_full": {
        "label": "初版 v1（提示词 v1 + 知识库 + 编译反馈）",
        "prompt_version": "v1",
        "use_rag": True,
        "use_tool": True,
        "max_repair": 0,
    },
    "v2_full": {
        "label": "优化版 v2（提示词 v2 + 知识库 + 编译反馈 + 自动修复）",
        "prompt_version": "v2",
        "use_rag": True,
        "use_tool": True,
        "max_repair": 2,
    },
    "v2_no_rag": {
        "label": "消融：去掉知识库（v2 + 编译反馈）",
        "prompt_version": "v2",
        "use_rag": False,
        "use_tool": True,
        "max_repair": 2,
    },
    "v2_no_tool": {
        "label": "消融：去掉编译反馈（v2 + 知识库）",
        "prompt_version": "v2",
        "use_rag": True,
        "use_tool": False,
        "max_repair": 0,
    },
}
DEFAULT_VARIANT = "v2_full"


class AnalysisError(RuntimeError):
    pass


def _strip_fences(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _extract_json(content: str) -> dict[str, Any] | None:
    raw = _strip_fences(content)
    candidates = [raw]
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end > start:
        candidates.append(raw[start : end + 1])
    for cand in candidates:
        try:
            obj = json.loads(cand)
        except Exception:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def _normalise_model_json(obj: dict[str, Any]) -> dict[str, Any]:
    fixed = obj.get("fixed_code") or ""
    if not isinstance(fixed, str):
        fixed = str(fixed)
    fixed = _strip_fences(fixed)
    practice = obj.get("practice")
    if isinstance(practice, dict):
        practice = {
            "question": str(practice.get("question") or "").strip(),
            "hint": str(practice.get("hint") or "").strip(),
        }
    else:
        practice = {"question": str(practice or "").strip(), "hint": ""}
    kps = obj.get("knowledge_points")
    if not isinstance(kps, list):
        kps = [str(kps)] if kps else []
    kps = [str(x).strip() for x in kps if str(x).strip()][:8]
    conf = str(obj.get("confidence") or "medium").strip().lower()
    if conf not in {"high", "medium", "low"}:
        conf = "medium"
    return {
        "diagnosis": str(obj.get("diagnosis") or "").strip(),
        "fixed_code": fixed,
        "explanation": str(obj.get("explanation") or "").strip(),
        "knowledge_points": kps,
        "practice": practice,
        "confidence": conf,
    }


def _mk_diff(old: str, new: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    old_lines = (old or "").replace("\r\n", "\n").replace("\r", "\n").splitlines()
    new_lines = (new or "").replace("\r\n", "\n").replace("\r", "\n").splitlines()
    sm = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    rows: list[dict[str, Any]] = []
    added = removed = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                rows.append({"type": "equal", "old_no": i1 + k + 1, "new_no": j1 + k + 1, "text": old_lines[i1 + k]})
        elif tag == "delete":
            for k in range(i1, i2):
                rows.append({"type": "remove", "old_no": k + 1, "new_no": None, "text": old_lines[k]})
                removed += 1
        elif tag == "insert":
            for k in range(j1, j2):
                rows.append({"type": "add", "old_no": None, "new_no": k + 1, "text": new_lines[k]})
                added += 1
        elif tag == "replace":
            for k in range(i1, i2):
                rows.append({"type": "remove", "old_no": k + 1, "new_no": None, "text": old_lines[k]})
                removed += 1
            for k in range(j1, j2):
                rows.append({"type": "add", "old_no": None, "new_no": k + 1, "text": new_lines[k]})
                added += 1
    total = max(1, len(old_lines))
    stats = {
        "added": added,
        "removed": removed,
        "changed": added + removed,
        "old_lines": len(old_lines),
        "new_lines": len(new_lines),
        "changed_ratio": round((added + removed) / total, 3),
        "similarity": round(sm.ratio(), 3),
    }
    return rows, stats


def _limit(text: str, n: int = 6000) -> str:
    text = text or ""
    return text if len(text) <= n else text[:n] + "\n...[截断]..."


def build_retrieval_evidence(result: dict[str, Any]) -> str:
    """Compact, discriminative evidence used for RAG retrieval.

    The full compile/test dump contains many generic words (测试、输入、输出) that
    would otherwise dominate BM25.  For retrieval we keep only the first compiler
    errors / failed-test names and runtime diagnostics; the model still receives
    the full evidence in the prompt.
    """
    if not result.get("compiled"):
        raw = result.get("compile_output", "") or ""
        err_lines = [
            line.strip()
            for line in raw.splitlines()
            if ("error" in line.lower() or "错误" in line)
        ]
        return "编译错误: " + " | ".join(err_lines[:3]) + "\n" + raw[:600]
    tests = result.get("tests") or []
    if not tests:
        return "编译通过，无自动化测试。"
    failed = [t for t in tests if not t.get("passed")]
    if not failed:
        return "原始代码编译通过，全部测试通过。"
    parts: list[str] = []
    for t in failed[:2]:
        parts.append(str(t.get("name", "")))
        if t.get("timed_out"):
            parts.append("运行超时")
        if t.get("returncode"):
            parts.append(f"返回码 {t.get('returncode')}")
        if t.get("stderr"):
            parts.append(str(t.get("stderr"))[:200])
    return "测试失败: " + " ; ".join(parts)


def build_retrieval_query(
    *,
    description: str,
    code: str,
    original_result: dict[str, Any],
    error_text: str = "",
    focus_tags: list[str] | None = None,
) -> str:
    """Build the BM25 query for one diagnosis.

    * compact compiler/test evidence (not the full dump);
    * description + first 4000 chars of code;
    * optional case knowledge tags, repeated for emphasis;
    * user-supplied error text.
    """
    evidence = build_retrieval_evidence(original_result)
    query_parts = [description, code[:4000], evidence, error_text[:1000]]
    tags = " ".join(focus_tags or [])
    if tags:
        query_parts.append((tags + " ") * 2)
    return "\n".join(query_parts)


def format_compile_context(result: dict[str, Any]) -> str:
    """Human-readable summary of compile/test results for the prompt."""
    if not result.get("compiled"):
        out = "编译失败。\n编译器输出：\n" + _limit(result.get("compile_output", ""), 5000)
        if result.get("error"):
            out += "\n" + str(result["error"])
        return out
    lines = ["编译成功。"]
    tests = result.get("tests") or []
    if not tests:
        lines.append("未提供自动化测试用例（仅完成了编译检查）。")
        return "\n".join(lines)
    lines.append(f"自动化测试：{result.get('tests_passed', 0)}/{len(tests)} 通过。")
    for i, t in enumerate(tests, 1):
        status = "通过" if t.get("passed") else "失败"
        lines.append(
            f"- 测试{i}（{t.get('name','')}）：{status}；"
            f"输入={t.get('stdin','')!r}；期望输出={t.get('expected_stdout','')!r}；"
            f"实际输出={t.get('actual_stdout','')!r}；返回码={t.get('returncode')}"
            + ("；运行超时" if t.get("timed_out") else "")
        )
        if t.get("stderr"):
            lines.append("  stderr: " + _limit(str(t.get("stderr")), 500))
    return "\n".join(lines)


def _mock_model_response(case: dict[str, Any] | None, code: str, description: str) -> str:
    fixed = (case or {}).get("reference_fix") or code
    title = (case or {}).get("title") or "自由代码"
    payload = {
        "diagnosis": f"【演示模式】未调用 DeepSeek。当前展示的是用于界面联调的占位诊断：{title}。",
        "fixed_code": fixed,
        "explanation": "这是 LLM_MOCK=1 时的演示内容，不代表真实模型输出，也不会用于报告中的实验数据。",
        "knowledge_points": ["演示模式", "请配置 DEEPSEEK_API_KEY"],
        "practice": {"question": "请配置真实 DeepSeek API Key 后再进行诊断。", "hint": "编辑项目根目录 .env"},
        "confidence": "low",
    }
    return json.dumps(payload, ensure_ascii=False)


def _call_model(
    messages: list[dict[str, str]],
    *,
    prompt_version: str,
    case: dict[str, Any] | None,
    code: str,
    description: str,
) -> tuple[str, dict[str, Any]]:
    if config.LLM_MOCK:
        content = _mock_model_response(case, code, description)
        return content, {"model": "mock", "usage": {"input": 0, "output": 0, "total": 0}, "latency_ms": 0}
    resp = llm.chat(messages)
    return resp.get("content", ""), resp


def _format_retry(
    messages: list[dict[str, str]], raw_content: str, *, prompt_version: str
) -> tuple[dict[str, Any] | None, str, dict[str, Any]]:
    """One extra call if the model did not return valid JSON."""
    follow = [
        {"role": "assistant", "content": raw_content[:12000]},
        {
            "role": "user",
            "content": (
                "你上面的输出不是合法 JSON。请只输出一个合法 JSON 对象，字段为 "
                "diagnosis、fixed_code、explanation、knowledge_points、practice、confidence；"
                "不要输出 Markdown 代码围栏或任何额外文字。fixed_code 必须是完整可编译代码。"
            ),
        },
    ]
    resp = llm.chat(messages + follow)
    obj = _extract_json(resp["content"])
    return (_normalise_model_json(obj) if obj else None), resp["content"], resp


def analyze(
    code: str,
    *,
    case_id: str | None = None,
    error_text: str = "",
    description: str = "",
    variant: str = DEFAULT_VARIANT,
    origin: str = "app",
    save: bool = True,
    model: str | None = None,
) -> dict[str, Any]:
    """Run the full pipeline for one code snippet / case.

    Raises AnalysisError for bad input and llm.LLMError for API problems.
    """
    variant = variant if variant in VARIANTS else DEFAULT_VARIANT
    vspec = VARIANTS[variant]
    code = (code or "").strip("\ufeff")
    if not code.strip():
        raise AnalysisError("请先输入 C++ 代码。")
    if len(code) > config.MAX_CODE_CHARS:
        raise AnalysisError(f"代码过长，最多支持 {config.MAX_CODE_CHARS} 个字符。")
    error_text = (error_text or "").strip()
    if len(error_text) > config.MAX_ERROR_CHARS:
        error_text = error_text[: config.MAX_ERROR_CHARS]

    case: dict[str, Any] | None = None
    if case_id:
        case = db.get_case(case_id)
        if not case:
            raise AnalysisError(f"案例 {case_id} 不存在。")
        if not description.strip():
            description = case.get("description", "")
        tests = case.get("tests", [])
        title = case.get("title") or "案例"
    else:
        tests = []
        title = (description.strip().splitlines()[0][:60] if description.strip() else "自由代码诊断")

    started = time.perf_counter()
    # The original code is always compiled so we know the baseline and can feed
    # real compiler/test evidence to the model.  In the no-tool ablation it is
    # still measured, just not shown to the model and not used for repair.
    original = compile_and_test(code, tests)
    compile_context = format_compile_context(original)

    # Retrieval query: description + code + compact real compiler/test evidence +
    # user error + case knowledge tags (if any).  The method document
    # (15_minimal_fix) is kept in the KB but excluded from technical retrieval so
    # that generic words such as "编译/测试/修改" do not crowd out C++ concepts.
    sources: list[dict[str, Any]] = []
    if vspec["use_rag"]:
        query = build_retrieval_query(
            description=description,
            code=code,
            original_result=original,
            error_text=error_text,
            focus_tags=(case.get("focus_knowledge", []) if case else []),
        )
        candidates = kb.get_kb().search(query, config.KB_TOP_K + 2)
        candidates = [s for s in candidates if s.get("doc") != "15_minimal_fix"]
        sources = candidates[: config.KB_TOP_K]
    kb_context = kb.format_sources(sources) if sources else ""

    messages = build_initial_messages(
        prompt_version=vspec["prompt_version"],
        code=code,
        description=description,
        error_text=error_text,
        compile_context=compile_context,
        kb_context=kb_context,
        use_tool=vspec["use_tool"],
        use_rag=vspec["use_rag"],
    )

    total_llm_ms = 0
    tokens = {"input": 0, "output": 0, "total": 0, "cache_hit": 0}
    model_used = model or config.DEEPSEEK_MODEL

    content, meta = _call_model(
        messages,
        prompt_version=vspec["prompt_version"],
        case=case,
        code=code,
        description=description,
    )
    model_used = meta.get("model") or model_used
    total_llm_ms += int(meta.get("latency_ms", 0) or 0)
    for k in tokens:
        tokens[k] += int((meta.get("usage") or {}).get(k, 0) or 0)

    parsed = _extract_json(content)
    format_retry = False
    if parsed is None and not config.LLM_MOCK:
        # One extra format-repair call; record it transparently.
        parsed, content, meta = _format_retry(messages, content, prompt_version=vspec["prompt_version"])
        format_retry = True
        model_used = meta.get("model") or model_used
        total_llm_ms += int(meta.get("latency_ms", 0) or 0)
        for k in tokens:
            tokens[k] += int((meta.get("usage") or {}).get(k, 0) or 0)

    if parsed is None:
        raise AnalysisError("模型返回的内容无法解析为 JSON，请稍后重试或检查模型/接口配置。")
    model_json = _normalise_model_json(parsed)
    if not model_json["fixed_code"].strip():
        # Treat as invalid; ask the model once for a full code answer.
        if not config.LLM_MOCK:
            raw2, content2, meta2 = _format_retry(messages, content, prompt_version=vspec["prompt_version"])
            model_used = meta2.get("model") or model_used
            total_llm_ms += int(meta2.get("latency_ms", 0) or 0)
            for k in tokens:
                tokens[k] += int((meta2.get("usage") or {}).get(k, 0) or 0)
            if raw2:
                model_json = raw2
        if not model_json["fixed_code"].strip():
            raise AnalysisError("模型没有返回可用的 fixed_code，请稍后重试。")

    attempts: list[dict[str, Any]] = []
    current_json = model_json
    current_content = content
    final = compile_and_test(current_json["fixed_code"], tests)
    attempts.append(
        {
            "attempt": 0,
            "kind": "initial",
            "compiled": bool(final.get("compiled")),
            "tests_passed": final.get("tests_passed", 0),
            "tests_total": final.get("tests_total", 0),
            "error": final.get("error", ""),
            "compile_output": _limit(final.get("compile_output", ""), 3000),
        }
    )

    repair_attempts = 0
    max_repair = int(vspec["max_repair"] or 0)
    while (
        vspec["use_tool"]
        and repair_attempts < max_repair
        and (not final.get("compiled") or final.get("tests_passed", 0) < final.get("tests_total", 0))
    ):
        repair_attempts += 1
        feedback = format_compile_context(final)
        repair_messages = build_repair_messages(
            prompt_version=vspec["prompt_version"],
            previous_content=current_content,
            feedback=feedback,
            attempt=repair_attempts,
        )
        resp = llm.chat(repair_messages)
        total_llm_ms += int(resp.get("latency_ms", 0) or 0)
        model_used = resp.get("model") or model_used
        for k in tokens:
            tokens[k] += int((resp.get("usage") or {}).get(k, 0) or 0)
        current_content = resp.get("content", "")
        obj = _extract_json(current_content)
        if obj is None:
            attempts.append(
                {
                    "attempt": repair_attempts,
                    "kind": "repair",
                    "compiled": False,
                    "tests_passed": 0,
                    "tests_total": len(tests),
                    "error": "模型修复输出无法解析为 JSON",
                    "compile_output": "",
                }
            )
            break
        current_json = _normalise_model_json(obj)
        if not current_json["fixed_code"].strip():
            attempts.append(
                {
                    "attempt": repair_attempts,
                    "kind": "repair",
                    "compiled": False,
                    "tests_passed": 0,
                    "tests_total": len(tests),
                    "error": "模型未返回 fixed_code",
                    "compile_output": "",
                }
            )
            break
        final = compile_and_test(current_json["fixed_code"], tests)
        attempts.append(
            {
                "attempt": repair_attempts,
                "kind": "repair",
                "compiled": bool(final.get("compiled")),
                "tests_passed": final.get("tests_passed", 0),
                "tests_total": final.get("tests_total", 0),
                "error": final.get("error", ""),
                "compile_output": _limit(final.get("compile_output", ""), 3000),
            }
        )

    diff_rows, diff_stats = _mk_diff(code, current_json["fixed_code"])
    latency_ms = int((time.perf_counter() - started) * 1000)
    result: dict[str, Any] = {
        "variant": variant,
        "variant_label": vspec["label"],
        "prompt_version": vspec["prompt_version"],
        "use_rag": bool(vspec["use_rag"]),
        "use_tool": bool(vspec["use_tool"]),
        "case_id": case_id or "",
        "title": title,
        "description": description,
        "diagnosis": current_json["diagnosis"],
        "fixed_code": current_json["fixed_code"],
        "explanation": current_json["explanation"],
        "knowledge_points": current_json["knowledge_points"],
        "practice": current_json["practice"],
        "confidence": current_json["confidence"],
        "diff": diff_rows,
        "diff_stats": diff_stats,
        "original": {
            "compiled": bool(original.get("compiled")),
            "compile_output": _limit(original.get("compile_output", ""), 6000),
            "error": original.get("error", ""),
            "blocked": original.get("blocked", []),
            "tests": original.get("tests", []),
            "tests_passed": original.get("tests_passed", 0),
            "tests_total": original.get("tests_total", len(tests)),
            "compile_time_ms": original.get("compile_time_ms", 0),
            "run_time_ms": original.get("run_time_ms", 0),
        },
        "final": {
            "compiled": bool(final.get("compiled")),
            "compile_output": _limit(final.get("compile_output", ""), 6000),
            "error": final.get("error", ""),
            "blocked": final.get("blocked", []),
            "tests": final.get("tests", []),
            "tests_passed": final.get("tests_passed", 0),
            "tests_total": final.get("tests_total", len(tests)),
            "compile_time_ms": final.get("compile_time_ms", 0),
            "run_time_ms": final.get("run_time_ms", 0),
        },
        "attempts": attempts,
        "repair_attempts": repair_attempts,
        "sources": sources,
        "format_retry": format_retry,
        "latency_ms": latency_ms,
        "llm_latency_ms": total_llm_ms,
        "tokens": tokens,
        "model": model_used if not config.LLM_MOCK else "mock",
        "origin": origin,
        "created_at": db.now_iso(),
    }

    if save:
        run_id = db.save_run(
            result=result,
            code=code,
            error_text=error_text,
            case_id=case_id or "",
            title=title,
            variant=variant,
            origin=origin,
            model=result["model"],
            prompt_version=vspec["prompt_version"],
        )
        result["run_id"] = run_id
    return result
