#!/usr/bin/env python3
"""Deterministic offline retrieval eval gate.

Loads the synthetic corpus and golden queries, runs BM25, vector, and hybrid
RRF search on in-memory Qdrant and Azure AI Search fakes, and exits non-zero
when Recall@5 or MRR@10 regress against evals/baseline.json. Latency is
measured and printed; it is not a gate because it depends on the runner.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from azure_ai_search_rag_adapter.azure_adapter import AzureAISearchAdapter
from azure_ai_search_rag_adapter.fakes import AzureSearchMemoryTransport, QdrantMemoryTransport
from azure_ai_search_rag_adapter.models import DocumentChunk, SearchMode, SearchQuery
from azure_ai_search_rag_adapter.protocol import RetrievalBackend
from azure_ai_search_rag_adapter.qdrant_adapter import QdrantAdapter
from azure_ai_search_rag_adapter.scoring import embed_text

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = ROOT / "evals" / "baseline.json"
CORPUS_PATH = ROOT / "evals" / "datasets" / "corpus.json"
QUERIES_PATH = ROOT / "evals" / "datasets" / "golden_queries.jsonl"
DIMENSIONS = 32
MODES: tuple[SearchMode, ...] = ("bm25", "vector", "hybrid")
BACKENDS = ("qdrant", "azure_ai_search")


def load_corpus() -> list[DocumentChunk]:
    raw = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    chunks: list[DocumentChunk] = []
    for item in raw:
        chunks.append(
            DocumentChunk(
                id=item["id"],
                tenant_id=item["tenant_id"],
                collection=item["collection"],
                source_id=item["source_id"],
                content=item["content"],
                embedding=embed_text(item["content"], DIMENSIONS),
            )
        )
    return chunks


def load_queries() -> list[dict[str, Any]]:
    queries: list[dict[str, Any]] = []
    for line_no, raw in enumerate(QUERIES_PATH.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        item = json.loads(line)
        missing = {"id", "tenant_id", "text", "relevant_ids", "tags", "source", "licence"} - set(
            item
        )
        if missing:
            raise ValueError(f"golden_queries.jsonl:{line_no} missing fields {sorted(missing)}")
        queries.append(item)
    if not queries:
        raise ValueError("no golden queries")
    return queries


def build_backends() -> dict[str, RetrievalBackend]:
    azure = AzureAISearchAdapter(
        transport=AzureSearchMemoryTransport(),
        index_name="rag-chunks",
        embedding_dimensions=DIMENSIONS,
        sku="free",
        semantic_ranker_enabled=False,
    )
    qdrant = QdrantAdapter(
        transport=QdrantMemoryTransport(),
        collection="rag-chunks",
        embedding_dimensions=DIMENSIONS,
    )
    return {"azure_ai_search": azure, "qdrant": qdrant}


def recall_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    hits = set(retrieved[:k]) & relevant
    return len(hits) / len(relevant)


def mrr_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    for rank, doc_id in enumerate(retrieved[:k], start=1):
        if doc_id in relevant:
            return 1.0 / rank
    return 0.0


def evaluate_backend(
    backend: RetrievalBackend,
    corpus: list[DocumentChunk],
    queries: list[dict[str, Any]],
) -> dict[str, float]:
    backend.ensure_index()
    backend.upsert_documents(corpus)
    metrics: dict[str, float] = {}
    leaked = 0
    for mode in MODES:
        recalls: list[float] = []
        mrrs: list[float] = []
        latencies: list[float] = []
        for item in queries:
            query = SearchQuery(
                tenant_id=item["tenant_id"],
                text=item["text"],
                embedding=embed_text(item["text"], DIMENSIONS),
                top_k=10,
                mode=mode,
            )
            started = time.perf_counter()
            result = backend.search(query)
            latencies.append((time.perf_counter() - started) * 1000.0)
            retrieved = [hit.id for hit in result.hits]
            if any(hit.tenant_id != item["tenant_id"] for hit in result.hits):
                leaked += 1
            relevant = set(item["relevant_ids"])
            recalls.append(recall_at_k(retrieved, relevant, 5))
            mrrs.append(mrr_at_k(retrieved, relevant, 10))
        prefix = f"{backend.name}.{mode}"
        metrics[f"{prefix}.recall_at_5"] = round(sum(recalls) / len(recalls), 4)
        metrics[f"{prefix}.mrr_at_10"] = round(sum(mrrs) / len(mrrs), 4)
        metrics[f"{prefix}.latency_ms_mean"] = round(sum(latencies) / len(latencies), 4)
    metrics[f"{backend.name}.tenant_leaks"] = float(leaked)
    return metrics


def gate(current: dict[str, float], baseline: dict[str, float]) -> list[str]:
    regressions: list[str] = []
    for metric, base_value in baseline.items():
        if metric.endswith(".latency_ms_mean"):
            continue
        got = current.get(metric)
        if got is None:
            regressions.append(f"missing metric {metric}")
            continue
        if metric.endswith(".tenant_leaks"):
            if got > base_value:
                regressions.append(f"{metric}: {got} > baseline {base_value}")
            continue
        if got < base_value:
            regressions.append(f"{metric}: {got} < baseline {base_value}")
    return regressions


def main() -> int:
    corpus = load_corpus()
    queries = load_queries()
    current: dict[str, float] = {"n_queries": float(len(queries)), "n_docs": float(len(corpus))}
    for backend in build_backends().values():
        current.update(evaluate_backend(backend, corpus, queries))

    baseline_doc = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    baseline_metrics = baseline_doc["metrics"]
    regressions = gate(current, baseline_metrics)
    gated = {key: value for key, value in current.items() if not key.endswith(".latency_ms_mean")}
    latency = {key: value for key, value in current.items() if key.endswith(".latency_ms_mean")}
    print(
        json.dumps(
            {"current": gated, "latency_ms_measured": latency, "baseline": baseline_metrics},
            indent=2,
        )
    )
    if regressions:
        print("REGRESSION:")
        for item in regressions:
            print(f"  {item}")
        return 1
    print("Eval gate passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
