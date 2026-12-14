# ADR-0006: Terraform for infrastructure as code

> **Status:** Accepted | **Owner:** Project lead | **Last updated:** 2026-12-10 | **Related:** [../INFRASTRUCTURE.md](../INFRASTRUCTURE.md), [../OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md)

## Context

All AWS resources must be reproducible and reviewable. Confirmed by the project owner on 2026-12-10 (R-012). Reproducibility also supports the cost profile in ADR-0007, where staging is created and destroyed on demand.

## Decision

Use Terraform, organized as modules (network, database, storage, identity, compute, observability) with one root per environment and remote state in S3 with locking.

## Alternatives considered

- AWS CDK (Python or TypeScript): programmatic and AWS-native, but adds a synthesis layer and a language choice to the stack.
- CloudFormation directly: verbose; weaker module reuse.

## Consequences

- Declarative, widely understood, and easy for Claude Code to read and review in diffs.
- Requires state management discipline (remote state, locking, no manual changes).
- To change the tool later, supersede this ADR.
