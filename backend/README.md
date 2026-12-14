# Backend

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-14 | **Related:** [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md), [../docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md)

FastAPI API and SQS worker (same codebase, two entrypoints). Layering is router, service, model; see [ARCHITECTURE.md](../docs/ARCHITECTURE.md) section 4.

## Current state

Skeleton only: app factory, settings, async DB session, Alembic environment (no migrations yet), `GET /healthz` and `GET /readyz`, and a placeholder worker that idles. No authentication, models or business logic yet.

## Commands

Run from the repository root with the Compose stack (`docker compose up`), or locally from `backend/` after `pip install -e ".[dev]"`:

| Purpose | Command |
| --- | --- |
| Tests | `pytest` |
| Lint and format check | `ruff check . && ruff format --check .` |
| Type check | `mypy` |
| Apply migrations | `alembic upgrade head` |
| New migration | `alembic revision --autogenerate -m "short description"` |
| Run API | `uvicorn app.main:app --reload` |
| Run worker | `python -m app.worker` |

Required environment: `DATABASE_URL` (SQLAlchemy async URL). See `app/core/config.py` for the rest.

## Known gaps

The Docker image installs dev dependencies (so tests can run in Compose). A slimmer production image is created with the deployment pipeline.
