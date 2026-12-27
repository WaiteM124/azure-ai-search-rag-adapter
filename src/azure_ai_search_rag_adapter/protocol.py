"""Retrieval backend protocol. Azure AI Search and Qdrant both implement this."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from azure_ai_search_rag_adapter.models import (
    BackendHealth,
    DocumentChunk,
    SearchQuery,
    SearchResult,
)


@runtime_checkable
class RetrievalBackend(Protocol):
    """Drop-in retrieval surface used by existing RAG pipelines."""

    name: str

    def upsert_documents(self, documents: Sequence[DocumentChunk]) -> int:
        """Insert or replace chunks. Returns the number of accepted documents."""

    def delete_documents(self, ids: Sequence[str], *, tenant_id: str) -> int:
        """Delete chunks that belong to `tenant_id`. Missing tenant_id fails closed."""

    def search(self, query: SearchQuery) -> SearchResult:
        """Run BM25, vector, or hybrid retrieval scoped to `query.tenant_id`."""

    def ensure_index(self) -> None:
        """Create the index or collection if it does not already exist."""

    def healthcheck(self) -> BackendHealth:
        """Return backend liveness without leaking secrets."""


VectorStore = RetrievalBackend
