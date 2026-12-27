"""CLI for schema validation and the offline retrieval benchmark."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from azure_ai_search_rag_adapter.schema import build_index_schema, validate_index_schema
from azure_ai_search_rag_adapter.settings import Settings, clear_settings_cache


def _cmd_validate_schema(dimensions: int, index_name: str, sku: str) -> int:
    schema = build_index_schema(
        index_name=index_name,
        embedding_dimensions=dimensions,
        include_semantic_config=sku != "free",
    )
    problems = validate_index_schema(schema, embedding_dimensions=dimensions)
    print(json.dumps({"schema": schema, "problems": problems}, indent=2))
    return 1 if problems else 0


def _cmd_benchmark() -> int:
    evals_dir = Path(__file__).resolve().parents[2] / "evals"
    sys.path.insert(0, str(evals_dir.parent))
    from evals.run_offline import main as run_eval

    return run_eval()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="azure_ai_search_rag_adapter",
        description="Validate Azure AI Search schema or run the offline retrieval benchmark.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate-schema", help="Print and validate the index schema")
    validate.add_argument("--dimensions", type=int, default=32)
    validate.add_argument("--index-name", default="rag-chunks")
    validate.add_argument("--sku", default="free")

    sub.add_parser("benchmark", help="Run the deterministic offline retrieval eval")

    args = parser.parse_args(argv)
    if args.command == "validate-schema":
        return _cmd_validate_schema(args.dimensions, args.index_name, args.sku)
    if args.command == "benchmark":
        return _cmd_benchmark()
    parser.error(f"unknown command {args.command}")
    return 2


def load_settings_or_exit() -> Settings:
    clear_settings_cache()
    return Settings()
