"""Finds the clauses of one policy document that talk about a rule (BM25)."""
from __future__ import annotations

import re

from rank_bm25 import BM25Okapi

from .ingest import Chunk
from .rules import normalise


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", normalise(text))


class Index:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self._bm25 = BM25Okapi([tokens(c.text) for c in chunks])

    def search(self, query: str, k: int = 6) -> list[Chunk]:
        scores = self._bm25.get_scores(tokens(query))
        best = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:k]
        return [self.chunks[i] for i in best]
