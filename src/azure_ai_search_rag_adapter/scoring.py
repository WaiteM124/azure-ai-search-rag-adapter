"""Deterministic BM25, cosine, and Reciprocal Rank Fusion helpers."""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from collections.abc import Iterable, Sequence

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
BM25_K1 = 1.2
BM25_B = 0.75
RRF_K = 60


def tokenize(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.lower())


def embed_text(text: str, dimensions: int) -> list[float]:
    """Deterministic hashed bag-of-words embedding for offline evals and fakes."""
    if dimensions < 1:
        raise ValueError("dimensions must be >= 1")
    vector = [0.0] * dimensions
    for token in tokenize(text):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        primary = int.from_bytes(digest[:4], "big") % dimensions
        secondary = int.from_bytes(digest[4:8], "big") % dimensions
        vector[primary] += 1.0
        vector[secondary] += 0.5
    return l2_normalize(vector)


def l2_normalize(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return [0.0] * len(vector)
    return [value / norm for value in vector]


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        raise ValueError("embedding dimensions must match")
    return sum(a * b for a, b in zip(left, right, strict=True))


def bm25_scores(
    query: str,
    documents: Sequence[tuple[str, str]],
) -> dict[str, float]:
    """Score `(doc_id, content)` pairs with Okapi BM25."""
    query_tokens = tokenize(query)
    if not documents:
        return {}
    tokenized = {doc_id: tokenize(content) for doc_id, content in documents}
    doc_count = len(tokenized)
    avgdl = sum(len(tokens) for tokens in tokenized.values()) / doc_count
    document_frequency: Counter[str] = Counter()
    for tokens in tokenized.values():
        document_frequency.update(set(tokens))

    scores: dict[str, float] = {}
    for doc_id, tokens in tokenized.items():
        frequencies = Counter(tokens)
        length = len(tokens) or 1
        score = 0.0
        for term in query_tokens:
            df = document_frequency.get(term, 0)
            if df == 0:
                continue
            idf = math.log(1.0 + (doc_count - df + 0.5) / (df + 0.5))
            tf = frequencies.get(term, 0)
            denom = tf + BM25_K1 * (1.0 - BM25_B + BM25_B * length / avgdl)
            score += idf * (tf * (BM25_K1 + 1.0) / denom)
        scores[doc_id] = score
    return scores


def rank_ids(scores: dict[str, float], *, limit: int) -> list[str]:
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return [doc_id for doc_id, _score in ordered[:limit]]


def reciprocal_rank_fusion(
    ranked_lists: Iterable[Sequence[str]],
    *,
    k: int = RRF_K,
) -> dict[str, float]:
    fused: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, doc_id in enumerate(ranked, start=1):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + rank)
    return fused
