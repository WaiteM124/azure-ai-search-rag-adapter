# ADR-001: Use the ai-project-template engineering standards

**Status:** Accepted
**Date:** 2026-12-27

---

## Context

This repository started from `WaiteM124/ai-project-template` so agent and human contributors share a PR flow, secret hygiene, Cursor rules, and CI gates.

## Decision

Keep the template standards: `AGENTS.md`, Cursor rules, pull request template, `CONTRIBUTING.md`, Dependabot, ADRs, pre-commit, lint/test CI, and an offline eval gate. Fill in project-specific placeholders rather than dropping the standards files.

## Alternatives

- Start from an empty repository and copy files later. That is easy to skip and drifts from the current template.

## Consequences

- Contributors still apply repository settings (branch ruleset, secret scanning, push protection) by hand.
- Project docs replace the template skeleton (`src/app/`) with `src/azure_ai_search_rag_adapter/`.
