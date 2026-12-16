# Backend

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-16 | **Related:** [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md), [../docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md)

FastAPI API and SQS worker (same codebase, two entrypoints). Layering is router, service, model; see [ARCHITECTURE.md](../docs/ARCHITECTURE.md) section 4.

## Current state

- App factory, settings, async DB session, Alembic with migration `0001` (the `users` table), and a placeholder worker that idles.
- Health: `GET /health/live` and `GET /health/ready` (unversioned, no auth).
- Authentication: Cognito access tokens are validated on every request (`app/core/security.py`): signature via JWKS, issuer, expiry, `token_use=access` and `client_id`. `sub` maps to an active row in `users`; unknown and inactive users get 401 (FR-AUTH-004, FR-AUTH-005).
- `GET /api/v1/me` returns the signed-in user.
- `services/access.py: authorize()` is the single authorization entry point. For now it covers the inactive-user and Admin rules and denies everything else; folder and document ACL rules arrive with the folders slice.
- Errors are RFC 9457 `application/problem+json` with a `request_id`; `X-Request-ID` is accepted and echoed.

Not built yet: invited-user provisioning, groups, the audit event writer and the database role restrictions.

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

Required environment: `DATABASE_URL` (SQLAlchemy async URL). Authentication also needs `COGNITO_USER_POOL_ID` and `COGNITO_APP_CLIENT_ID`; while they are unset every authenticated request is rejected. See `app/core/config.py` for the rest.

## Tests

Tests need PostgreSQL. They use their own database (`TEST_DATABASE_URL`, default `docvault_test` on localhost; Compose points it at the `db` service), which is created and rebuilt with the real migrations at the start of each run, so development data is never touched. Cognito is replaced by tokens signed with a test key, so tests never use the network.

## Known gaps

The Docker image installs dev dependencies (so tests can run in Compose). A slimmer production image is created with the deployment pipeline.
