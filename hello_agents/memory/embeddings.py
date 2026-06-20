"""
embeddings.py — Local memory relevance implementations.
"""

from __future__ import annotations

import math
import re
import hashlib
from collections import Counter
from typing import Counter as CounterType, List

from hello_agents.memory.base import BaseEmbedding

_TOKEN_RE = re.compile(r"[\w\u4e00-\u9fff]+", re.UNICODE)


class TFIDFEmbedding(BaseEmbedding):
    """
    Lightweight local relevance scorer.

    This intentionally avoids external dependencies. For a pairwise query/text
    comparison it uses normalized term-frequency cosine similarity.
    """

    def _tokens(self, text: str) -> CounterType[str]:
        tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
        return Counter(tokens)

    def score(self, query: str, text: str) -> float:
        q_vec = self._tokens(query)
        t_vec = self._tokens(text)
        if not q_vec or not t_vec:
            return 0.0

        overlap = set(q_vec) & set(t_vec)
        numerator = sum(q_vec[token] * t_vec[token] for token in overlap)
        q_norm = math.sqrt(sum(value * value for value in q_vec.values()))
        t_norm = math.sqrt(sum(value * value for value in t_vec.values()))
        if not q_norm or not t_norm:
            return 0.0
        return max(0.0, min(1.0, numerator / (q_norm * t_norm)))


class HashEmbedding(BaseEmbedding):
    """
    Deterministic local embedding for integration tests and offline usage.

    It is not a semantic model, but it gives stable dense vectors so Qdrant
    integration can be exercised without cloud credentials or model downloads.
    """

    def __init__(self, dim: int = 64) -> None:
        self.dim = dim

    def embed(self, text: str) -> List[float]:
        vector = [0.0] * self.dim
        tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
        if not tokens:
            return vector
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        if not norm:
            return vector
        return [value / norm for value in vector]

    def score(self, query: str, text: str) -> float:
        q_vec = self.embed(query)
        t_vec = self.embed(text)
        dot = sum(q * t for q, t in zip(q_vec, t_vec))
        return max(0.0, min(1.0, (dot + 1.0) / 2.0))
