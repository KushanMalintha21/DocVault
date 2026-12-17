# Architecture Decision Records

> **Status:** Active | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [../OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md), [../ARCHITECTURE.md](../ARCHITECTURE.md)

An ADR captures one significant decision, its context and its consequences. ADRs are short and never silently rewritten.

## Rules

1. File name: `NNNN-short-title.md`, numbered sequentially, never reused.
2. Statuses: **Proposed** (awaiting confirmation), **Accepted**, **Superseded** (replaced by a later ADR, which it links to).
3. An Accepted ADR's decision is not edited. To change a decision, write a new ADR and mark the old one Superseded.
4. Register every ADR in `docs/README.md` and in the table below.
5. Resolved open questions link to their ADR from [../OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md).

## Index

| ADR | Title | Status |
| --- | --- | --- |
| [0001](0001-technology-stack.md) | Technology stack | Accepted |
| [0002](0002-ecs-fargate-s3-cloudfront.md) | Run on ECS Fargate; host frontend on S3 + CloudFront | Accepted |
| [0003](0003-cognito-authentication.md) | Use Amazon Cognito for authentication | Accepted |
| [0004](0004-postgres-fts-and-textract.md) | PostgreSQL full-text search with Textract OCR | Accepted |
| [0005](0005-direct-s3-upload-and-sqs-worker.md) | Direct-to-S3 uploads, malware scan and an SQS-driven worker | Accepted |
| [0006](0006-terraform-for-iac.md) | Terraform for infrastructure as code | Accepted |
| [0007](0007-cost-constrained-deployment-profile.md) | Cost-constrained deployment profile | Proposed |
| [0008](0008-browser-and-local-development-authentication.md) | Browser and local-development authentication | Accepted |
| [0009](0009-ui-stack-tailwind-shadcn.md) | UI stack with Tailwind CSS and shadcn/ui | Accepted |
| [0010](0010-generated-typescript-api-client.md) | Generated TypeScript API client with openapi-typescript and openapi-fetch | Accepted |

## Template

Copy into a new file, fill in, and register it.

```markdown
# ADR-NNNN: Title

> **Status:** Proposed | **Owner:** name | **Last updated:** YYYY-MM-DD | **Related:** links

## Context
What problem or force makes a decision necessary?

## Decision
What we will do, in one or two sentences.

## Alternatives considered
Option, and why not.

## Consequences
Positive, negative, and follow-up work.
```
