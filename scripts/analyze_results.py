"""Aggregate experiment runs and human evaluations into report-ready metrics.

Reads SQLite (origin='experiment'), writes:
  data/eval/metrics.json
  data/eval/per_case.csv
  data/eval/human_eval.csv
  data/eval/summary.md
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import db  # noqa: E402

EVAL_DIR = ROOT / "data" / "eval"
EVAL_DIR.mkdir(parents=True, exist_ok=True)
VARIANTS = ["v1_full", "v2_full", "v2_no_rag", "v2_no_tool"]
DIMENSIONS = ["correctness", "minimality", "explanation", "learning", "safety"]
DIM_CN = {
    "correctness": "修改正确性",
    "minimality": "修改最小性",
    "explanation": "讲解准确性",
    "learning": "学习价值",
    "safety": "安全性",
}


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 3) if xs else None


def load_runs():
    with db.db() as conn:
        rows = conn.execute(
            "SELECT * FROM runs WHERE origin = 'experiment' ORDER BY id"
        ).fetchall()
    out = []
    for row in rows:
        result = json.loads(row["result_json"] or "{}")
        case = db.get_case(row["case_id"]) or {}
        evals = db.get_evaluations(row["id"])
        final = result.get("final", {}) or {}
        original = result.get("original", {}) or {}
        diff = result.get("diff_stats", {}) or {}
        out.append(
            {
                "run_id": row["id"],
                "case_id": row["case_id"],
                "title": row["title"],
                "category": case.get("category", ""),
                "difficulty": case.get("difficulty", ""),
                "variant": row["variant"],
                "model": row["model"],
                "prompt_version": row["prompt_version"],
                "final_compiled": bool(final.get("compiled")),
                "tests_passed": int(final.get("tests_passed", 0) or 0),
                "tests_total": int(final.get("tests_total", 0) or 0),
                "all_tests_pass": bool(final.get("compiled"))
                and int(final.get("tests_total", 0) or 0) > 0
                and int(final.get("tests_passed", 0) or 0) == int(final.get("tests_total", 0) or 0),
                "original_compiled": bool(original.get("compiled")),
                "original_tests_passed": int(original.get("tests_passed", 0) or 0),
                "original_tests_total": int(original.get("tests_total", 0) or 0),
                "changed_lines": int(diff.get("changed", 0) or 0),
                "added_lines": int(diff.get("added", 0) or 0),
                "removed_lines": int(diff.get("removed", 0) or 0),
                "similarity": float(diff.get("similarity", 0) or 0),
                "repair_attempts": int(result.get("repair_attempts", 0) or 0),
                "format_retry": bool(result.get("format_retry")),
                "latency_ms": int(result.get("latency_ms", 0) or 0),
                "llm_latency_ms": int(result.get("llm_latency_ms", 0) or 0),
                "tokens_in": int((result.get("tokens") or {}).get("input", 0) or 0),
                "tokens_out": int((result.get("tokens") or {}).get("output", 0) or 0),
                "sources": len(result.get("sources", []) or []),
                "evaluations": evals,
                "eval_overall": mean(
                    [e.get(d) for e in evals for d in DIMENSIONS if e.get(d) is not None]
                )
                if evals
                else None,
            }
        )
    return out


def aggregate(rows, variants=None):
    variants = variants or VARIANTS
    out = {}
    for variant in variants:
        rs = [r for r in rows if r["variant"] == variant]
        if not rs:
            continue
        n = len(rs)
        test_total = sum(r["tests_total"] for r in rs)
        test_passed = sum(r["tests_passed"] for r in rs)
        evals = [e for r in rs for e in r["evaluations"]]
        dim_means = {
            d: mean([e.get(d) for e in evals if e.get(d) is not None]) for d in DIMENSIONS
        }
        overall = mean([v for v in dim_means.values() if v is not None])
        out[variant] = {
            "n": n,
            "compile_pass": sum(1 for r in rs if r["final_compiled"]),
            "compile_rate": round(sum(1 for r in rs if r["final_compiled"]) / n, 3),
            "test_points_passed": test_passed,
            "test_points_total": test_total,
            "test_point_rate": round(test_passed / test_total, 3) if test_total else None,
            "case_all_pass": sum(1 for r in rs if r["all_tests_pass"]),
            "case_all_pass_rate": round(sum(1 for r in rs if r["all_tests_pass"]) / n, 3),
            "original_compile_rate": round(sum(1 for r in rs if r["original_compiled"]) / n, 3),
            "avg_changed_lines": mean([r["changed_lines"] for r in rs]),
            "avg_similarity": mean([r["similarity"] for r in rs]),
            "avg_latency_s": round(mean([r["latency_ms"] for r in rs]) / 1000, 2) if rs else None,
            "avg_llm_latency_s": round(mean([r["llm_latency_ms"] for r in rs]) / 1000, 2) if rs else None,
            "avg_repair_attempts": mean([r["repair_attempts"] for r in rs]),
            "avg_tokens_in": mean([r["tokens_in"] for r in rs]),
            "avg_tokens_out": mean([r["tokens_out"] for r in rs]),
            "avg_sources": mean([r["sources"] for r in rs]),
            "human_eval_count": len(evals),
            "human_dim_means": dim_means,
            "human_overall": overall,
        }
    return out


def by_category(rows, variant):
    out = {}
    cats = []
    for r in rows:
        if r["variant"] == variant and r["category"] and r["category"] not in cats:
            cats.append(r["category"])
    for cat in cats:
        rs = [r for r in rows if r["variant"] == variant and r["category"] == cat]
        n = len(rs)
        tt = sum(r["tests_total"] for r in rs)
        tp = sum(r["tests_passed"] for r in rs)
        out[cat] = {
            "n": n,
            "compile_rate": round(sum(1 for r in rs if r["final_compiled"]) / n, 3),
            "test_point_rate": round(tp / tt, 3) if tt else None,
            "case_all_pass_rate": round(sum(1 for r in rs if r["all_tests_pass"]) / n, 3),
            "avg_changed_lines": mean([r["changed_lines"] for r in rs]),
        }
    return out


def human_rows(rows):
    out = []
    for r in rows:
        for e in r["evaluations"]:
            out.append(
                {
                    "run_id": r["run_id"],
                    "case_id": r["case_id"],
                    "title": r["title"],
                    "variant": r["variant"],
                    "evaluator": e.get("evaluator"),
                    "correctness": e.get("correctness"),
                    "minimality": e.get("minimality"),
                    "explanation": e.get("explanation"),
                    "learning": e.get("learning"),
                    "safety": e.get("safety"),
                    "overall": mean([e.get(d) for d in DIMENSIONS if e.get(d) is not None]),
                    "comment": e.get("comment", ""),
                    "created_at": e.get("created_at", ""),
                }
            )
    return out


def write_outputs(rows, metrics, human):
    (EVAL_DIR / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    per_case_path = EVAL_DIR / "per_case.csv"
    with per_case_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "run_id",
                "case_id",
                "title",
                "category",
                "difficulty",
                "variant",
                "final_compiled",
                "tests_passed",
                "tests_total",
                "all_tests_pass",
                "original_compiled",
                "original_tests_passed",
                "original_tests_total",
                "changed_lines",
                "added_lines",
                "removed_lines",
                "similarity",
                "repair_attempts",
                "latency_s",
                "tokens_in",
                "tokens_out",
                "sources",
                "human_overall",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    r["run_id"],
                    r["case_id"],
                    r["title"],
                    r["category"],
                    r["difficulty"],
                    r["variant"],
                    int(r["final_compiled"]),
                    r["tests_passed"],
                    r["tests_total"],
                    int(r["all_tests_pass"]),
                    int(r["original_compiled"]),
                    r["original_tests_passed"],
                    r["original_tests_total"],
                    r["changed_lines"],
                    r["added_lines"],
                    r["removed_lines"],
                    r["similarity"],
                    r["repair_attempts"],
                    round(r["latency_ms"] / 1000, 2),
                    r["tokens_in"],
                    r["tokens_out"],
                    r["sources"],
                    r["eval_overall"],
                ]
            )

    human_path = EVAL_DIR / "human_eval.csv"
    with human_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "run_id",
                "case_id",
                "title",
                "variant",
                "evaluator",
                "correctness",
                "minimality",
                "explanation",
                "learning",
                "safety",
                "overall",
                "comment",
                "created_at",
            ]
        )
        for h in human:
            writer.writerow(
                [
                    h["run_id"],
                    h["case_id"],
                    h["title"],
                    h["variant"],
                    h["evaluator"],
                    h["correctness"],
                    h["minimality"],
                    h["explanation"],
                    h["learning"],
                    h["safety"],
                    h["overall"],
                    h["comment"],
                    h["created_at"],
                ]
            )

    # Human-readable summary
    lines = ["# 实验结果汇总（自动生成）", ""]
    lines.append("| 方案 | n | 编译通过率 | 测试点通过率 | 全测试通过案例率 | 平均修改行数 | 平均耗时(s) | 平均修复轮数 | 人工均分 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for v in VARIANTS:
        m = metrics["variants"].get(v)
        if not m:
            continue
        lines.append(
            f"| {v} | {m['n']} | {m['compile_rate']*100:.1f}% | "
            f"{m['test_point_rate']*100:.1f}% | {m['case_all_pass_rate']*100:.1f}% | "
            f"{m['avg_changed_lines']} | {m['avg_latency_s']} | {m['avg_repair_attempts']} | "
            f"{m['human_overall'] if m['human_overall'] is not None else '—'} |"
        )
    lines += ["", "## 人工评估维度均分", "", "| 方案 | " + " | ".join(DIM_CN[d] for d in DIMENSIONS) + " | 总均分 |", "|---|" + "---:|" * (len(DIMENSIONS) + 1)]
    for v in VARIANTS:
        m = metrics["variants"].get(v)
        if not m or not m["human_eval_count"]:
            continue
        dims = " | ".join(str(m["human_dim_means"].get(d)) for d in DIMENSIONS)
        lines.append(f"| {v} | {dims} | {m['human_overall']} |")
    lines += ["", "## 分类别（v2_full）", "", "| 类别 | n | 编译通过率 | 测试点通过率 | 全测试通过案例率 | 平均修改行数 |", "|---|---:|---:|---:|---:|---:|"]
    for cat, c in metrics["by_category"].get("v2_full", {}).items():
        lines.append(
            f"| {cat} | {c['n']} | {c['compile_rate']*100:.1f}% | {c['test_point_rate']*100:.1f}% | {c['case_all_pass_rate']*100:.1f}% | {c['avg_changed_lines']} |"
        )
    (EVAL_DIR / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    db.init_db(sync=False)
    rows = load_runs()
    if not rows:
        print("没有实验数据（origin='experiment'）。请先运行 scripts/run_experiments.py。")
        return 1
    metrics = {
        "generated_at": db.now_iso(),
        "model": rows[0]["model"],
        "variants": aggregate(rows),
        "by_category": {v: by_category(rows, v) for v in VARIANTS if any(r["variant"] == v for r in rows)},
    }
    human = human_rows(rows)
    write_outputs(rows, metrics, human)
    print(f"runs: {len(rows)} | human eval rows: {len(human)}")
    for v, m in metrics["variants"].items():
        print(
            f"{v}: n={m['n']} compile={m['compile_rate']*100:.1f}% "
            f"test_points={m['test_point_rate']*100:.1f}% case_all_pass={m['case_all_pass_rate']*100:.1f}% "
            f"avg_changed={m['avg_changed_lines']} human={m['human_overall']}"
        )
    print(f"Wrote {EVAL_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
