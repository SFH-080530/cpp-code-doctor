"""SQLite persistence: cases, knowledge chunks, runs, evaluations and mistake book."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

from . import config


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(config.DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.execute("PRAGMA journal_mode = WAL")
    except sqlite3.DatabaseError:
        pass
    return conn


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    description TEXT NOT NULL,
    bug_type TEXT DEFAULT '',
    buggy_code TEXT NOT NULL,
    reference_fix TEXT NOT NULL,
    tests_json TEXT NOT NULL,
    knowledge_doc TEXT DEFAULT '',
    focus_json TEXT DEFAULT '[]',
    hint TEXT DEFAULT '',
    source TEXT DEFAULT '',
    created_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS kb_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chunk_uid TEXT NOT NULL UNIQUE,
    doc TEXT NOT NULL,
    title TEXT NOT NULL,
    section TEXT DEFAULT '',
    content TEXT NOT NULL,
    source TEXT DEFAULT '',
    tags TEXT DEFAULT '',
    position INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT DEFAULT '',
    title TEXT DEFAULT '',
    code TEXT DEFAULT '',
    error_text TEXT DEFAULT '',
    variant TEXT DEFAULT 'v2_full',
    origin TEXT DEFAULT 'app',
    model TEXT DEFAULT '',
    prompt_version TEXT DEFAULT '',
    result_json TEXT NOT NULL,
    compiled INTEGER DEFAULT 0,
    tests_passed INTEGER DEFAULT 0,
    tests_total INTEGER DEFAULT 0,
    latency_ms INTEGER DEFAULT 0,
    tokens_in INTEGER DEFAULT 0,
    tokens_out INTEGER DEFAULT 0,
    starred INTEGER DEFAULT 0,
    created_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    evaluator TEXT NOT NULL,
    correctness INTEGER,
    minimality INTEGER,
    explanation INTEGER,
    learning INTEGER,
    safety INTEGER,
    comment TEXT DEFAULT '',
    created_at TEXT DEFAULT '',
    UNIQUE(run_id, evaluator),
    FOREIGN KEY(run_id) REFERENCES runs(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at);
CREATE INDEX IF NOT EXISTS idx_runs_case ON runs(case_id);
CREATE INDEX IF NOT EXISTS idx_runs_origin ON runs(origin);
CREATE INDEX IF NOT EXISTS idx_eval_run ON evaluations(run_id);
"""


def init_db(*, sync: bool = True) -> None:
    with db() as conn:
        conn.executescript(SCHEMA)
    if sync:
        sync_cases()
        sync_kb()


def sync_cases() -> int:
    """Upsert all cases from data/cases/cases.json; returns number synced."""
    path = config.CASES_PATH
    if not path.exists():
        return 0
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return 0
    cases = raw.get("cases", []) if isinstance(raw, dict) else raw
    if not isinstance(cases, list):
        return 0
    count = 0
    with db() as conn:
        for c in cases:
            if not c.get("id"):
                continue
            conn.execute(
                """
                INSERT INTO cases (id, title, category, difficulty, description, bug_type,
                                   buggy_code, reference_fix, tests_json, knowledge_doc,
                                   focus_json, hint, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title, category=excluded.category, difficulty=excluded.difficulty,
                    description=excluded.description, bug_type=excluded.bug_type,
                    buggy_code=excluded.buggy_code, reference_fix=excluded.reference_fix,
                    tests_json=excluded.tests_json, knowledge_doc=excluded.knowledge_doc,
                    focus_json=excluded.focus_json, hint=excluded.hint, source=excluded.source
                """,
                (
                    str(c["id"]),
                    str(c.get("title", "")),
                    str(c.get("category", "")),
                    str(c.get("difficulty", "")),
                    str(c.get("description", "")),
                    str(c.get("bug_type", "")),
                    str(c.get("buggy_code", "")),
                    str(c.get("reference_fix", "")),
                    json.dumps(c.get("tests", []), ensure_ascii=False),
                    str(c.get("knowledge_doc", "")),
                    json.dumps(c.get("focus_knowledge", []), ensure_ascii=False),
                    str(c.get("hint", "")),
                    str(c.get("source", "")),
                    now_iso(),
                ),
            )
            count += 1
    return count


