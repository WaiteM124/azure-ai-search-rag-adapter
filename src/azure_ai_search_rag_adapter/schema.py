"""Azure AI Search index schema for hybrid RAG retrieval."""

from __future__ import annotations

from typing import Any

VECTOR_FIELD = "content_vector"
VECTOR_PROFILE = "vector-profile"
HNSW_CONFIG = "hnsw-config"
SEMANTIC_CONFIG = "rag-semantic"


def build_index_schema(
    *,
    index_name: str,
    embedding_dimensions: int,
    include_semantic_config: bool = True,
) -> dict[str, Any]:
    """Return a create-index payload with HNSW vectors and filterable tenant fields."""
    if embedding_dimensions < 1 or embedding_dimensions > 4096:
        raise ValueError("embedding_dimensions must be between 1 and 4096")
    schema: dict[str, Any] = {
        "name": index_name,
        "fields": [
            {
                "name": "id",
                "type": "Edm.String",
                "key": True,
                "filterable": True,
                "retrievable": True,
            },
            {
                "name": "content",
                "type": "Edm.String",
                "searchable": True,
                "retrievable": True,
            },
            {
                "name": VECTOR_FIELD,
                "type": "Collection(Edm.Single)",
                "searchable": True,
                "retrievable": False,
                "dimensions": embedding_dimensions,
                "vectorSearchProfile": VECTOR_PROFILE,
            },
            {
                "name": "tenant_id",
                "type": "Edm.String",
                "filterable": True,
                "retrievable": True,
                "searchable": False,
            },
            {
                "name": "collection",
                "type": "Edm.String",
                "filterable": True,
                "retrievable": True,
                "searchable": False,
            },
            {
                "name": "source_id",
                "type": "Edm.String",
                "filterable": True,
                "retrievable": True,
                "searchable": False,
            },
            {
                "name": "metadata_json",
                "type": "Edm.String",
                "retrievable": True,
                "searchable": False,
                "filterable": False,
            },
        ],
        "vectorSearch": {
            "algorithms": [
                {
                    "name": HNSW_CONFIG,
                    "kind": "hnsw",
                    "hnswParameters": {
                        "m": 4,
                        "efConstruction": 400,
                        "efSearch": 500,
                        "metric": "cosine",
                    },
                }
            ],
            "profiles": [
                {
                    "name": VECTOR_PROFILE,
                    "algorithm": HNSW_CONFIG,
                }
            ],
        },
    }
    if include_semantic_config:
        schema["semantic"] = {
            "configurations": [
                {
                    "name": SEMANTIC_CONFIG,
                    "prioritizedFields": {
                        "prioritizedContentFields": [{"fieldName": "content"}],
                    },
                }
            ]
        }
    return schema


def validate_index_schema(schema: dict[str, Any], *, embedding_dimensions: int) -> list[str]:
    """Return a list of schema problems. Empty means the schema is acceptable."""
    problems: list[str] = []
    fields = {field.get("name"): field for field in schema.get("fields", [])}
    required = ("id", "content", VECTOR_FIELD, "tenant_id", "collection", "source_id")
    for name in required:
        if name not in fields:
            problems.append(f"missing field {name}")
    tenant = fields.get("tenant_id")
    if tenant is not None and not tenant.get("filterable"):
        problems.append("tenant_id must be filterable")
    vector = fields.get(VECTOR_FIELD)
    if vector is not None:
        if vector.get("dimensions") != embedding_dimensions:
            problems.append("content_vector dimensions do not match configuration")
        if vector.get("vectorSearchProfile") != VECTOR_PROFILE:
            problems.append("content_vector is missing the HNSW vector profile")
    algorithms = schema.get("vectorSearch", {}).get("algorithms", [])
    if not any(item.get("kind") == "hnsw" for item in algorithms):
        problems.append("vectorSearch must include an HNSW algorithm")
    return problems
