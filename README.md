# Azure AI Search RAG adapter

Production-grade retrieval adapter that lets an existing RAG pipeline switch from Qdrant to Microsoft Azure AI Search through configuration. Chunking, embeddings, prompt logic, and eval gates stay in the caller.

The Azure backend runs BM25 lexical search, HNSW vector search, and hybrid Reciprocal Rank Fusion (RRF). Semantic ranker is optional and requires Basic or higher.

## Architecture

```
RAG pipeline (chunk, embed, prompt, eval)
        │
        ▼
create_retrieval_backend(settings)
        │
        ├── RAG_VECTOR_BACKEND=qdrant            → QdrantAdapter
        └── RAG_VECTOR_BACKEND=azure_ai_search   → AzureAISearchAdapter
                                                      ├── BM25
                                                      ├── HNSW vectors
                                                      ├── hybrid RRF
                                                      └── optional semantic ranker (Basic+)
```

Both adapters implement the same `RetrievalBackend` protocol: `upsert_documents`, `delete_documents`, `search`, `ensure_index`, `healthcheck`.

Decision record: [ADR-0001](docs/decisions/ADR-0001-azure-ai-search-hybrid-rag-adapter.md).

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
cp .env.example .env   # set APP_ENV=local; never commit .env
make install
```

Keep the current Qdrant path:

```bash
export APP_ENV=local
export RAG_VECTOR_BACKEND=qdrant
export RAG_USE_FAKES=true
python -c "from azure_ai_search_rag_adapter import Settings, create_retrieval_backend; print(create_retrieval_backend(Settings()).name)"
```

Switch to Azure AI Search:

```bash
export RAG_VECTOR_BACKEND=azure_ai_search
export RAG_USE_FAKES=true
```

For a live service, set `RAG_USE_FAKES=false` and `AZURE_SEARCH_ENDPOINT=https://<SEARCH_SERVICE_NAME>.search.windows.net`. Prefer Managed Identity (`az login` locally, or a managed identity in Azure). `AZURE_SEARCH_API_KEY` is a local/dev fallback only.

```python
from azure_ai_search_rag_adapter import (
    DocumentChunk,
    SearchQuery,
    Settings,
    create_retrieval_backend,
)

backend = create_retrieval_backend(Settings())
backend.ensure_index()
backend.upsert_documents(
    [
        DocumentChunk(
            id="chunk-1",
            tenant_id="tenant-alpha",
            collection="kb",
            source_id="handbook",
            content="Hybrid retrieval fuses BM25 and vector ranks.",
            embedding=[0.0] * 32,  # replace with your pipeline embedding
        )
    ]
)
result = backend.search(
    SearchQuery(
        tenant_id="tenant-alpha",
        text="hybrid retrieval",
        embedding=[0.0] * 32,
        mode="hybrid",
        top_k=5,
    )
)
```

CLI:

```bash
python -m azure_ai_search_rag_adapter validate-schema --dimensions 32 --sku free
python -m azure_ai_search_rag_adapter benchmark
```

## Free F0 live test (£0)

1. Leave Terraform `enable_ai_search = false` until you intend to create a service.
2. Opt in with the Free F0 example in `infra/terraform/examples/free_f0/` (`sku = "free"`, UK South).
3. Free F0 list price is **£0/month**, up to 50 MB and 3 indexes. Semantic ranker stays disabled.
4. Assign Search Index Data Contributor to the identity that will index and query.
5. Point `AZURE_SEARCH_ENDPOINT` at the service HTTPS endpoint and run a tenant-scoped upsert/search.

One Free F0 service is allowed per subscription. Microsoft may delete a free service after extended inactivity.

## Security model

- **Fail closed.** Missing `APP_ENV`, missing or malformed `tenant_id`, and unsafe URLs are denied.
- **Tenant isolation.** Every search and delete requires `tenant_id` matching `^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`. OData filters quote and escape values; raw user strings are never interpolated.
- **HTTPS.** Remote endpoints must use HTTPS. `http://localhost` and `http://127.0.0.1` are allowed for emulators and tests. `file:` URLs are refused.
- **Auth.** Production uses Microsoft Entra ID `DefaultAzureCredential` / Managed Identity. API keys are a local/dev fallback.
- **Audit.** Each query emits a tamper-evident SHA-256 hash, latency, hit count, and backend name. Raw secrets and document text are not logged.

See [docs/threat-model.md](docs/threat-model.md).

## Cost (UK South list prices)

List prices are estimates, not quotes. Azure converts USD list prices using its monthly London closing spot rate. Enterprise agreements differ.

| Item | List price | Notes |
|---|---|---|
| Terraform default (`enable_ai_search = false`) | £0 | No search service is created |
| Free F0 | £0/month | 50 MB, 3 indexes, semantic ranker disabled |
| Basic | £0.0770/hour ≈ £56.21/month at 730 hours | US pricing page lists $73.73/month. Semantic ranker available |
| Semantic ranker | first 1,000 requests/month free, then £0.7625 / 1,000 queries | US pricing page lists $1 / 1,000 after the free allowance |

## Eval gate

`make eval` runs a deterministic offline benchmark on in-memory fakes (no network). It reports Recall@5, MRR@10, and measured latency for BM25, vector, and hybrid modes on both adapters, and fails if Recall@5 or MRR@10 regress against `evals/baseline.json`.

## Development

```bash
make lint
make typecheck
make security
make test
make eval
make terraform-check
```

Every change goes through a pull request against `main`. See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).

## Licence

[MIT](LICENSE) © 2026 Miles Waite
