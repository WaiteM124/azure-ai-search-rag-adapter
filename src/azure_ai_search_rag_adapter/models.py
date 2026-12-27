"""Typed retrieval contracts shared by every backend."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

SearchMode = Literal["bm25", "vector", "hybrid"]


class DocumentChunk(BaseModel):
    """One indexed chunk. Embeddings are produced by the caller's pipeline."""

    id: str = Field(min_length=1, max_length=1024)
    tenant_id: str
    collection: str = Field(min_length=1, max_length=128)
    source_id: str = Field(min_length=1, max_length=256)
    content: str
    embedding: list[float]
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("id", "collection", "source_id")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("value must be non-empty")
        return stripped


class SearchQuery(BaseModel):
    """A tenant-scoped retrieval request."""

    tenant_id: str
    text: str = ""
    embedding: list[float] | None = None
    top_k: int = Field(default=5, ge=1, le=50)
    mode: SearchMode = "hybrid"
    collection: str | None = None
    source_id: str | None = None
    use_semantic_ranker: bool = False


class SearchHit(BaseModel):
    """One retrieved chunk."""

    id: str
    tenant_id: str
    collection: str
    source_id: str
    content: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class SearchResult(BaseModel):
    """Search response plus timing for the audit hook."""

    hits: list[SearchHit]
    backend: str
    mode: SearchMode
    latency_ms: float
    query_hash: str


class BackendHealth(BaseModel):
    """Healthcheck payload. `ok` is false when the backend cannot serve traffic."""

    ok: bool
    backend: str
    detail: str
    latency_ms: float
