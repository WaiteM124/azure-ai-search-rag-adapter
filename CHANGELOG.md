# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Typed `RetrievalBackend` protocol with Azure AI Search and Qdrant adapters, selected by `RAG_VECTOR_BACKEND`.
- Fail-closed tenant isolation, OData filter escaping, HTTPS endpoint validation, and Managed Identity authentication with API-key fallback for local/dev.
- Opt-in Terraform module for Azure AI Search in UK South, defaulting to Free F0 and `enable_ai_search = false`.
- Deterministic offline retrieval eval gate reporting Recall@5 and MRR@10 for BM25, vector, and hybrid RRF.
- Engineering standards carried over from `WaiteM124/ai-project-template`.
