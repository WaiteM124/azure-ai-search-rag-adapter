# Eval datasets

Offline retrieval cases live here. The eval gate (`evals/run_offline.py`) loads `corpus.json` and `golden_queries.jsonl`, scores BM25, vector, and hybrid RRF retrieval on in-memory Azure AI Search and Qdrant fakes, and compares Recall@5 and MRR@10 with `evals/baseline.json`.

The suite is deterministic and makes no network calls. The corpus and queries are synthetic (CC0-1.0). There is no hidden holdout: every scored query is committed so the gate stays reproducible. Do not add secrets, client data, or copyrighted full text.

## `corpus.json`

A JSON array of chunks with `id`, `tenant_id`, `collection`, `source_id`, and `content`. Embeddings are derived at eval time with the deterministic hasher in `azure_ai_search_rag_adapter.scoring.embed_text`.

## `golden_queries.jsonl`

Each line is one JSON object:

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Stable unique id |
| `tenant_id` | string | Tenant scope for the query |
| `text` | string | Lexical query |
| `relevant_ids` | string array | Chunk ids that count as relevant |
| `tags` | string array | Labels such as `hybrid` or `bm25` |
| `source` | string | Provenance, for example `synthetic` |
| `licence` | string | Licence of the case text |

## Adding cases

1. Append chunks or queries.
2. Run `make eval`.
3. If the new cases should raise the bar, update `evals/baseline.json` in the same pull request and explain why. Do not lower the baseline just to make CI pass.
