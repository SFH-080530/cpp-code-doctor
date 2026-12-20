"""Markdown knowledge base loading, section chunking and BM25 retrieval.

The course project uses a compact, fully local retrieval layer so the system
has no external embedding dependency.  Documents are chunked by level-2
headings; retrieval is BM25 over a mixed tokenizer (C++ identifiers / English
words + Chinese character unigrams and bigrams).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import config

CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
WORD_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]*|\d+")
BLOCKQUOTE_RE = re.compile(r"^>\s*(来源|标签|关联案例)\s*[:：]\s*(.*)$")


def tokenize(text: str) -> list[str]:
    text = (text or "").lower()
    tokens = WORD_RE.findall(text)
    for seg in CJK_RE.findall(text):
        tokens.extend(seg)  # unigrams help short Chinese queries
        tokens.extend(seg[i : i + 2] for i in range(len(seg) - 1))
    return tokens


def _parse_doc(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8-sig")
    lines = raw.splitlines()
    title = path.stem
    source = ""
    tags: list[str] = []
    body_start = 0
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("# ") and title == path.stem:
            title = stripped[2:].strip()
            body_start = i + 1
            continue
        m = BLOCKQUOTE_RE.match(stripped)
        if m:
            key, val = m.group(1), m.group(2).strip()
            if key == "来源":
                source = val
            elif key == "标签":
                tags = [t.strip() for t in re.split(r"[,，、]", val) if t.strip()]
            body_start = i + 1
            continue
        if stripped and not stripped.startswith(">"):
            body_start = i
            break
    body = "\n".join(lines[body_start:]).strip()
    return {"doc": path.stem, "title": title, "source": source, "tags": tags, "body": body}


def _split_sections(body: str) -> list[tuple[str, str]]:
    matches = list(re.finditer(r"^##\s+(.+?)\s*$", body, flags=re.MULTILINE))
    sections: list[tuple[str, str]] = []
    if not matches:
        return [("概述", body.strip())]
    intro = body[: matches[0].start()].strip()
    if intro:
        sections.append(("概述", intro))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        sections.append((m.group(1).strip(), body[m.end() : end].strip()))
    return sections


def load_chunks(kb_dir: Path | None = None) -> list[dict[str, Any]]:
    kb_dir = kb_dir or config.KB_DIR
    chunks: list[dict[str, Any]] = []
    if not kb_dir.exists():
        return chunks
    for path in sorted(kb_dir.glob("*.md")):
        doc = _parse_doc(path)
        for i, (section, content) in enumerate(_split_sections(doc["body"])):
            if not content.strip():
                continue
            chunks.append(
                {
                    "chunk_uid": f"{doc['doc']}::{i:02d}::{section}",
                    "doc": doc["doc"],
                    "title": doc["title"],
                    "section": section,
                    "content": content.strip(),
                    "source": doc["source"],
                    "tags": doc["tags"],
                    "position": i,
                }
            )
    return chunks


@dataclass
class BM25Index:
    chunks: list[dict[str, Any]]
    k1: float = 1.5
    b: float = 0.75
    tfs: list[Counter] = field(default_factory=list)
    doc_lens: list[int] = field(default_factory=list)
    df: Counter = field(default_factory=Counter)
    avgdl: float = 0.0

    def __post_init__(self) -> None:
        for ch in self.chunks:
            # Give title/section/tags a little extra weight while keeping the
            # body searchable.
            weighted = " ".join(
                [
                    str(ch.get("title", "")),
                    str(ch.get("section", "")),
                    " ".join(ch.get("tags", []) or []),
                    str(ch.get("content", "")),
                ]
            )
            toks = tokenize(weighted)
            tf = Counter(toks)
            self.tfs.append(tf)
            self.doc_lens.append(len(toks))
            for term in tf:
                self.df[term] += 1
        self.avgdl = (sum(self.doc_lens) / len(self.doc_lens)) if self.doc_lens else 0.0

    def search(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        top_k = top_k or config.KB_TOP_K
        if not self.chunks:
            return []
        q_tokens = tokenize(query)
        if not q_tokens:
            return []
        q_counts = Counter(q_tokens)
        n = len(self.chunks)
        scored: list[tuple[float, int]] = []
        for idx, tf in enumerate(self.tfs):
            dl = self.doc_lens[idx] or 1
            score = 0.0
            for term, qtf in q_counts.items():
                f = tf.get(term, 0)
                if not f:
                    continue
                df = self.df.get(term, 0)
                idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
                denom = f + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1.0))
                score += qtf * idf * (f * (self.k1 + 1) / denom)
            if score > 0:
                scored.append((score, idx))
        scored.sort(key=lambda x: (-x[0], self.chunks[x[1]].get("position", 0)))
        out = []
        for score, idx in scored[:top_k]:
            ch = dict(self.chunks[idx])
            ch["score"] = round(score, 4)
            out.append(ch)
        return out


_KB_CACHE: BM25Index | None = None


def get_kb(refresh: bool = False) -> BM25Index:
    global _KB_CACHE
    if _KB_CACHE is None or refresh:
        _KB_CACHE = BM25Index(load_chunks())
    return _KB_CACHE


def format_sources(chunks: list[dict[str, Any]]) -> str:
    if not chunks:
        return "（未检索到知识库片段）"
    blocks = []
    for i, ch in enumerate(chunks, 1):
        blocks.append(
            f"[知识 {i}] 《{ch.get('title','')}》 · {ch.get('section','')}（相似度 {ch.get('score',0)}）\n"
            f"{ch.get('content','')}"
        )
    return "\n\n".join(blocks)


def search_kb(query: str, top_k: int | None = None) -> list[dict[str, Any]]:
    return get_kb().search(query, top_k)
