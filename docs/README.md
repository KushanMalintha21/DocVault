# Documentation Index and Markdown Registry

> **Status:** Active | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [../CLAUDE.md](../CLAUDE.md), [../README.md](../README.md)

This is the single source of truth for which Markdown files exist in the repository, what each is for, and who it is for. Every `.md` file must appear in the registry table below. There is no automated check, so keep it accurate by hand.

## How to maintain this registry

1. Add, rename or remove a Markdown file: update the registry table in the same change.
2. Paths are relative to the repository root, in backticks, in the first column.
3. The Status column must equal the `Status` in the file's own header line.
4. Allowed statuses: Draft, Active, Deprecated (general docs); Proposed, Accepted, Superseded (ADRs).
5. Planned files go in the Planned table, not the registry. Move the row when the file is created.
6. Re-read the table against the files before finishing the change.

## Registry

<!-- registry:start -->
| Path | Purpose | Audience | Status |
| --- | --- | --- | --- |
| `README.md` | Project overview, stack, where to start | Everyone | Draft |
| `CLAUDE.md` | Instructions for Claude Code, including mandatory Markdown rules | Claude Code, developers | Active |
| `CHANGELOG.md` | Record of notable changes and scope changes | Everyone | Active |
| `DocVault-Playbook.md` | Project lead's operating guide: what to ask Claude Code and what only the lead can do | Project lead | Draft |
| `backend/README.md` | Backend setup, structure, commands | Developers | Draft |
| `frontend/README.md` | Frontend setup, structure, commands | Developers | Draft |
| `infra/README.md` | Infrastructure code layout and apply procedure | Developers | Draft |
| `docs/README.md` | This index and Markdown registry | Everyone | Active |
| `docs/REQUIREMENTS.md` | Functional and non-functional requirements with stable IDs | Everyone | Draft |
| `docs/ROADMAP.md` | Phases, scope per phase, exit criteria | Project lead, developers | Draft |
| `docs/PHASE0_SPIKE.md` | Step-by-step checklist for the Phase 0 verification tasks V-001 to V-005 and where to record results | Project lead | Draft |
| `docs/GLOSSARY.md` | Shared vocabulary | Everyone | Draft |
| `docs/OPEN_QUESTIONS.md` | Unresolved questions and the resolved-decisions log | Project lead, developers | Active |
| `docs/ARCHITECTURE.md` | System design, components, key flows | Developers | Draft |
| `docs/DATA_MODEL.md` | Database design, permission evaluation rules | Developers | Draft |
| `docs/API_DESIGN.md` | API conventions and endpoint surface | Developers | Draft |
| `docs/SECURITY.md` | Threats, controls, secrets, upload safety | Developers, reviewers | Draft |
| `docs/INFRASTRUCTURE.md` | AWS services, network, Docker, CI/CD, DR | Developers, operations | Draft |
| `docs/DEVELOPMENT.md` | Setup, standards, workflow, PR checklist, Claude Code usage | Developers | Draft |
| `docs/TESTING.md` | Test layers, permission matrix, CI gates | Developers | Draft |
| `docs/adr/README.md` | ADR rules, index and template | Developers | Active |
| `docs/adr/0001-technology-stack.md` | Decision: React, FastAPI, PostgreSQL, Docker, AWS | Developers | Accepted |
| `docs/adr/0002-ecs-fargate-s3-cloudfront.md` | Decision: ECS Fargate compute, S3 + CloudFront frontend | Developers | Accepted |
| `docs/adr/0003-cognito-authentication.md` | Decision: Cognito for authentication | Developers | Accepted |
| `docs/adr/0004-postgres-fts-and-textract.md` | Decision: PostgreSQL full-text search with Textract OCR | Developers | Accepted |
| `docs/adr/0005-direct-s3-upload-and-sqs-worker.md` | Decision: presigned uploads, GuardDuty malware scan, SQS worker | Developers | Accepted |
| `docs/adr/0006-terraform-for-iac.md` | Decision: Terraform for infrastructure as code | Developers | Accepted |
| `docs/adr/0007-cost-constrained-deployment-profile.md` | Decision: minimal footprint to fit the $100/month budget | Developers, project lead | Proposed |
| `docs/adr/0008-browser-and-local-development-authentication.md` | Decision: SPA PKCE with in-memory tokens; shared dev Cognito pool | Developers | Accepted |
| `docs/adr/0009-ui-stack-tailwind-shadcn.md` | Decision: Tailwind CSS and shadcn/ui | Developers | Accepted |
| `docs/adr/0010-generated-typescript-api-client.md` | Decision: generated TypeScript API client (openapi-typescript, openapi-fetch) | Developers | Accepted |
<!-- registry:end -->

## Planned Markdown files (not created yet)

| Path | Purpose | Create when |
| --- | --- | --- |
| `docs/RUNBOOK.md` | Operations: incidents, restore, rotate secrets, disable a user | Before first production deploy (Phase 1) |
| `docs/WORKFLOWS.md` | Approval workflow design | Before Phase 2 workflow work |
| `docs/RETENTION.md` | Retention and legal-hold design | Before Phase 3 |
| `docs/USER_GUIDE.md` | End-user guide | Before Phase 3 release |

## Reading order for a new contributor

1. [../README.md](../README.md) then [../CLAUDE.md](../CLAUDE.md)
2. [REQUIREMENTS.md](REQUIREMENTS.md) and [GLOSSARY.md](GLOSSARY.md)
3. [ARCHITECTURE.md](ARCHITECTURE.md), then [DATA_MODEL.md](DATA_MODEL.md) and [API_DESIGN.md](API_DESIGN.md)
4. [adr/README.md](adr/README.md) and [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)
5. [SECURITY.md](SECURITY.md), [INFRASTRUCTURE.md](INFRASTRUCTURE.md), [DEVELOPMENT.md](DEVELOPMENT.md), [TESTING.md](TESTING.md)