def sync_kb(chunks: list[dict[str, Any]] | None = None) -> int:
    """Replace knowledge chunks, optionally with a freshly built list."""
    if chunks is None:
        try:
            from .kb import load_chunks

            chunks = load_chunks()
        except Exception:
            chunks = []
    with db() as conn:
        conn.execute("DELETE FROM kb_chunks")
        for pos, ch in enumerate(chunks):
            conn.execute(
                """
                INSERT OR REPLACE INTO kb_chunks
                (chunk_uid, doc, title, section, content, source, tags, position)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(ch.get("chunk_uid", "")),
                    str(ch.get("doc", "")),
                    str(ch.get("title", "")),
                    str(ch.get("section", "")),
                    str(ch.get("content", "")),
                    str(ch.get("source", "")),
                    ",".join(ch.get("tags", [])) if isinstance(ch.get("tags"), list) else str(ch.get("tags", "")),
                    pos,
                ),
            )
    return len(chunks)


def _row_case(row: sqlite3.Row) -> dict[str, Any]:
    c = dict(row)
    c["tests"] = json.loads(c.pop("tests_json", "[]") or "[]")
    c["focus_knowledge"] = json.loads(c.pop("focus_json", "[]") or "[]")
    return c


def list_cases() -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM cases ORDER BY id").fetchall()
    return [_row_case(r) for r in rows]


def get_case(case_id: str) -> dict[str, Any] | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    return _row_case(row) if row else None


def public_case(case: dict[str, Any], *, include_tests: bool = False) -> dict[str, Any]:
    """Case view for the browser; never leaks the reference fix."""
    out = {
        "id": case["id"],
        "title": case["title"],
        "category": case["category"],
        "difficulty": case["difficulty"],
        "description": case["description"],
        "bug_type": case.get("bug_type", ""),
        "buggy_code": case.get("buggy_code", ""),
        "knowledge_doc": case.get("knowledge_doc", ""),
        "focus_knowledge": case.get("focus_knowledge", []),
        "hint": case.get("hint", ""),
        "source": case.get("source", ""),
        "tests_count": len(case.get("tests", [])),
    }
    if include_tests:
        out["tests"] = [
            {"name": t.get("name", ""), "stdin": t.get("stdin", ""), "expected_stdout": t.get("expected_stdout", "")}
            for t in case.get("tests", [])
        ]
    return out


def save_run(
    *,
    result: dict[str, Any],
    code: str,
    error_text: str,
    case_id: str,
    title: str,
    variant: str,
    origin: str,
    model: str,
    prompt_version: str,
) -> int:
    final = result.get("final", {})
    tokens = result.get("tokens", {}) or {}
    with db() as conn:
        cur = conn.execute(
            """
            INSERT INTO runs (case_id, title, code, error_text, variant, origin, model,
                              prompt_version, result_json, compiled, tests_passed, tests_total,
                              latency_ms, tokens_in, tokens_out, starred, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                case_id or "",
                title or "",
                code or "",
                error_text or "",
                variant or "",
                origin or "app",
                model or "",
                prompt_version or "",
                json.dumps(result, ensure_ascii=False),
                1 if final.get("compiled") else 0,
                int(final.get("tests_passed", 0) or 0),
                int(final.get("tests_total", 0) or 0),
                int(result.get("latency_ms", 0) or 0),
                int(tokens.get("input", 0) or 0),
                int(tokens.get("output", 0) or 0),
                now_iso(),
            ),
        )
        run_id = int(cur.lastrowid)
    result["run_id"] = run_id
    with db() as conn:
        conn.execute("UPDATE runs SET result_json = ? WHERE id = ?", (json.dumps(result, ensure_ascii=False), run_id))
    return run_id


def _row_run(row: sqlite3.Row, *, include_result: bool = True) -> dict[str, Any]:
    r = dict(row)
    result = json.loads(r.pop("result_json", "{}") or "{}")
    if include_result:
        r["result"] = result
    r["starred"] = bool(r.get("starred"))
    r["compiled"] = bool(r.get("compiled"))
    r["tests_passed"] = int(r.get("tests_passed", 0) or 0)
    r["tests_total"] = int(r.get("tests_total", 0) or 0)
    r["tokens"] = {"input": int(r.get("tokens_in", 0) or 0), "output": int(r.get("tokens_out", 0) or 0)}
    return r


