# Threat model

**Status:** Filled in for the Azure AI Search RAG adapter.
**Last updated:** 2026-12-27

Keep this document generic and public-safe. Do not name clients, and do not include secrets, real account IDs, or production URLs that are not already public.

## Purpose and scope

This library is a retrieval adapter. Callers already chunk documents, create embeddings, assemble prompts, and run eval gates. In scope: the Python adapters, tenant filters, auth, URL validation, audit hashing, Terraform for Azure AI Search, and the offline eval gate. Out of scope: the caller's chunker, embedding model, prompt policy, and Azure subscription governance.

## Assets

| Asset | Sensitivity | Notes |
|---|---|---|
| Indexed chunks and embeddings | High | Tenant-scoped retrieval corpus |
| Tenant identifiers | High | Isolation boundary |
| Search API keys and Entra tokens | Critical | Environment or Managed Identity only |
| Audit hashes and hit counts | Medium | Tamper-evident query hash; no raw query text |
| Terraform state | High | May contain resource IDs; keep state out of git |

## Trust boundaries

| Boundary | Inside | Outside |
|---|---|---|
| Caller to adapter | Validated `SearchQuery` / `DocumentChunk` | Pipeline code and end-user text |
| Adapter to Azure AI Search or Qdrant | HTTPS client, auth headers, tenant filters | Search service |
| CI to repository | Offline fakes, least-privilege workflows | Fork pull requests |
| Terraform to Azure | Opt-in module | Subscription and RBAC assignments |

## Prompt injection

The adapter returns retrieved text to the caller. Retrieved content is untrusted. Prompt-injection controls belong in the caller's prompt layer. This library still refuses to let query strings rewrite tenant filters.

## Data leakage

- Missing or malformed `tenant_id` fails closed.
- Search hits whose `tenant_id` does not match the query are rejected.
- Deletes are tenant-scoped.
- Audit events store a SHA-256 query hash, not raw text or embeddings.

## Secrets

- `.env.example` holds placeholders only.
- API keys are `SecretStr` and redacted from adapter `repr`.
- Production prefers Managed Identity. API keys outside `local` require `AZURE_SEARCH_ALLOW_API_KEY=true`.

## Abuse and cost

- Default Terraform creates nothing (`enable_ai_search = false`, Free F0, £0).
- Semantic ranker is refused on Free F0.
- Offline evals make no network calls.

## Mitigations

| Threat | Mitigation | Status |
|---|---|---|
| Cross-tenant retrieval | Allowlisted `tenant_id`, escaped OData / Qdrant filters | Implemented |
| OData filter injection | Allowlist plus quote/escape helpers | Implemented |
| SSRF / unsafe endpoints | HTTPS required; localhost HTTP only | Implemented |
| Secret leakage | Env vars, SecretStr, no keys in audit logs | Implemented |
| Quality regression | Offline Recall@5 / MRR@10 eval gate | Implemented |
| Idle cloud cost | Opt-in Terraform, Free F0 default | Implemented |

## Residual risks

- Live Qdrant BM25 currently ranks tenant-scoped scrolled points in process, which is a scale limit.
- In-memory fakes approximate Azure ranking; they are for CI parity, not a substitute for a live service check.
- A public repository means schema and eval cases are world-readable.
