"""
Knowledge base backed by BM25 (lexical search) — no external embedding API needed.
Loads kb_chunks.json once on cold start, builds an in-memory index, and answers
similarity queries at runtime.

BM25 is fast, accurate enough for a focused brand knowledge base, and keeps the
deployment to a single API key (Anthropic only). If you later want neural/semantic
search, swap search() for Voyage AI embeddings or a vector DB — the agent code
doesn't need to change.
"""
import json
import re
from pathlib import Path
from typing import List

from rank_bm25 import BM25Okapi

from config import KB_CHUNKS_PATH, KB_TOP_K


def _tokenize(text: str) -> List[str]:
    """Simple lowercase tokenizer — splits on non-alphanumerics."""
    return re.findall(r"[a-z0-9]+", text.lower())


class KnowledgeBase:
    def __init__(self, chunks_path: str = KB_CHUNKS_PATH):
        path = Path(chunks_path)
        if not path.exists():
            raise FileNotFoundError(
                f"Knowledge base not found at {chunks_path}. "
                "Make sure kb_chunks.json is committed to your repo."
            )

        with open(path, encoding="utf-8") as f:
            self.chunks: List[dict] = json.load(f)

        tokenized = [_tokenize(c["text"]) for c in self.chunks]
        self._bm25 = BM25Okapi(tokenized)
        print(f"[KB] Loaded {len(self.chunks)} chunks from {chunks_path}")

    def search(self, query: str, top_k: int = KB_TOP_K) -> List[dict]:
        """
        Returns the top_k most relevant chunks as
        {"text": str, "source": str, "category": str, "score": float}.
        Filters out chunks with a score of 0 (no token overlap at all).
        """
        tokens = _tokenize(query)
        if not tokens:
            return []

        scores = self._bm25.get_scores(tokens)
        ranked = sorted(
            range(len(scores)),
            key=lambda i: -scores[i],
        )[:top_k]

        return [
            {
                "text":     self.chunks[i]["text"],
                "source":   self.chunks[i]["source"],
                "category": self.chunks[i].get("category", ""),
                "score":    float(scores[i]),
            }
            for i in ranked
            if scores[i] > 0
        ]
