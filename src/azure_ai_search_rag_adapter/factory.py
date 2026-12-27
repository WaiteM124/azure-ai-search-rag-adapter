"""Create a RetrievalBackend from settings. Switch with RAG_VECTOR_BACKEND."""

from __future__ import annotations

from typing import Any

from azure_ai_search_rag_adapter.auth import build_azure_auth
from azure_ai_search_rag_adapter.azure_adapter import AzureAISearchAdapter
from azure_ai_search_rag_adapter.errors import ConfigurationError
from azure_ai_search_rag_adapter.fakes import AzureSearchMemoryTransport, QdrantMemoryTransport
from azure_ai_search_rag_adapter.protocol import RetrievalBackend
from azure_ai_search_rag_adapter.qdrant_adapter import QdrantAdapter
from azure_ai_search_rag_adapter.security import validate_backend_url
from azure_ai_search_rag_adapter.settings import Settings
from azure_ai_search_rag_adapter.telemetry import AuditHook
from azure_ai_search_rag_adapter.transports import AzureSearchHttpTransport, QdrantHttpTransport


def create_retrieval_backend(
    settings: Settings,
    *,
    azure_transport: Any | None = None,
    qdrant_transport: Any | None = None,
    credential: Any | None = None,
    audit_hook: AuditHook | None = None,
) -> RetrievalBackend:
    """Return the configured backend. Fakes are used when RAG_USE_FAKES is true."""
    if settings.rag_vector_backend == "azure_ai_search":
        transport = azure_transport
        if transport is None:
            if settings.rag_use_fakes:
                transport = AzureSearchMemoryTransport()
            else:
                endpoint = validate_backend_url(
                    settings.azure_search_endpoint, purpose="Azure AI Search"
                )
                api_key = (
                    settings.azure_search_api_key.get_secret_value()
                    if settings.azure_search_api_key is not None
                    else None
                )
                prefer_api_key = bool(api_key) and (
                    settings.app_env == "local" or settings.azure_search_allow_api_key
                )
                auth = build_azure_auth(
                    api_key=api_key,
                    credential=credential,
                    prefer_api_key=prefer_api_key and credential is None,
                )
                transport = AzureSearchHttpTransport(
                    endpoint=endpoint,
                    api_version=settings.azure_search_api_version,
                    auth=auth,
                )
        return AzureAISearchAdapter(
            transport=transport,
            index_name=settings.azure_search_index,
            embedding_dimensions=settings.rag_embedding_dimensions,
            sku=settings.azure_search_sku,
            semantic_ranker_enabled=settings.azure_search_semantic_ranker,
            audit_hook=audit_hook,
        )

    if settings.rag_vector_backend == "qdrant":
        transport = qdrant_transport
        if transport is None:
            if settings.rag_use_fakes:
                transport = QdrantMemoryTransport()
            else:
                url = validate_backend_url(settings.qdrant_url, purpose="Qdrant")
                api_key = (
                    settings.qdrant_api_key.get_secret_value()
                    if settings.qdrant_api_key is not None
                    else None
                )
                transport = QdrantHttpTransport(url=url, api_key=api_key)
        return QdrantAdapter(
            transport=transport,
            collection=settings.qdrant_collection,
            embedding_dimensions=settings.rag_embedding_dimensions,
            audit_hook=audit_hook,
        )

    raise ConfigurationError(f"unsupported RAG_VECTOR_BACKEND {settings.rag_vector_backend}")
