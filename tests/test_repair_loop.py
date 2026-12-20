"""Controlled unit test for the automatic repair loop.

Uses a fake LLM response sequence: first a still-broken code, then the correct
fix.  This verifies that the compiler/test feedback is fed back into the model
without calling the real API or fabricating experiment data.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import db  # noqa: E402
from app.pipeline import analyze  # noqa: E402


def fake_response(content: str) -> dict:
    return {
        "content": content,
        "model": "fake-model",
        "usage": {"input": 10, "output": 10, "total": 20, "cache_hit": 0},
        "latency_ms": 1,
        "raw": {},
    }


def main() -> None:
    db.init_db(sync=False)
    case = db.get_case("cpp-01")
    assert case, "cpp-01 missing"
    broken = {
        "diagnosis": "首次尝试（故意仍然缺少分号）",
        "fixed_code": case["buggy_code"],
        "explanation": "fake first attempt",
        "knowledge_points": ["test"],
        "practice": {"question": "q", "hint": "h"},
        "confidence": "low",
    }
    fixed = {
        "diagnosis": "补上分号",
        "fixed_code": case["reference_fix"],
        "explanation": "fake second attempt",
        "knowledge_points": ["test"],
        "practice": {"question": "q", "hint": "h"},
        "confidence": "high",
    }
    responses = [fake_response(json.dumps(broken, ensure_ascii=False)), fake_response(json.dumps(fixed, ensure_ascii=False))]
    with patch("app.pipeline.llm.chat", side_effect=responses):
        result = analyze(
            case["buggy_code"],
            case_id="cpp-01",
            description=case["description"],
            variant="v2_full",
            origin="unit_test",
            save=False,
        )
    print("attempts", len(result["attempts"]))
    print("repair_attempts", result["repair_attempts"])
    print("final", result["final"]["compiled"], result["final"]["tests_passed"], "/", result["final"]["tests_total"])
    assert result["repair_attempts"] == 1, result["repair_attempts"]
    assert len(result["attempts"]) == 2
    assert result["final"]["compiled"] and result["final"]["tests_passed"] == result["final"]["tests_total"]
    print("REPAIR LOOP TEST PASSED")


if __name__ == "__main__":
    main()
