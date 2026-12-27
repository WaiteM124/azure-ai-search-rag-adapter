# ADR-002: Platform defaults for security, observability, and delivery

**Status:** Accepted
**Date:** 2026-12-27

---

## Context

The template ships CodeQL, pip-audit, a threat model, fail-closed settings, and optional Terraform. This adapter needs those defaults plus retrieval-specific fail-closed tenant isolation.

## Decision

Keep CodeQL, pip-audit, Bandit, the threat model, least-privilege workflows, and path-aware Terraform checks. Replace the AWS skeleton with an opt-in Azure AI Search module. Audit logs record a tamper-evident query hash, latency, hit counts, and backend name, and never log secrets or document PII.

## Alternatives

- Drop template security workflows to keep CI smaller. That would weaken the baseline this repository is meant to keep.

## Consequences

- CI runs lint, typecheck, Bandit, pytest, eval-gate, and Terraform fmt/validate.
- Live Azure calls stay out of the default pull-request gate.
