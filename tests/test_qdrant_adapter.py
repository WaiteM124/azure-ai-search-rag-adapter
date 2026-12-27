"""Qdrant adapter tenant filters and protocol behaviour."""

from __future__ import annotations

import pytest
from tests.helpers import DIMENSIONS, make_chunk

from azure_ai_search_rag_adapter.errors import TenantIsolationError
from azure_ai_search_rag_adapter.models import SearchQuery
from azure_ai_search_rag_adapter.qdrant_adapter import QdrantAdapter
from azure_ai_search_rag_adapter.scoring import embed_text


def test_qdrant_search_payload_requires_tenant_filter(qdrant_adapter: QdrantAdapter) -> None:
    payload = qdrant_adapter.build_search_payload(
        SearchQuery(
            tenant_id="tenant-alpha",
            text="hybrid retrieval",
            embedding=embed_text("hybrid retrieval", DIMENSIONS),
            mode="hybrid",
        ),
        tenant_id="tenant-alpha",
    )
    must = payload["filter"]["must"]
    assert {"key": "tenant_id", "match": {"value": "tenant-alpha"}} in must


def test_qdrant_delete_fails_closed_without_tenant(qdrant_adapter: QdrantAdapter) -> None:
    qdrant_adapter.upsert_documents([make_chunk("a1")])
    with pytest.raises(TenantIsolationError):
        qdrant_adapter.delete_documents(["a1"], tenant_id=" ")


def test_qdrant_does_not_leak_other_tenant(qdrant_adapter: QdrantAdapter) -> None:
    qdrant_adapter.upsert_documents(
        [
            make_chunk("a1", tenant_id="tenant-alpha", content="shared keywords"),
            make_chunk("b1", tenant_id="tenant-beta", content="shared keywords"),
        ]
    )
    result = qdrant_adapter.search(
        SearchQuery(tenant_id="tenant-alpha", text="shared keywords", mode="bm25")
    )
    assert [hit.id for hit in result.hits] == ["a1"]
