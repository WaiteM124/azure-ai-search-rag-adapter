"""Audit hook records a tamper-evident hash and omits query text."""

from __future__ import annotations

from tests.helpers import make_chunk

from azure_ai_search_rag_adapter.azure_adapter import AzureAISearchAdapter
from azure_ai_search_rag_adapter.fakes import AzureSearchMemoryTransport
from azure_ai_search_rag_adapter.models import SearchQuery


def test_audit_event_contains_hash_not_raw_query(
    azure_transport: AzureSearchMemoryTransport,
) -> None:
    events: list[dict[str, object]] = []
    adapter = AzureAISearchAdapter(
        transport=azure_transport,
        index_name="rag-chunks",
        embedding_dimensions=32,
        audit_hook=events.append,
    )
    adapter.ensure_index()
    adapter.upsert_documents([make_chunk("a1")])
    result = adapter.search(
        SearchQuery(tenant_id="tenant-alpha", text="hybrid retrieval", mode="bm25")
    )
    assert result.query_hash
    assert events
    event = events[0]
    assert event["query_hash"] == result.query_hash
    assert "hybrid retrieval" not in str(event)
    assert event["backend"] == "azure_ai_search"
    assert event["hit_count"] == len(result.hits)
