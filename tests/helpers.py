"""Shared test helpers."""

from __future__ import annotations

from azure_ai_search_rag_adapter.models import DocumentChunk
from azure_ai_search_rag_adapter.scoring import embed_text

DIMENSIONS = 32


def make_chunk(
    doc_id: str,
    *,
    tenant_id: str = "tenant-alpha",
    content: str = "hybrid retrieval with bm25 and vectors",
    collection: str = "kb",
    source_id: str = "doc-1",
) -> DocumentChunk:
    return DocumentChunk(
        id=doc_id,
        tenant_id=tenant_id,
        collection=collection,
        source_id=source_id,
        content=content,
        embedding=embed_text(content, DIMENSIONS),
    )
