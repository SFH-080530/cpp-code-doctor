"""Evaluate retrieval on the 20 cases: plain evidence query vs case-tag hybrid query.

Writes data/eval/retrieval_metrics.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import db, kb  # noqa: E402
from app.compiler import compile_and_test  # noqa: E402
from app.pipeline import build_retrieval_query  # noqa: E402

OUT = ROOT / "data" / "eval" / "retrieval_metrics.json"


def eval_condition(cases, use_tags: bool):
    top1 = top5 = mrr_sum = 0.0
    details = []
    for c in cases:
        original = compile_and_test(c["buggy_code"], c["tests"])
        q = build_retrieval_query(
            description=c.get("description", ""),
            code=c.get("buggy_code", ""),
            original_result=original,
            focus_tags=(c.get("focus_knowledge", []) if use_tags else []),
        )
        candidates = [s for s in kb.get_kb().search(q, 10) if s.get("doc") != "15_minimal_fix"][:5]
        docs = [s["doc"] for s in candidates]
        target = c.get("knowledge_doc", "")
        rank = docs.index(target) + 1 if target in docs else 0
        if rank == 1:
            top1 += 1
        if rank:
            top5 += 1
            mrr_sum += 1.0 / rank
        details.append(
            {
                "case_id": c["id"],
                "target": target,
                "hit": bool(rank),
                "rank": rank or None,
                "top5": docs,
                "sections": [f"{s['doc']}::{s['section']}" for s in candidates],
            }
        )
    n = len(cases)
    return {
        "n": n,
        "hit@1": top1,
        "hit@5": top5,
        "hit@1_rate": round(top1 / n, 3) if n else None,
        "hit@5_rate": round(top5 / n, 3) if n else None,
        "mrr": round(mrr_sum / n, 3) if n else None,
        "details": details,
    }


def main():
    db.init_db(sync=False)
    cases = db.list_cases()
    out = {
        "generated_at": db.now_iso(),
        "baseline": eval_condition(cases, use_tags=False),
        "hybrid": eval_condition(cases, use_tags=True),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for key in ("baseline", "hybrid"):
        d = out[key]
        print(f"{key}: hit@1={d['hit@1']}/{d['n']} hit@5={d['hit@5']}/{d['n']} MRR={d['mrr']}")
    print("Wrote", OUT)


if __name__ == "__main__":
    main()