def list_runs(
    *,
    limit: int = 50,
    starred: bool | None = None,
    origin: str | None = None,
    case_id: str | None = None,
    variant: str | None = None,
    include_result: bool = False,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    args: list[Any] = []
    if starred is not None:
        clauses.append("starred = ?")
        args.append(1 if starred else 0)
    if origin:
        clauses.append("origin = ?")
        args.append(origin)
    if case_id:
        clauses.append("case_id = ?")
        args.append(case_id)
    if variant:
        clauses.append("variant = ?")
        args.append(variant)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"SELECT * FROM runs{where} ORDER BY id DESC LIMIT ?"
    args.append(max(1, min(limit, 500)))
    with db() as conn:
        rows = conn.execute(sql, args).fetchall()
        out = []
        for row in rows:
            item = _row_run(row, include_result=include_result)
            if not include_result:
                # compact summary for lists
                result = json.loads(row["result_json"] or "{}")
                item["summary"] = {
                    "diagnosis": (result.get("diagnosis") or "")[:180],
                    "knowledge_points": result.get("knowledge_points", [])[:4],
                    "repair_attempts": result.get("repair_attempts", 0),
                }
            out.append(item)
    return out


def get_run(run_id: int) -> dict[str, Any] | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if not row:
        return None
    r = _row_run(row, include_result=True)
    r["evaluations"] = get_evaluations(run_id)
    return r


def toggle_star(run_id: int, starred: bool | None = None) -> dict[str, Any] | None:
    with db() as conn:
        row = conn.execute("SELECT starred FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            return None
        new_val = (1 - int(row["starred"])) if starred is None else (1 if starred else 0)
        conn.execute("UPDATE runs SET starred = ? WHERE id = ?", (new_val, run_id))
    return {"run_id": run_id, "starred": bool(new_val)}


def save_evaluation(run_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    evaluator = (str(payload.get("evaluator") or config.DEFAULT_EVALUATOR)).strip()[:80] or config.DEFAULT_EVALUATOR
    fields = ["correctness", "minimality", "explanation", "learning", "safety"]
    vals = {}
    for f in fields:
        v = payload.get(f)
        if v is None:
            vals[f] = None
            continue
        try:
            iv = int(v)
        except (TypeError, ValueError):
            raise ValueError(f"{f} 必须是 1–5 的整数")
        if not 1 <= iv <= 5:
            raise ValueError(f"{f} 必须是 1–5 的整数")
        vals[f] = iv
    comment = str(payload.get("comment") or "").strip()[:2000]
    with db() as conn:
        exists = conn.execute("SELECT id FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not exists:
            raise ValueError("run 不存在")
        conn.execute(
            """
            INSERT INTO evaluations (run_id, evaluator, correctness, minimality, explanation,
                                     learning, safety, comment, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id, evaluator) DO UPDATE SET
                correctness=excluded.correctness, minimality=excluded.minimality,
                explanation=excluded.explanation, learning=excluded.learning,
                safety=excluded.safety, comment=excluded.comment,
                created_at=excluded.created_at
            """,
            (
                run_id,
                evaluator,
                vals["correctness"],
                vals["minimality"],
                vals["explanation"],
                vals["learning"],
                vals["safety"],
                comment,
                now_iso(),
            ),
        )
    return {"run_id": run_id, **vals, "evaluator": evaluator, "comment": comment}


def get_evaluations(run_id: int) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM evaluations WHERE run_id = ? ORDER BY id", (run_id,)).fetchall()
    return [dict(r) for r in rows]


def list_evaluations(*, origin: str | None = None, evaluator: str | None = None) -> list[dict[str, Any]]:
    clauses: list[str] = []
    args: list[Any] = []
    if origin:
        clauses.append("r.origin = ?")
        args.append(origin)
    if evaluator:
        clauses.append("e.evaluator = ?")
        args.append(evaluator)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"""
        SELECT e.*, r.case_id, r.title, r.variant, r.origin, r.tests_passed, r.tests_total
        FROM evaluations e JOIN runs r ON r.id = e.run_id
        {where} ORDER BY e.id
    """
    with db() as conn:
        rows = conn.execute(sql, args).fetchall()
    return [dict(r) for r in rows]


def stats() -> dict[str, Any]:
    with db() as conn:
        cases = conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
        kb = conn.execute("SELECT COUNT(*) FROM kb_chunks").fetchone()[0]
        kb_docs = conn.execute("SELECT COUNT(DISTINCT doc) FROM kb_chunks").fetchone()[0]
        runs = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        app_runs = conn.execute("SELECT COUNT(*) FROM runs WHERE origin = 'app'").fetchone()[0]
        starred = conn.execute("SELECT COUNT(*) FROM runs WHERE starred = 1").fetchone()[0]
        evals = conn.execute("SELECT COUNT(*) FROM evaluations").fetchone()[0]
    return {
        "cases": cases,
        "kb_chunks": kb,
        "kb_docs": kb_docs,
        "runs": runs,
        "app_runs": app_runs,
        "starred": starred,
        "evaluations": evals,
    }


def app_runs_last_24h() -> int:
    cutoff = (datetime.now().astimezone() - timedelta(hours=24)).isoformat(timespec="seconds")
    with db() as conn:
        return int(
            conn.execute(
                "SELECT COUNT(*) FROM runs WHERE origin = 'app' AND created_at >= ?", (cutoff,)
            ).fetchone()[0]
        )


def delete_run(run_id: int) -> bool:
    with db() as conn:
        cur = conn.execute("DELETE FROM runs WHERE id = ?", (run_id,))
        return cur.rowcount > 0


def reset_db() -> None:
    """Drop all tables (used by tests / experiment resets)."""
    with db() as conn:
        for table in ("evaluations", "runs", "kb_chunks", "cases"):
            conn.execute(f"DROP TABLE IF EXISTS {table}")
    init_db(sync=False)
