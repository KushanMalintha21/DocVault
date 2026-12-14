# DocVault

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-14 | **Related:** [docs/README.md](docs/README.md), [CLAUDE.md](CLAUDE.md)

DocVault is an internal document management system for a single organization: upload, version, organize, secure and search documents, with approval workflows, audit trail and retention rules arriving in later phases.

## Status

Phase 0 in progress: requirements and decisions are settled (see [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md)); backend and frontend skeletons, the local Docker Compose stack and CI exist, with no features yet. Next is the rest of Phase 0 in [docs/ROADMAP.md](docs/ROADMAP.md). Built by one developer with Claude Code, on AWS region `ap-south-1`, with a budget of about $100 per month.

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite; hosted on S3 + CloudFront |
| Backend | FastAPI (Python 3.12), SQLAlchemy 2.0, Alembic |
| Worker | Same codebase as backend, consumes SQS queues |
| Database | PostgreSQL 16 on Amazon RDS (full-text search built in) |
| File storage | Amazon S3 (direct upload and download via presigned URLs), scanned by GuardDuty Malware Protection |
| OCR | AWS Textract (plus native text extraction where possible) |
| Auth | Amazon Cognito |
| UI | Tailwind CSS, shadcn/ui |
| Runtime | Docker; AWS ECS Fargate |
| Infrastructure and CI | Terraform; GitHub Actions |

## Where to start

| If you want to... | Read |
| --- | --- |
| Understand what is being built | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| Understand how it is built | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| See why a choice was made | [docs/adr/README.md](docs/adr/README.md) |
| Set up and contribute | [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) |
| Find any Markdown file | [docs/README.md](docs/README.md) |
| Work with Claude Code | [CLAUDE.md](CLAUDE.md) |

## Repository layout

```text
.
├── CLAUDE.md                 # Instructions for Claude Code
├── README.md                 # This file
├── CHANGELOG.md
├── docs/                     # All project documentation (see docs/README.md)
├── backend/                  # FastAPI app, worker, Alembic migrations, tests
├── frontend/                 # React app
├── infra/                    # Infrastructure as code
├── scripts/                  # Repo tooling (Markdown registry check, etc.)
├── docker-compose.yml        # Local development stack
├── .env.example              # Template for local .env (never commit .env)
└── .github/workflows/        # CI/CD
```

`infra/` currently holds only a README; the Terraform code comes after the verification spike.
