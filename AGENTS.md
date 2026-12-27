# AGENTS.md — contributor & agent guide

Single source of truth for humans and AI agents (including Cursor) working in this repository.

**Product:** A production-grade, cloud-agnostic Python retrieval adapter that lets existing RAG pipelines (for example Qdrant-backed services) switch to Microsoft Azure AI Search — BM25, vector, hybrid RRF, and optional semantic ranker — through configuration, without rewriting chunking, embeddings, prompt logic, or eval gates. Terraform for the search service is opt-in and defaults to the Free F0 tier in UK South.

**Owner:** Miles Waite

**This repository is public unless you change its visibility.** Treat every commit as world-readable.

---

## Non-negotiable principles

1. **Every change goes through a pull request.** Do not commit or push straight to the default branch (`main`), including from a local machine. Open a branch, open a PR, and wait for CI to go green. The only exception is the initial commit that created a brand-new empty repository (see [ADR-001](docs/decisions/ADR-001-use-ai-project-template.md)).
2. **No secrets.** Never commit secrets, API keys, tokens, private keys, or real cloud account IDs. Use environment variables and `.env.example` with placeholders only. If a secret is found, remove it from git history and tell the owner which keys to rotate.
3. **Never invent metrics or results.** Report only what was actually run and measured. Do not fabricate latency, cost, quality scores, or eval numbers. The request log field `cost_usd` is only for a measured value. Azure list-price estimates in this repository are quoted in pounds sterling (£) with the USD list price and a list-price caveat where a conversion is shown.
4. **Never use client code or data.** Do not copy, ingest, or train on client material, and do not name client systems or projects in this repository.
5. **Tests are the spec.** Write tests first or alongside the code. Do not delete, skip, or weaken tests or eval baselines solely to make CI pass.
6. **Fail closed.** Security gates default to denied when configuration is missing. The process refuses to start if `APP_ENV` is unset. Retrieval, delete, and tenant filters refuse to run when `tenant_id` is missing, empty, or malformed. Endpoint validators refuse non-HTTPS remote URLs. Semantic ranker is refused on the Free F0 SKU.
7. **Miles merges.** Agents do not merge pull requests, create releases, or dispatch privileged workflows without his go-ahead.

---

## Repository layout

| Path | Role |
|---|---|
| `src/azure_ai_search_rag_adapter/` | Typed retrieval protocol, Azure AI Search adapter, Qdrant parity adapter, factory, CLI |
| `tests/` | Unit and contract tests (`pytest`) |
| `evals/` | Deterministic offline retrieval benchmark, golden queries, and committed baseline |
| `infra/terraform/modules/ai_search/` | Opt-in Azure AI Search module (UK South, Free F0 default) |
| `infra/terraform/examples/free_f0/` | Root example that can provision Free F0 when explicitly enabled |
| `docs/decisions/` | Architecture decision records (ADRs) |
| `docs/threat-model.md` | Threat model for tenant isolation, injection, secrets, and cost |
| `.cursor/rules/` | Cursor rules that summarise this file for scoped globs |
| `.github/workflows/` | lint-and-test, eval-gate, CodeQL, pip-audit, Terraform, and release |

Stack: **Python 3.12+** and optional **Terraform** for Azure AI Search.

---

## How to run and test

```bash
python -m venv .venv
source .venv/bin/activate
cp .env.example .env   # then set APP_ENV=local; never commit .env
make install

make lint
make typecheck
make security
make test
make eval
make terraform-check
python -m azure_ai_search_rag_adapter --help
```

`make docker-build` builds the multi-stage image when Docker is available. Terraform checks run `terraform fmt -check -recursive` and `terraform validate` offline (`init -backend=false`) and do not need Azure credentials.

Switch backends with `RAG_VECTOR_BACKEND=qdrant` or `RAG_VECTOR_BACKEND=azure_ai_search`. Offline tests and the eval gate use in-memory transport fakes and make no network calls.

---

## Engineering standards

- Typed code. Type hints on public functions and methods. mypy strict.
- Small, focused PRs. One concern per PR; clear title and description; state assumptions and out-of-scope items.
- Pin versions for production-bound work. Do not silently bump critical dependencies in a feature PR.
- Do not log secret values, raw API keys, or document PII. Audit events record a tamper-evident query hash, latency, hit counts, and backend name.
- Docs track behaviour. Update the README, ADRs, CHANGELOG, and this file when behaviour, contracts, or run instructions change.
- When a Cursor rule and this file conflict, **this file wins**.
- Keep ERP or ledger references vendor-neutral. Describe audit hashing as **tamper-evident**.

### Definition of done

- [ ] Principles above respected (PR flow, no secrets, honest metrics, no client material, fail closed)
- [ ] Tests added or updated; existing tests and eval baselines not weakened
- [ ] `make lint`, `make typecheck`, `make security`, `make test`, `make eval`, and Terraform fmt/validate pass
- [ ] Docs and CHANGELOG updated if behaviour or workflow changed

---

## Workflow for agents

1. **Read before writing.** Inspect the real layout, ADRs, neighbouring tests, and this file. Match existing patterns.
2. **Plan large changes.** For multi-file or cross-cutting work, outline the approach, files touched, and risks before coding. Keep scope to the assigned task.
3. **Do not weaken tests or eval baselines** solely to make CI pass.
4. **State assumptions in the PR.** Call out environment expectations, concurrent work, and follow-ups.
5. **Do not merge or tag a release** without Miles's go-ahead.
6. **Cursor rules.** Follow `.cursor/rules/*.mdc`. When in conflict, this file wins.

---

## Related docs

- [CONTRIBUTING.md](CONTRIBUTING.md) — branch naming, PR flow, and local checks
- [README.md](README.md) — architecture, quickstart, security model, and cost table
- [CHANGELOG.md](CHANGELOG.md) — notable changes
- [docs/decisions/](docs/decisions/) — architecture decision records
- [docs/threat-model.md](docs/threat-model.md) — threat model
- [SECURITY.md](SECURITY.md) — how to report vulnerabilities
