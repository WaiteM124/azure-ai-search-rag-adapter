"""Shared fixtures. Settings always ignore a developer `.env` file."""

from __future__ import annotations

import pytest
from tests.helpers import DIMENSIONS

from azure_ai_search_rag_adapter.azure_adapter import AzureAISearchAdapter
from azure_ai_search_rag_adapter.fakes import AzureSearchMemoryTransport, QdrantMemoryTransport
from azure_ai_search_rag_adapter.qdrant_adapter import QdrantAdapter
from azure_ai_search_rag_adapter.settings import Settings, clear_settings_cache


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("RAG_VECTOR_BACKEND", "qdrant")
    monkeypatch.setenv("RAG_USE_FAKES", "true")
    monkeypatch.setenv("RAG_EMBEDDING_DIMENSIONS", str(DIMENSIONS))
    clear_settings_cache()
    yield
    clear_settings_cache()


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None)


@pytest.fixture
def azure_transport() -> AzureSearchMemoryTransport:
    return AzureSearchMemoryTransport()


@pytest.fixture
def qdrant_transport() -> QdrantMemoryTransport:
    return QdrantMemoryTransport()


@pytest.fixture
def azure_adapter(azure_transport: AzureSearchMemoryTransport) -> AzureAISearchAdapter:
    adapter = AzureAISearchAdapter(
        transport=azure_transport,
        index_name="rag-chunks",
        embedding_dimensions=DIMENSIONS,
        sku="free",
    )
    adapter.ensure_index()
    return adapter


@pytest.fixture
def qdrant_adapter(qdrant_transport: QdrantMemoryTransport) -> QdrantAdapter:
    adapter = QdrantAdapter(
        transport=qdrant_transport,
        collection="rag-chunks",
        embedding_dimensions=DIMENSIONS,
    )
    adapter.ensure_index()
    return adapter
