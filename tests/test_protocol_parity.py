"""Azure and Qdrant adapters honour the same RetrievalBackend protocol."""

from __future__ import annotations

from tests.helpers import DIMENSIONS, make_chunk

from azure_ai_search_rag_adapter.azure_adapter import AzureAISearchAdapter
from azure_ai_search_rag_adapter.factory import create_retrieval_backend
from azure_ai_search_rag_adapter.models import SearchQuery
from azure_ai_search_rag_adapter.protocol import RetrievalBackend
from azure_ai_search_rag_adapter.qdrant_adapter import QdrantAdapter
from azure_ai_search_rag_adapter.scoring import embed_text
from azure_ai_search_rag_adapter.settings import Settings


def test_adapters_implement_protocol(
    azure_adapter: AzureAISearchAdapter,
    qdrant_adapter: QdrantAdapter,
) -> None:
    assert isinstance(azure_adapter, RetrievalBackend)
    assert isinstance(qdrant_adapter, RetrievalBackend)


def test_factory_switches_backends(settings: Settings) -> None:
    qdrant = create_retrieval_backend(settings)
    assert qdrant.name == "qdrant"
    azure_settings = Settings(
        _env_file=None,
        app_env="local",
        rag_vector_backend="azure_ai_search",
        rag_use_fakes=True,
        rag_embedding_dimensions=DIMENSIONS,
    )
    azure = create_retrieval_backend(azure_settings)
    assert azure.name == "azure_ai_search"


def test_hybrid_search_parity_on_shared_corpus(
    azure_adapter: AzureAISearchAdapter,
    qdrant_adapter: QdrantAdapter,
) -> None:
    chunks = [
        make_chunk("a1", content="hybrid retrieval uses reciprocal rank fusion"),
        make_chunk("a2", content="bm25 keyword ranking for lexical search"),
        make_chunk("a3", content="unrelated cooking recipe for soup"),
    ]
    azure_adapter.upsert_documents(chunks)
    qdrant_adapter.upsert_documents(chunks)
    query = SearchQuery(
        tenant_id="tenant-alpha",
        text="reciprocal rank fusion hybrid",
        embedding=embed_text("reciprocal rank fusion hybrid", DIMENSIONS),
        mode="hybrid",
        top_k=3,
    )
    azure_ids = [hit.id for hit in azure_adapter.search(query).hits]
    qdrant_ids = [hit.id for hit in qdrant_adapter.search(query).hits]
    assert azure_ids[0] == "a1"
    assert qdrant_ids[0] == "a1"
    assert azure_adapter.healthcheck().ok is True
    assert qdrant_adapter.healthcheck().ok is True
