"""CLI schema validation and module entrypoint."""

from __future__ import annotations

from azure_ai_search_rag_adapter.cli import main


def test_validate_schema_succeeds() -> None:
    assert main(["validate-schema", "--dimensions", "32", "--sku", "free"]) == 0
