# Backend

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md), [../docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md)

FastAPI API and SQS worker (same codebase, two entrypoints). Layering is router, service, model; see [ARCHITECTURE.md](../docs/ARCHITECTURE.md) section 4.

## Current state

- App factory, settings, async DB session, Alembic with migrations `0001` (`users`) and `0002` (`audit_events`), and a placeholder worker that idles.
- Health: `GET /health/live` and `GET /health/ready` (unversioned, no auth).
- Authentication: Cognito access tokens are validated on every request (`app/core/security.py`): signature via JWKS, issuer, expiry, `token_use=access` and `client_id`. `sub` maps to an active row in `users`; unknown and inactive users get 401 (FR-AUTH-004, FR-AUTH-005).
- `GET /api/v1/me` returns the signed-in user.
- `services/access.py: authorize()` is the single authorization entry point. For now it covers the inactive-user and Admin rules and denies everything else; folder and document ACL rules arrive with the folders slice.
- Errors are RFC 9457 `application/problem+json` with a `request_id`; `X-Request-ID` is accepted and echoed.

- Audit: `services/audit.record()` adds an event (actor, action, target, outcome, IP, user agent, request ID, details) to the caller's session, so it commits or rolls back with the change it describes. Services call it for every state-changing action, including denied attempts; routers do not. `details` must never hold secrets (rejected if it does). `audit_events` is append-only: the restricted role `docvault_app` has INSERT and SELECT only, and a trigger blocks changes for every role (FR-AUD-001 to 003).
- Database roles: migrations run as the owner (`MIGRATION_DATABASE_URL`), the API and worker as `docvault_app` (`DATABASE_URL`). Create the role with `python -m app.db.bootstrap` (idempotent; Compose runs it automatically).
- User provisioning (FR-AUTH-002, FR-AUTH-005): `POST`, `GET` and `PATCH /api/v1/admin/users` (Admin only; contract in [API_DESIGN.md](../docs/API_DESIGN.md)). `app/identity/` is the only code that talks to Cognito's admin API; the API task role needs the actions listed in [SECURITY.md](../docs/SECURITY.md) section 2. Without `COGNITO_USER_POOL_ID` these endpoints return `503`.
- First Admin: `python -m app.cli.create_admin you@example.com --name "Your Name"` creates the Cognito account (or links one that already exists) and the Admin row, and writes a system audit event. It needs `DATABASE_URL`, `COGNITO_USER_POOL_ID` and AWS credentials that may call Cognito.

Not built yet: groups, and audit calls on the document and folder actions.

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
| Export the OpenAPI schema | `python -m app.cli.export_openapi` (rewrites `openapi.json`; a test fails if it is stale) |
| Run worker | `python -m app.worker` |

Required environment: `DATABASE_URL` (SQLAlchemy async URL). Authentication also needs `COGNITO_USER_POOL_ID` and `COGNITO_APP_CLIENT_ID`; while they are unset every authenticated request is rejected. Inviting and disabling users additionally needs AWS credentials: on AWS the task role is used; locally the Compose containers carry LocalStack's fake keys, so put real temporary credentials in `.env` as `COGNITO_AWS_ACCESS_KEY_ID`, `COGNITO_AWS_SECRET_ACCESS_KEY` and `COGNITO_AWS_SESSION_TOKEN` (for example from `aws configure export-credentials --profile <profile> --format env-no-export`, renaming the variables). The Cognito client always uses the real AWS endpoint, never `AWS_ENDPOINT_URL`. See `app/core/config.py` for the rest.

## Tests

Tests need PostgreSQL. They use their own database (`TEST_DATABASE_URL`, default `docvault_test` on localhost; Compose points it at the `db` service), which is created and rebuilt with the real migrations at the start of each run, so development data is never touched. Cognito is replaced by tokens signed with a test key, so tests never use the network.

## Known gaps

- The audited IP is the peer address. Behind the ALB that is the load balancer, so reading the real client from `X-Forwarded-For` (trusting only the ALB hop) must be added with the deployment work.
- Production role bootstrap (running `app.db.bootstrap` against RDS) is part of the Terraform and deploy work.
The Docker image installs dev dependencies (so tests can run in Compose). A slimmer production image is created with the deployment pipeline.
