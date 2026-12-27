# ADR-0001: Azure AI Search hybrid RAG adapter

**Status:** Accepted
**Date:** 2026-12-27

---

## Context

Existing RAG pipelines already own chunking, embeddings, prompt assembly, and eval gates. Some of those services retrieve from Qdrant. The requirement is a configuration switch onto Microsoft Azure AI Search — BM25, vector, hybrid RRF, and optional semantic ranker — without rewriting the rest of the pipeline.

The adapter must fail closed on tenant isolation, keep production authentication on Microsoft Entra ID / Managed Identity, and keep idle Azure cost at £0 unless someone opts in.

## Decision

Ship a typed `RetrievalBackend` protocol (`upsert_documents`, `delete_documents`, `search`, `ensure_index`, `healthcheck`) with two implementations:

- `AzureAISearchAdapter` for Azure AI Search hybrid retrieval.
- `QdrantAdapter` for drop-in parity with current Qdrant-backed services.

`create_retrieval_backend(settings)` selects the backend from `RAG_VECTOR_BACKEND=qdrant|azure_ai_search`.

Security defaults:

- Every search and delete requires a non-empty `tenant_id` that matches a strict allowlist.
- OData filters are built only through quoting and escaping helpers.
- Remote endpoints must be HTTPS. `http://localhost` and `http://127.0.0.1` are allowed for emulators and tests.
- Production authentication prefers `DefaultAzureCredential` / Managed Identity. API keys are a local/dev fallback.
- Semantic ranker is refused on Free F0.

Infrastructure is an opt-in Terraform module in UK South, defaulting to `sku = "free"` and `enable_ai_search = false`.

## Alternatives

- **Keep self-hosted Qdrant only.** Lowest change for current pipelines, and the parity adapter remains available. It does not give a managed Azure hybrid + semantic ranker path.
- **pgvector on PostgreSQL.** Attractive when the system of record is already Postgres. It does not provide Azure AI Search BM25 + HNSW hybrid ranking or the semantic ranker, and it would still need a retrieval adapter.
- **Call Azure AI Search SDK directly from each pipeline.** Faster first integration, but every service would re-implement tenant filters, auth, schema, and eval comparison.

## Free F0 vs Basic

| Tier | List price (UK South) | Fit |
|---|---|---|
| Free F0 | £0/month | Offline-to-live smoke tests, 50 MB, 3 indexes, no semantic ranker |
| Basic | £0.0770/hour, about £56.21/month at 730 hours (US list $73.73/month) | Semantic ranker, higher storage, production candidate |

List prices are estimates, not quotes. Azure converts USD list prices with its monthly London closing spot rate.

## Consequences

- Pipelines can switch retrieval backends through configuration.
- Offline CI uses in-memory fakes; live Azure tests stay manual.
- Qdrant BM25 on the live REST path scrolls tenant-scoped points and ranks locally, which is acceptable for moderate tenant collections and is documented as a scale limit.
- Semantic ranker and Basic SKU cost money; the default stack does not create them.
