"""Cloud-agnostic retrieval adapters for Azure AI Search and Qdrant."""

from azure_ai_search_rag_adapter.azure_adapter import AzureAISearchAdapter
from azure_ai_search_rag_adapter.factory import create_retrieval_backend
from azure_ai_search_rag_adapter.models import (
    BackendHealth,
    DocumentChunk,
    SearchHit,
    SearchQuery,
    SearchResult,
)
from azure_ai_search_rag_adapter.protocol import RetrievalBackend, VectorStore
from azure_ai_search_rag_adapter.qdrant_adapter import QdrantAdapter
from azure_ai_search_rag_adapter.settings import Settings, get_settings

__all__ = [
    "AzureAISearchAdapter",
    "BackendHealth",
    "DocumentChunk",
    "QdrantAdapter",
    "RetrievalBackend",
    "SearchHit",
    "SearchQuery",
    "SearchResult",
    "Settings",
    "VectorStore",
    "create_retrieval_backend",
    "get_settings",
]
