"""Structured audit hook. Records a tamper-evident query hash, never secrets or PII."""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable
from typing import Any

from azure_ai_search_rag_adapter.models import SearchQuery

LOGGER = logging.getLogger("azure_ai_search_rag_adapter")

AuditHook = Callable[[dict[str, Any]], None]


def canonical_query_payload(query: SearchQuery) -> dict[str, Any]:
    """Stable, non-PII query fingerprint inputs. Document text is hashed, not stored."""
    text_digest = hashlib.sha256(query.text.encode("utf-8")).hexdigest()
    embedding_digest = None
    if query.embedding is not None:
        encoded = json.dumps(query.embedding, separators=(",", ":")).encode("utf-8")
        embedding_digest = hashlib.sha256(encoded).hexdigest()
    return {
        "tenant_id": query.tenant_id,
        "mode": query.mode,
        "top_k": query.top_k,
        "collection": query.collection,
        "source_id": query.source_id,
        "use_semantic_ranker": query.use_semantic_ranker,
        "text_sha256": text_digest,
        "embedding_sha256": embedding_digest,
    }


def tamper_evident_query_hash(query: SearchQuery) -> str:
    """SHA-256 over the canonical query payload. Tamper-evident, not a secret."""
    payload = json.dumps(canonical_query_payload(query), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def emit_audit_event(
    *,
    backend: str,
    query: SearchQuery,
    latency_ms: float,
    hit_count: int,
    hook: AuditHook | None = None,
) -> dict[str, Any]:
    """Emit one audit record. Never includes raw query text, embeddings, or secrets."""
    event = {
        "event": "retrieval_query",
        "backend": backend,
        "query_hash": tamper_evident_query_hash(query),
        "latency_ms": round(latency_ms, 3),
        "hit_count": hit_count,
        "mode": query.mode,
        "top_k": query.top_k,
        "tenant_id": query.tenant_id,
    }
    LOGGER.info("retrieval_query", extra=event)
    if hook is not None:
        hook(event)
    return event
