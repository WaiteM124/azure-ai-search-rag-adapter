"""Azure adapter payload construction, tenant isolation, and semantic ranker guardrails."""

from __future__ import annotations

import pytest
from tests.helpers import DIMENSIONS, make_chunk

from azure_ai_search_rag_adapter.azure_adapter import AzureAISearchAdapter
from azure_ai_search_rag_adapter.errors import SemanticRankerNotAvailableError, TenantIsolationError
from azure_ai_search_rag_adapter.fakes import AzureSearchMemoryTransport
from azure_ai_search_rag_adapter.models import SearchQuery
from azure_ai_search_rag_adapter.scoring import embed_text


def test_hybrid_payload_includes_bm25_vector_and_tenant_filter(
    azure_adapter: AzureAISearchAdapter,
    azure_transport: AzureSearchMemoryTransport,
) -> None:
    azure_adapter.upsert_documents([make_chunk("a1")])
    query = SearchQuery(
        tenant_id="tenant-alpha",
        text="hybrid retrieval",
        embedding=embed_text("hybrid retrieval", DIMENSIONS),
        mode="hybrid",
        top_k=5,
    )
    payload = azure_adapter.build_search_payload(query, tenant_id="tenant-alpha")
    assert payload["search"] == "hybrid retrieval"
    assert payload["vectorQueries"][0]["kind"] == "vector"
    assert payload["vectorQueries"][0]["fields"] == "content_vector"
    assert payload["filter"] == "tenant_id eq 'tenant-alpha'"
    azure_adapter.search(query)
    assert azure_transport.last_search_payload is not None
    assert azure_transport.last_search_payload["filter"] == "tenant_id eq 'tenant-alpha'"


def test_search_requires_tenant_id(azure_adapter: AzureAISearchAdapter) -> None:
    query = SearchQuery(tenant_id="tenant-alpha", text="hybrid", mode="bm25")
    object.__setattr__(query, "tenant_id", "")
    with pytest.raises(TenantIsolationError):
        azure_adapter.search(query)


def test_delete_requires_tenant_and_does_not_cross_tenants(
    azure_adapter: AzureAISearchAdapter,
) -> None:
    azure_adapter.upsert_documents(
        [
            make_chunk("shared", tenant_id="tenant-alpha", content="alpha document"),
            make_chunk("beta-1", tenant_id="tenant-beta", content="beta document"),
        ]
    )
    with pytest.raises(TenantIsolationError):
        azure_adapter.delete_documents(["shared"], tenant_id="")
    deleted = azure_adapter.delete_documents(["shared", "beta-1"], tenant_id="tenant-alpha")
    assert deleted == 1
    remaining = azure_adapter.search(
        SearchQuery(tenant_id="tenant-beta", text="beta document", mode="bm25")
    )
    assert [hit.id for hit in remaining.hits] == ["beta-1"]


def test_semantic_ranker_blocked_on_free_sku(azure_transport: AzureSearchMemoryTransport) -> None:
    with pytest.raises(SemanticRankerNotAvailableError):
        AzureAISearchAdapter(
            transport=azure_transport,
            index_name="rag-chunks",
            embedding_dimensions=DIMENSIONS,
            sku="free",
            semantic_ranker_enabled=True,
        )


def test_semantic_ranker_payload_on_basic(azure_transport: AzureSearchMemoryTransport) -> None:
    adapter = AzureAISearchAdapter(
        transport=azure_transport,
        index_name="rag-chunks",
        embedding_dimensions=DIMENSIONS,
        sku="basic",
        semantic_ranker_enabled=True,
    )
    payload = adapter.build_search_payload(
        SearchQuery(
            tenant_id="tenant-alpha",
            text="hybrid retrieval",
            embedding=embed_text("hybrid retrieval", DIMENSIONS),
            mode="hybrid",
            use_semantic_ranker=True,
        ),
        tenant_id="tenant-alpha",
    )
    assert payload["queryType"] == "semantic"
    assert payload["semanticConfiguration"] == "rag-semantic"


def test_search_does_not_return_other_tenant_hits(azure_adapter: AzureAISearchAdapter) -> None:
    azure_adapter.upsert_documents(
        [
            make_chunk("a1", tenant_id="tenant-alpha", content="alpha hybrid retrieval"),
            make_chunk("b1", tenant_id="tenant-beta", content="alpha hybrid retrieval"),
        ]
    )
    result = azure_adapter.search(
        SearchQuery(tenant_id="tenant-alpha", text="hybrid retrieval", mode="bm25")
    )
    assert result.hits
    assert all(hit.tenant_id == "tenant-alpha" for hit in result.hits)
    assert all(hit.id != "b1" for hit in result.hits)
