# Development Guide

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [CLAUDE.md](../CLAUDE.md), [TESTING.md](TESTING.md), [ARCHITECTURE.md](ARCHITECTURE.md)

The backend and frontend skeletons, Compose stack and CI workflow exist. Sections marked *planned* describe the intended workflow; update them as things become real. The Compose stack (db, localstack, backend, worker, frontend) was verified on 2026-12-15: all services start, `/health/live` and `/health/ready` respond, and the backend tests and `alembic upgrade head` run in the container.

## 1. Prerequisites

- Docker and Docker Compose
- Python 3.12 (only for tooling outside containers)
- Node.js LTS (for frontend tooling outside containers)
- Git and a GitHub account; GitHub Actions is the CI
- AWS CLI with an SSO profile for the single AWS account (region `ap-south-1`)
- Network access to the shared **dev Cognito user pool**: local development signs in through it ([ADR-0008](adr/0008-browser-and-local-development-authentication.md)). There is no offline auth mode.

## 2. Getting started

```bash
cp .env.example .env          # local-only values; never commit .env
docker compose up --build     # db, localstack, backend, worker, frontend
docker compose run --rm backend alembic upgrade head
```

`docker compose up` first runs a one-off `db-bootstrap` service that creates the restricted application role (`docvault_app`, password `APP_DB_PASSWORD` in `.env`). The API and worker connect as that role; migrations run as the owner through `MIGRATION_DATABASE_URL`. Copy any new variables from `.env.example` into your `.env` when it changes. The frontend container keeps its own `node_modules` volume, so after pulling a change that adds an npm dependency run `docker compose up -d --build --renew-anon-volumes frontend` (otherwise Vite reports `Failed to resolve import`).

Frontend on `http://localhost:5173` (this exact origin is the allowed callback URL in the dev Cognito pool), API on `http://localhost:8000` (OpenAPI at `/docs`). Ports may change; this file and the Cognito app client must be updated if they do. `.env` must hold the dev Cognito pool ID, app client ID and Hosted UI URL (never secrets in git); create the pool and read the IDs from `terraform output` as described in [../infra/README.md](../infra/README.md), then create the first Admin with `python -m app.cli.create_admin` (same file). Locally the worker uses the fake OCR provider and fake malware scanner.

Changing an endpoint or schema also means regenerating the client: `docker compose run --rm backend python -m app.cli.export_openapi` (updates `backend/openapi.json`), then `npm --prefix frontend run api:generate` (updates `frontend/src/lib/api/schema.d.ts`). Commit both files with the change; CI fails otherwise.

## 3. Repository layout

See the layout in [../README.md](../README.md). Backend and frontend internal structure is in [ARCHITECTURE.md](ARCHITECTURE.md) sections 4 and 5.

## 4. Branching and commits

- Trunk-based: short-lived branches from `main`, merged by PR with squash. `main` is protected; CI must pass (once CI exists, see "Branch protection" below).
- **You cannot push directly to `main`.** Create a branch, push it, open a PR and squash-merge it:
  ```bash
  git switch -c docs/short-name
  git push -u origin docs/short-name   # then open a PR on GitHub and squash-merge
  ```
- Branch names: `feat/<short-name>`, `fix/<short-name>`, `docs/<short-name>`, `chore/<short-name>`.
- Commit messages follow Conventional Commits: `feat(documents): add version restore`.
- Reference requirement IDs in PR descriptions (for example `FR-DOC-005`).

### Branch protection

The repository is public. A ruleset named `protect-main` (GitHub: Settings → Rules → Rulesets) is active on the default branch with these rules: restrict deletions, block force pushes, require a pull request (0 required approvals, squash merge only) and require linear history. The bypass list is empty.

**To do after the CI workflow (`.github/workflows/ci.yml`) has run once on `main` or a PR:** edit the `protect-main` ruleset, enable **Require status checks to pass**, and pick the job names `backend`, `frontend` and `image-scan`. GitHub offers a check only after it has run at least once. Remove this to-do when done.

## 5. Code standards

| Area | Tools and rules |
| --- | --- |
| Python | `ruff` (lint and format), `mypy --strict` on `app/`, type hints required |
| TypeScript | `tsc --strict`, oxlint (Vite template default), Prettier; no `any` without a comment |
| UI | Tailwind CSS and shadcn/ui components ([ADR-0009](adr/0009-ui-stack-tailwind-shadcn.md)); English only |
| SQL | Only through SQLAlchemy; migrations reviewed like code |
| Naming | Python `snake_case`; React components `PascalCase`; files `kebab-case` in frontend features |
| Errors | Raise domain exceptions in services; map to problem+json in one place |
| Logging | Structured; never log tokens, secrets or document content |

## 6. Database migrations

1. Change the SQLAlchemy model.
2. `alembic revision --autogenerate -m "short description"` and review the result by hand.
3. Migrations must be backward compatible with the previous release (expand, then contract).
4. Update [DATA_MODEL.md](DATA_MODEL.md) in the same PR.

## 7. Configuration

All configuration is environment variables validated at startup. Document each variable in `.env.example` (once it exists) with a comment. Secrets are never defaulted in code.

## 8. Pull request checklist

- [ ] Tests added or updated, including permission tests for new endpoints
- [ ] Lint, type check and tests pass locally
- [ ] Docs updated where behavior, API, data model or infrastructure changed
- [ ] Any new or moved Markdown file is registered in `docs/README.md` (checked by hand)
- [ ] New decisions captured as an ADR; open questions updated
- [ ] `CHANGELOG.md` entry for user-visible or scope changes
- [ ] Audit event written for every state-changing action

## 9. Working with Claude Code

- `CLAUDE.md` is loaded automatically; keep it accurate and short.
- Start a session by naming the requirement IDs or phase you are working on.
- Ask Claude to read the relevant docs first; do not paste large context that already lives in `docs/`.
- If a task hits an open question, Claude should stop and ask, then record the answer in `docs/OPEN_QUESTIONS.md`.
- At the end of each session Claude reports which docs it changed. Review those diffs like code.
- Prefer small, reviewable tasks (one slice from the roadmap) over large rewrites.

## 10. Definition of done

A change is done when it is merged to `main` with passing CI, has tests, has its documentation updated (including the Markdown registry), and is deployable to staging.
