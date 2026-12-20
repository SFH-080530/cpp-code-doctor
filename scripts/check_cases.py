"""Validate the 20-case C++ dataset.

Usage:
    python scripts/check_cases.py [--cases data/cases/cases.json]

For every case:
  * required fields must exist;
  * the reference fix must compile and pass every test;
  * the buggy code must either fail to compile or fail at least one test.

The script writes data/cases/verification_report.json and exits non-zero if any
case violates the invariants.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.compiler import compile_and_test  # noqa: E402

REQUIRED = [
    "id",
    "title",
    "category",
    "difficulty",
    "description",
    "bug_type",
    "buggy_code",
    "reference_fix",
    "tests",
    "knowledge_doc",
    "focus_knowledge",
]


def validate_case(case: dict, idx: int) -> list[str]:
    errors: list[str] = []
    for key in REQUIRED:
        if key not in case:
            errors.append(f"缺少字段 {key}")
            continue
        if key not in {"tests", "focus_knowledge"} and not str(case[key]).strip():
            errors.append(f"字段 {key} 为空")
    if case.get("tests"):
        if not isinstance(case["tests"], list):
            errors.append("tests 必须是列表")
        else:
            if len(case["tests"]) < 2:
                errors.append("至少需要 2 个测试用例")
            for ti, t in enumerate(case["tests"], 1):
                if not isinstance(t, dict):
                    errors.append(f"测试 {ti} 不是对象")
                    continue
                if "stdin" not in t or "expected_stdout" not in t:
                    errors.append(f"测试 {ti} 缺少 stdin/expected_stdout")
    if case.get("id") and not re.fullmatch(r"cpp-\d{2}", str(case["id"])):
        errors.append(f"id 建议格式 cpp-XX，当前为 {case['id']}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default=str(ROOT / "data" / "cases" / "cases.json"))
    parser.add_argument("--output", default=str(ROOT / "data" / "cases" / "verification_report.json"))
    args = parser.parse_args()

    path = Path(args.cases)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        data = data.get("cases", [])
    if not isinstance(data, list):
        print("cases.json 必须是列表或 {cases: [...]}")
        return 2
    print(f"Loaded {len(data)} cases from {path}")

    ids = [str(c.get("id", "")) for c in data]
    dup = [k for k, v in Counter(ids).items() if v > 1]
    report = {
        "case_count": len(data),
        "duplicate_ids": dup,
        "category_counts": dict(Counter(str(c.get("category", "")) for c in data)),
        "cases": [],
        "ok": True,
    }
    all_errors: list[str] = []
    if dup:
        all_errors.append(f"重复 id: {dup}")

    for i, case in enumerate(data, 1):
        cid = case.get("id", f"#{i}")
        errs = validate_case(case, i)
        buggy = compile_and_test(case.get("buggy_code", ""), case.get("tests", []))
        ref = compile_and_test(case.get("reference_fix", ""), case.get("tests", []))
        ref_ok = ref["compiled"] and ref["tests_passed"] == ref["tests_total"] and ref["tests_total"] > 0
        buggy_bad = (not buggy["compiled"]) or (buggy["tests_passed"] < buggy["tests_total"])
        if not ref_ok:
            errs.append(
                f"reference_fix 未通过全部测试 (compiled={ref['compiled']}, "
                f"{ref['tests_passed']}/{ref['tests_total']}, error={ref.get('error','')})"
            )
        if not buggy_bad:
            errs.append("buggy_code 竟然编译且通过全部测试，无法构成缺陷案例")
        if errs:
            report["ok"] = False
            all_errors.extend(f"{cid}: {e}" for e in errs)
        report["cases"].append(
            {
                "id": cid,
                "title": case.get("title"),
                "category": case.get("category"),
                "bug_type": case.get("bug_type"),
                "tests": ref.get("tests_total"),
                "buggy_compiled": buggy["compiled"],
                "buggy_passed": buggy["tests_passed"],
                "buggy_error": (buggy.get("compile_output") or buggy.get("error") or "")[-400:],
                "ref_compiled": ref["compiled"],
                "ref_passed": ref["tests_passed"],
                "ref_tests": ref["tests_total"],
                "errors": errs,
            }
        )
        status = "OK" if not errs else "FAIL"
        print(
            f"[{status}] {cid} {case.get('title','')} | buggy: compiled={buggy['compiled']} "
            f"pass={buggy['tests_passed']}/{buggy['tests_total']} | ref: compiled={ref['compiled']} "
            f"pass={ref['tests_passed']}/{ref['tests_total']}"
        )
        for e in errs:
            print("   -", e)

    report["errors"] = all_errors
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nWrote {out_path}")
    if report["ok"]:
        print("ALL CASES VALIDATED")
        return 0
    print(f"{len(all_errors)} issue(s) found")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
