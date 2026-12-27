"""Qdrant retrieval adapter with the same RetrievalBackend contract as Azure AI Search."""

from __future__ import annotations

import time
from collections.abc import Sequence
from typing import Any

from azure_ai_search_rag_adapter.errors import ConfigurationError, TenantIsolationError
from azure_ai_search_rag_adapter.models import (
    BackendHealth,
    DocumentChunk,
    SearchHit,
    SearchQuery,
    SearchResult,
)
from azure_ai_search_rag_adapter.scoring import bm25_scores, rank_ids, reciprocal_rank_fusion
from azure_ai_search_rag_adapter.security import validate_filter_value, validate_tenant_id
from azure_ai_search_rag_adapter.telemetry import (
    AuditHook,
    emit_audit_event,
    tamper_evident_query_hash,
)
from azure_ai_search_rag_adapter.transports import JsonTransport


class QdrantAdapter:
    """Drop-in Qdrant backend. Tenant filters are mandatory on search and delete."""

    name = "qdrant"

    def __init__(
        self,
        *,
        transport: JsonTransport,
        collection: str,
        embedding_dimensions: int,
        audit_hook: AuditHook | None = None,
    ) -> None:
        self._transport = transport
        self._collection = collection
        self._embedding_dimensions = embedding_dimensions
        self._audit_hook = audit_hook

    def ensure_index(self) -> None:
        self._transport.request(
            "PUT",
            f"/collections/{self._collection}",
            json={
                "vectors": {
                    "size": self._embedding_dimensions,
                    "distance": "Cosine",
                }
            },
        )

    def upsert_documents(self, documents: Sequence[DocumentChunk]) -> int:
        points: list[dict[str, Any]] = []
        for document in documents:
            tenant_id = validate_tenant_id(document.tenant_id)
            if len(document.embedding) != self._embedding_dimensions:
                raise ConfigurationError(
                    "document embedding dimensions do not match the collection"
                )
            points.append(
                {
                    "id": document.id,
                    "vector": document.embedding,
                    "payload": {
                        "tenant_id": tenant_id,
                        "collection": document.collection,
                        "source_id": document.source_id,
                        "content": document.content,
                        "metadata": document.metadata,
                    },
                }
            )
        if not points:
            return 0
        self._transport.request(
            "PUT",
            f"/collections/{self._collection}/points",
            json={"points": points},
        )
        return len(points)

    def delete_documents(self, ids: Sequence[str], *, tenant_id: str) -> int:
        safe_tenant = validate_tenant_id(tenant_id)
        if not ids:
            return 0
        response = self._transport.request(
            "POST",
            f"/collections/{self._collection}/points/delete",
            json={
                "points": list(ids),
                "filter": self._tenant_filter(safe_tenant),
            },
        )
        result = response.get("result") or {}
        removed = result.get("removed")
        if isinstance(removed, int):
            return removed
        return len(ids)

    def search(self, query: SearchQuery) -> SearchResult:
        started = time.perf_counter()
        tenant_id = validate_tenant_id(query.tenant_id)
        payload = self.build_search_payload(query, tenant_id=tenant_id)
        if query.mode == "vector":
            response = self._transport.request(
                "POST",
                f"/collections/{self._collection}/points/search",
                json=payload,
            )
            hits = [self._to_hit(item, tenant_id=tenant_id) for item in response.get("result", [])]
        else:
            hits = self._lexical_or_hybrid(query, tenant_id=tenant_id, payload=payload)
        latency_ms = (time.perf_counter() - started) * 1000.0
        query_hash = tamper_evident_query_hash(query)
        emit_audit_event(
            backend=self.name,
            query=query,
            latency_ms=latency_ms,
            hit_count=len(hits),
            hook=self._audit_hook,
        )
        return SearchResult(
            hits=hits,
            backend=self.name,
            mode=query.mode,
            latency_ms=latency_ms,
            query_hash=query_hash,
        )

    def healthcheck(self) -> BackendHealth:
        started = time.perf_counter()
        try:
            self._transport.request("GET", f"/collections/{self._collection}")
            ok = True
            detail = "qdrant collection reachable"
        except Exception as exc:
            try:
                self._transport.request("GET", "/healthz")
                ok = True
                detail = "qdrant reachable; collection not created yet"
            except Exception:
                ok = False
                detail = f"qdrant healthcheck failed: {type(exc).__name__}"
        latency_ms = (time.perf_counter() - started) * 1000.0
        return BackendHealth(ok=ok, backend=self.name, detail=detail, latency_ms=latency_ms)

    def build_search_payload(self, query: SearchQuery, *, tenant_id: str) -> dict[str, Any]:
        safe_tenant = validate_tenant_id(tenant_id)
        if query.mode in {"vector", "hybrid"}:
            if query.embedding is None:
                raise ConfigurationError("embedding is required for vector and hybrid search")
            if len(query.embedding) != self._embedding_dimensions:
                raise ConfigurationError("query embedding dimensions do not match the collection")
        if query.mode in {"bm25", "hybrid"} and not query.text.strip():
            raise ConfigurationError("query text is required for bm25 and hybrid search")
        payload: dict[str, Any] = {
            "limit": query.top_k,
            "with_payload": True,
            "filter": self._tenant_filter(
                safe_tenant,
                collection=query.collection,
                source_id=query.source_id,
            ),
            "mode": query.mode,
            "query_text": query.text,
        }
        if query.embedding is not None:
            payload["vector"] = query.embedding
        return payload

    def _lexical_or_hybrid(
        self,
        query: SearchQuery,
        *,
        tenant_id: str,
        payload: dict[str, Any],
    ) -> list[SearchHit]:
        # Live Qdrant has no native BM25 on this REST path, so tenant-scoped points
        # are scrolled and ranked locally. The in-memory fake implements the same
        # BM25 / RRF contract so evals stay comparable with Azure AI Search.
        scroll = self._transport.request(
            "POST",
            f"/collections/{self._collection}/points/scroll",
            json={"filter": payload["filter"], "limit": 10_000, "with_payload": True},
        )
        points = list((scroll.get("result") or {}).get("points") or [])
        documents = [
            (str(point["id"]), str((point.get("payload") or {}).get("content", "")))
            for point in points
        ]
        ranked_lists: list[list[str]] = []
        scores: dict[str, float] = {}
        if query.mode in {"bm25", "hybrid"}:
            bm25 = bm25_scores(query.text, documents)
            ranked_lists.append(rank_ids(bm25, limit=max(query.top_k * 4, 20)))
            scores = bm25
        if query.mode == "hybrid" and query.embedding is not None:
            vector_response = self._transport.request(
                "POST",
                f"/collections/{self._collection}/points/search",
                json={
                    **payload,
                    "mode": "vector",
                    "limit": max(query.top_k * 4, 20),
                },
            )
            vector_ranked = [str(item["id"]) for item in vector_response.get("result", [])]
            ranked_lists.append(vector_ranked)
            scores = reciprocal_rank_fusion(ranked_lists)
        ordered = rank_ids(scores, limit=query.top_k)
        by_id = {str(point["id"]): point for point in points}
        hits: list[SearchHit] = []
        for doc_id in ordered:
            point = by_id.get(doc_id)
            if point is None:
                continue
            hits.append(
                self._to_hit(
                    {
                        "id": point["id"],
                        "score": scores.get(doc_id, 0.0),
                        "payload": point.get("payload") or {},
                    },
                    tenant_id=tenant_id,
                )
            )
        return hits

    def _tenant_filter(
        self,
        tenant_id: str,
        *,
        collection: str | None = None,
        source_id: str | None = None,
    ) -> dict[str, Any]:
        must: list[dict[str, Any]] = [
            {"key": "tenant_id", "match": {"value": validate_tenant_id(tenant_id)}}
        ]
        safe_collection = validate_filter_value(collection, field_name="collection")
        if safe_collection is not None:
            must.append({"key": "collection", "match": {"value": safe_collection}})
        safe_source = validate_filter_value(source_id, field_name="source_id")
        if safe_source is not None:
            must.append({"key": "source_id", "match": {"value": safe_source}})
        return {"must": must}

    def _to_hit(self, item: dict[str, Any], *, tenant_id: str) -> SearchHit:
        payload = item.get("payload") or {}
        hit_tenant = str(payload.get("tenant_id", ""))
        if hit_tenant != tenant_id:
            raise TenantIsolationError("backend returned a hit for a different tenant")
        metadata = payload.get("metadata") or {}
        if not isinstance(metadata, dict):
            metadata = {}
        return SearchHit(
            id=str(item["id"]),
            tenant_id=hit_tenant,
            collection=str(payload.get("collection", "")),
            source_id=str(payload.get("source_id", "")),
            content=str(payload.get("content", "")),
            score=float(item.get("score") or 0.0),
            metadata=metadata,
        )
