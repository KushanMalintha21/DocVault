# ADR-0001: Technology stack

> **Status:** Accepted | **Owner:** Project lead | **Last updated:** 2026-12-10 | **Related:** [../ARCHITECTURE.md](../ARCHITECTURE.md)

## Context

The project owner specified React, FastAPI and PostgreSQL, deployed with Docker on AWS, and wants to continue development with Claude Code.

## Decision

- Frontend: React with TypeScript and Vite.
- Backend: FastAPI on Python 3.12 with SQLAlchemy 2.0 (async) and Alembic.
- Database: PostgreSQL 16.
- Packaging: Docker for all services; AWS for hosting.

## Alternatives considered

- Django: richer built-in admin and ORM, but the stack was specified as FastAPI and an OpenAPI-first design suits a generated typed frontend client.
- Next.js: unnecessary for an internal authenticated app with no SEO needs.

## Consequences

- OpenAPI from FastAPI drives a generated TypeScript client, reducing drift.
- Python gives good libraries for text extraction and Textract (boto3).
- Strict typing (mypy, `tsc --strict`) is required to keep Claude Code changes safe and reviewable.
