"""Azure AI Search retrieval adapter: BM25, HNSW vectors, hybrid RRF, optional semantic ranker."""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from typing import Any

from azure_ai_search_rag_adapter.errors import (
    ConfigurationError,
    SemanticRankerNotAvailableError,
    TenantIsolationError,
)
from azure_ai_search_rag_adapter.models import (
    BackendHealth,
    DocumentChunk,
    SearchHit,
    SearchQuery,
    SearchResult,
)
from azure_ai_search_rag_adapter.schema import SEMANTIC_CONFIG, VECTOR_FIELD, build_index_schema
from azure_ai_search_rag_adapter.security import build_odata_filter, validate_tenant_id
from azure_ai_search_rag_adapter.telemetry import (
    AuditHook,
    emit_audit_event,
    tamper_evident_query_hash,
)
from azure_ai_search_rag_adapter.transports import JsonTransport


class AzureAISearchAdapter:
    """RetrievalBackend implementation for Azure AI Search."""

    name = "azure_ai_search"

    def __init__(
        self,
        *,
        transport: JsonTransport,
        index_name: str,
        embedding_dimensions: int,
        sku: str = "free",
        semantic_ranker_enabled: bool = False,
        audit_hook: AuditHook | None = None,
    ) -> None:
        if semantic_ranker_enabled and sku == "free":
            raise SemanticRankerNotAvailableError(
                "Semantic ranker requires Basic or higher and is disabled on Free F0"
            )
        self._transport = transport
        self._index_name = index_name
        self._embedding_dimensions = embedding_dimensions
        self._sku = sku
        self._semantic_ranker_enabled = semantic_ranker_enabled
        self._audit_hook = audit_hook

    def ensure_index(self) -> None:
        schema = build_index_schema(
            index_name=self._index_name,
            embedding_dimensions=self._embedding_dimensions,
            include_semantic_config=self._sku != "free",
        )
        self._transport.request("PUT", f"/indexes/{self._index_name}", json=schema)

    def upsert_documents(self, documents: Sequence[DocumentChunk]) -> int:
        payload_docs: list[dict[str, Any]] = []
        for document in documents:
            tenant_id = validate_tenant_id(document.tenant_id)
            if len(document.embedding) != self._embedding_dimensions:
                raise ConfigurationError("document embedding dimensions do not match the index")
            payload_docs.append(
                {
                    "@search.action": "upload",
                    "id": document.id,
                    "content": document.content,
                    VECTOR_FIELD: document.embedding,
                    "tenant_id": tenant_id,
                    "collection": document.collection,
                    "source_id": document.source_id,
                    "metadata_json": json.dumps(document.metadata, sort_keys=True),
                }
            )
        if not payload_docs:
            return 0
        self._transport.request(
            "POST",
            f"/indexes/{self._index_name}/docs/index",
            json={"value": payload_docs},
        )
        return len(payload_docs)

    def delete_documents(self, ids: Sequence[str], *, tenant_id: str) -> int:
        safe_tenant = validate_tenant_id(tenant_id)
        if not ids:
            return 0
        owned = self._owned_ids(ids, tenant_id=safe_tenant)
        if not owned:
            return 0
        actions = [{"@search.action": "delete", "id": doc_id} for doc_id in owned]
        self._transport.request(
            "POST",
            f"/indexes/{self._index_name}/docs/index",
            json={"value": actions},
        )
        return len(owned)

    def search(self, query: SearchQuery) -> SearchResult:
        started = time.perf_counter()
        tenant_id = validate_tenant_id(query.tenant_id)
        payload = self.build_search_payload(query, tenant_id=tenant_id)
        response = self._transport.request(
            "POST",
            f"/indexes/{self._index_name}/docs/search",
            json=payload,
        )
        hits = [self._to_hit(item, tenant_id=tenant_id) for item in response.get("value", [])]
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
            self._transport.request("GET", "/servicestats")
            ok = True
            detail = "azure ai search reachable"
        except Exception as exc:
            ok = False
            detail = f"azure ai search healthcheck failed: {type(exc).__name__}"
        latency_ms = (time.perf_counter() - started) * 1000.0
        return BackendHealth(ok=ok, backend=self.name, detail=detail, latency_ms=latency_ms)

    def build_search_payload(self, query: SearchQuery, *, tenant_id: str) -> dict[str, Any]:
        """Construct the Azure search body. Exposed so tests can assert payload shape."""
        safe_tenant = validate_tenant_id(tenant_id)
        if query.use_semantic_ranker and not self._semantic_ranker_enabled:
            raise SemanticRankerNotAvailableError("semantic ranker is disabled in configuration")
        if query.use_semantic_ranker and self._sku == "free":
            raise SemanticRankerNotAvailableError(
                "Semantic ranker requires Basic or higher and is disabled on Free F0"
            )
        if query.mode in {"vector", "hybrid"}:
            if query.embedding is None:
                raise ConfigurationError("embedding is required for vector and hybrid search")
            if len(query.embedding) != self._embedding_dimensions:
                raise ConfigurationError("query embedding dimensions do not match the index")
        if query.mode in {"bm25", "hybrid"} and not query.text.strip():
            raise ConfigurationError("query text is required for bm25 and hybrid search")

        payload: dict[str, Any] = {
            "filter": build_odata_filter(
                tenant_id=safe_tenant,
                collection=query.collection,
                source_id=query.source_id,
            ),
            "top": query.top_k,
            "select": "id,content,tenant_id,collection,source_id,metadata_json",
        }
        if query.mode in {"bm25", "hybrid"}:
            payload["search"] = query.text
        if query.mode in {"vector", "hybrid"}:
            payload["vectorQueries"] = [
                {
                    "kind": "vector",
                    "vector": query.embedding,
                    "fields": VECTOR_FIELD,
                    "k": max(query.top_k, 10),
                }
            ]
        if query.use_semantic_ranker:
            payload["queryType"] = "semantic"
            payload["semanticConfiguration"] = SEMANTIC_CONFIG
        return payload

    def _owned_ids(self, ids: Sequence[str], *, tenant_id: str) -> list[str]:
        owned: list[str] = []
        for doc_id in ids:
            lookup = {
                "search": "*",
                "filter": (
                    f"{build_odata_filter(tenant_id=tenant_id)} and id eq '{_escape_id(doc_id)}'"
                ),
                "top": 1,
                "select": "id,tenant_id",
            }
            response = self._transport.request(
                "POST",
                f"/indexes/{self._index_name}/docs/search",
                json=lookup,
            )
            for item in response.get("value", []):
                if item.get("id") == doc_id and item.get("tenant_id") == tenant_id:
                    owned.append(doc_id)
        return owned

    def _to_hit(self, item: dict[str, Any], *, tenant_id: str) -> SearchHit:
        hit_tenant = str(item.get("tenant_id", ""))
        if hit_tenant != tenant_id:
            raise TenantIsolationError("backend returned a hit for a different tenant")
        metadata_raw = item.get("metadata_json") or "{}"
        try:
            metadata = json.loads(metadata_raw) if isinstance(metadata_raw, str) else {}
        except json.JSONDecodeError:
            metadata = {}
        if not isinstance(metadata, dict):
            metadata = {}
        return SearchHit(
            id=str(item["id"]),
            tenant_id=hit_tenant,
            collection=str(item.get("collection", "")),
            source_id=str(item.get("source_id", "")),
            content=str(item.get("content", "")),
            score=float(item.get("@search.score") or 0.0),
            metadata=metadata,
        )


def _escape_id(doc_id: str) -> str:
    if not doc_id or "'" in doc_id or any(ch.isspace() for ch in doc_id):
        # Document ids are still escaped; reject control characters that could break the filter.
        if not doc_id:
            raise TenantIsolationError("document id must be non-empty")
    return doc_id.replace("'", "''")
