"""Persistent bug journal: the agent's long-term memory across debugging sessions.

Every harness-verified fix is stored as one JSON line (symptom, root cause, fix,
lesson). At the start of a new session the most similar past entries are
listed in the first prompt (lexically pre-ranked), and the LLM decides which of them are
relevant; it can open any entry in full with the search_journal tool.
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter
from pathlib import Path

DEFAULT_PATH = Path.home() / ".rtlagent" / "journal.jsonl"
_STOP = set("a an the of to in on at is are was were be been it its this that and or for with as by "
            "from not no when then than which while if but so into out up got expected".split())


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*", text.lower())
    out: list[str] = []
    for w in words:
        for part in w.split("_"):
            if len(part) > 1 and part not in _STOP:
                out.append(part)
    return out


class Journal:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else DEFAULT_PATH

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text().splitlines():
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return out

    def add(self, entry: dict) -> dict:
        entry = dict(entry)
        entry.setdefault("ts", time.strftime("%Y-%m-%d %H:%M:%S"))
        entry["id"] = f"J{len(self.entries()) + 1:03d}"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    @staticmethod
    def _doc(e: dict) -> str:
        return " ".join(str(e.get(k, "")) for k in
                        ("bug_class", "symptom", "root_cause", "fix_summary", "lesson", "project"))

    def _rank(self, query: str) -> list[tuple[float, dict]]:
        """BM25 score of every entry against the query (best first)."""
        entries = self.entries()
        if not entries:
            return []
        docs = [_tokens(self._doc(e)) for e in entries]
        q = _tokens(query)
        n = len(docs)
        avgdl = sum(len(d) for d in docs) / n or 1.0
        df = Counter(t for d in docs for t in set(d))
        k1, b = 1.5, 0.75
        scored = []
        for e, d in zip(entries, docs):
            tf = Counter(d)
            s = 0.0
            for t in set(q):
                if t in tf:
                    idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                    s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avgdl))
            scored.append((s, e))
        scored.sort(key=lambda x: (-x[0], x[1].get("id", "")))
        return scored

    def search(self, query: str, k: int = 3) -> list[tuple[float, dict]]:
        """Full entries for a query. Entry ids in the query (e.g. 'J003') are looked up directly;
        otherwise the k lexically most similar entries are returned."""
        ids = set(re.findall(r"\bJ\d{3}\b", query))
        if ids:
            return [(0.0, e) for e in self.entries() if e.get("id") in ids]
        return [(s, e) for s, e in self._rank(query) if s > 0][:k]

    def index(self, query: str, k: int = 12) -> list[tuple[float, dict]]:
        """Short list for the first prompt: lexical pre-ranking only decides the order and the
        cut-off; judging which past bug is actually relevant is left to the LLM."""
        return self._rank(query)[:k]

    @staticmethod
    def render_index(items: list[tuple[float, dict]]) -> str:
        lines = []
        for _, e in items:
            lesson = " ".join(str(e.get("lesson", "")).split())
            lines.append(f"[{e.get('id', '?')}] {e.get('project', '?')} | class: {e.get('bug_class', '?')} | "
                         f"lesson: {lesson[:220]}")
        return "\n".join(lines)

    @staticmethod
    def render(hits: list[tuple[float, dict]]) -> str:
        if not hits:
            return "(no similar entries in the bug journal)"
        blocks = []
        for score, e in hits:
            blocks.append(
                f"[{e.get('id', '?')}] {e.get('ts', '')}  project={e.get('project', '?')}  "
                f"class={e.get('bug_class', '?')}\n"
                f"  symptom:    {e.get('symptom', '')}\n"
                f"  root cause: {e.get('root_cause', '')}\n"
                f"  fix:        {e.get('fix_summary', '')}\n"
                f"  lesson:     {e.get('lesson', '')}"
            )
        return "\n".join(blocks)
