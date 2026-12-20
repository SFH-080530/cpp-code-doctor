"""Run the real DeepSeek experiments (v1/v2 + ablations) against the 20 cases.

Usage (from the project root):
    python scripts/run_experiments.py
    python scripts/run_experiments.py --variants v2_full --workers 2 --resume

Results are stored in SQLite with origin='experiment'; each run contains the
complete evidence (original/final compile & test, diff, KB sources, attempts,
tokens, latency).  The script refuses to run in LLM_MOCK mode.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import config, db, kb, llm  # noqa: E402
from app.pipeline import VARIANTS, analyze  # noqa: E402

EVAL_DIR = ROOT / "data" / "eval"
EVAL_DIR.mkdir(parents=True, exist_ok=True)

_print_lock = threading.Lock()


def log(msg: str) -> None:
    with _print_lock:
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def existing_keys() -> set[tuple[str, str]]:
    with db.db() as conn:
        rows = conn.execute(
            "SELECT case_id, variant FROM runs WHERE origin = 'experiment'"
        ).fetchall()
    return {(str(r["case_id"]), str(r["variant"])) for r in rows}


def run_one(case: dict, variant: str) -> dict:
    started = time.perf_counter()
    try:
        result = analyze(
            case["buggy_code"],
            case_id=case["id"],
            description=case.get("description", ""),
            variant=variant,
            origin="experiment",
            save=True,
        )
        return {
            "ok": True,
            "case_id": case["id"],
            "variant": variant,
            "run_id": result.get("run_id"),
            "compiled": bool(result["final"].get("compiled")),
            "tests_passed": result["final"].get("tests_passed", 0),
            "tests_total": result["final"].get("tests_total", 0),
            "repair_attempts": result.get("repair_attempts", 0),
            "latency_ms": result.get("latency_ms", 0),
            "elapsed_ms": int((time.perf_counter() - started) * 1000),
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "case_id": case["id"],
            "variant": variant,
            "error": f"{type(exc).__name__}: {exc}",
            "elapsed_ms": int((time.perf_counter() - started) * 1000),
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run C++ Code Doctor experiments")
    parser.add_argument(
        "--variants",
        default="v1_full,v2_full,v2_no_rag,v2_no_tool",
        help="comma-separated variant names",
    )
    parser.add_argument("--workers", type=int, default=2, help="parallel API calls")
    parser.add_argument("--resume", action="store_true", help="skip existing case+variant runs")
    parser.add_argument("--cases", default="", help="optional comma-separated case ids")
    parser.add_argument("--retries", type=int, default=1, help="retry a failed case once")
    args = parser.parse_args()

    if config.LLM_MOCK:
        print("ERROR: LLM_MOCK=1。正式实验必须使用真实 DeepSeek API；请将 .env 中 LLM_MOCK 设为 0。")
        return 2
    if not config.DEEPSEEK_API_KEY:
        print("ERROR: 未配置 DEEPSEEK_API_KEY。请把 DeepSeek API Key 写入 .env 后再运行。")
        return 2

    db.init_db(sync=True)
    kb.get_kb(refresh=True)
    cases = db.list_cases()
    if args.cases:
        wanted = {x.strip() for x in args.cases.split(",") if x.strip()}
        cases = [c for c in cases if c["id"] in wanted]
    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    bad = [v for v in variants if v not in VARIANTS]
    if bad:
        print("ERROR: 未知 variant:", bad, "可用:", list(VARIANTS))
        return 2
    if not cases:
        print("ERROR: 没有案例，请先运行 scripts/check_cases.py / 确认 data/cases/cases.json。")
        return 2

    done = existing_keys() if args.resume else set()
    jobs = []
    for variant in variants:
        for case in cases:
            if (case["id"], variant) in done:
                continue
            jobs.append((case, variant))
    log(
        f"模型={config.DEEPSEEK_MODEL} | 案例={len(cases)} | 方案={variants} | "
        f"总任务={len(jobs)} | workers={args.workers} | resume={args.resume}"
    )
    if not jobs:
        log("没有需要运行的任务。")
        return 0

    result_path = EVAL_DIR / "experiment_runs.jsonl"
    failures: list[dict] = []
    processed = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(run_one, case, variant): (case, variant) for case, variant in jobs}
        for fut in as_completed(futures):
            case, variant = futures[fut]
            rec = fut.result()
            attempts = 0
            while not rec.get("ok") and attempts < args.retries:
                attempts += 1
                log(f"重试 {case['id']} / {variant}（第 {attempts} 次）: {rec.get('error')}")
                time.sleep(3)
                rec = run_one(case, variant)
            processed += 1
            with result_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if rec.get("ok"):
                log(
                    f"[{processed}/{len(jobs)}] {case['id']} {variant} ✓ "
                    f"compiled={rec['compiled']} tests={rec['tests_passed']}/{rec['tests_total']} "
                    f"repair={rec['repair_attempts']} {rec['latency_ms']/1000:.1f}s"
                )
            else:
                failures.append(rec)
                log(f"[{processed}/{len(jobs)}] {case['id']} {variant} ✗ {rec.get('error')}")

    log(f"完成：成功 {len(jobs) - len(failures)}，失败 {len(failures)}")
    if failures:
        fail_path = EVAL_DIR / "experiment_failures.json"
        fail_path.write_text(json.dumps(failures, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"失败详情: {fail_path}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
