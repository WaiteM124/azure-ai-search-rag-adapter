"""Index schema generation and validation."""

from __future__ import annotations

from azure_ai_search_rag_adapter.schema import build_index_schema, validate_index_schema


def test_schema_includes_hnsw_and_filterable_tenant_fields() -> None:
    schema = build_index_schema(index_name="rag-chunks", embedding_dimensions=32)
    problems = validate_index_schema(schema, embedding_dimensions=32)
    assert problems == []
    fields = {field["name"]: field for field in schema["fields"]}
    assert fields["tenant_id"]["filterable"] is True
    assert fields["collection"]["filterable"] is True
    assert fields["source_id"]["filterable"] is True
    assert fields["content_vector"]["dimensions"] == 32
    assert schema["vectorSearch"]["algorithms"][0]["kind"] == "hnsw"


def test_schema_dimension_mismatch_is_reported() -> None:
    schema = build_index_schema(index_name="rag-chunks", embedding_dimensions=32)
    problems = validate_index_schema(schema, embedding_dimensions=16)
    assert any("dimensions" in problem for problem in problems)
