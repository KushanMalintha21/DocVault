# Changelog

All notable changes to this project are recorded here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Requirement or scope changes must be recorded here (see rule 9 in [CLAUDE.md](CLAUDE.md)).

## [Unreleased]

### Changed

- 2026-12-18: The project is stopped. The dev Cognito pool, the Terraform state bucket and the `docvault-monthly` budget were deleted, and the local Docker project was removed; the code and documents are kept. `README.md`, `CLAUDE.md`, `docs/ROADMAP.md` and `infra/README.md` say so. Earlier entries below that mention the pool being applied describe the state at the time.

### Added

- 2026-12-18: The dev Cognito pool and the Terraform state bucket (`docvault-tfstate-<account-id>`) are applied in the project's AWS account (`ap-south-1`), and the first Admin was created with `python -m app.cli.create_admin`. Sign-in through the Hosted UI and `GET /me` were checked end to end in the browser, which was the first run of the provisioning and frontend sign-in code against real Cognito. The invitation email no longer tells people to sign in with `{username}`, because for this pool that placeholder is an internal ID rather than the email address (the emailed-password flow was re-run with a second invited user after the change and signed in correctly). `infra/README.md` documents passing SSO credentials to `create_admin` and a fallback for a rejected temporary password; `docs/DEVELOPMENT.md` notes that a new npm dependency needs the frontend `node_modules` volume renewed.

- 2026-12-18: Generated TypeScript API client ([ADR-0010](docs/adr/0010-generated-typescript-api-client.md)). The backend exports its OpenAPI schema to `backend/openapi.json` (`python -m app.cli.export_openapi`, with errors declared as `application/problem+json`); `npm run api:generate` turns it into `frontend/src/lib/api/schema.d.ts`; the app calls the API through `openapi-fetch`, replacing the hand-written wrapper. A backend test and a CI step fail when either file is stale. The generator lives in `frontend/codegen/` on TypeScript 5 because it does not run on TypeScript 7.

- 2026-12-18: Frontend sign-in (`frontend/src/lib/auth`): Authorization Code with PKCE through the Cognito Hosted UI, tokens in memory only, refresh before expiry, sign-out with refresh-token revocation, and a shell that calls `GET /me` and shows the user's name and role (or tells a Cognito user with no DocVault account to ask an administrator). New settings `COGNITO_HOSTED_UI_URL` (Compose) and `VITE_*` variables for the frontend. 20 frontend tests. Not yet exercised against a real Hosted UI (no pool exists yet).

- 2026-12-18: Invited-user provisioning (FR-AUTH-002, FR-AUTH-005): `POST`, `GET` and `PATCH /api/v1/admin/users` (Admin only) and the `python -m app.cli.create_admin` command for the first Admin. Cognito creates the account and emails the invitation; the API links it to a `users` row, audits every change (including denied attempts) and refuses to let an Admin deactivate or demote themselves. Deactivation blocks the next API call and also disables the Cognito account. New `app/identity/` package is the only code that calls Cognito's admin API. 128 backend tests pass at 95% coverage. Not yet exercised against a real Cognito pool (none exists until the dev pool is applied). New optional settings `COGNITO_AWS_*` for local credentials.

### Added (infrastructure)

- 2026-12-18: Terraform for the dev Cognito user pool (`infra/`): a reusable `identity` module (user pool with Admin-only invitations, a public PKCE app client for the SPA, Hosted UI domain, TOTP-only MFA, no SMS and no advanced security so it stays free at this scale), the `environments/dev` root, and a one-time `bootstrap` root for the S3 state bucket (S3-native locking, no DynamoDB). CI gains a `terraform` job (`fmt -check` and `validate`, no AWS credentials). Validated and planned (4 resources) but **not applied**; applying needs the AWS account decision. SECURITY now states that MFA is TOTP only. `infra/README.md` documents setup and the current gap: the API returns 401 for a Cognito user without a `users` row until invited-user provisioning is built.

### Changed

- 2026-12-17: V-003 checked and blocked: the AWS account is in the SES sandbox (200 emails per 24 hours) with no identities, and there is no domain anywhere in the account, so nothing was created or submitted. New open question OQ-022 (which domain, and who controls its DNS), which also blocks production HTTPS and Phase 2 email. V-003 stays in the verification list.
- 2026-12-17: V-002b done (R-032): GuardDuty Malware Protection for S3 limits read from the AWS documentation (100 GB object size, 100,000 extracted files, 100 nesting levels; not tested with real objects). They do not constrain the design or the 100 MB cap. ARCHITECTURE 3.1 now lists the non-clean scan results and their reasons; the ADR-0005 note on V-002b is updated. New open question OQ-021: what to do with password-protected uploads, which GuardDuty cannot scan. Remaining Phase 0 item: V-003.
- 2026-12-17: V-005 done (R-031): monthly cost estimate for the minimal production footprint from the AWS price lists for `ap-south-1`: $91.70 before headroom, $101 to $105 with 10 to 15 percent, excluding tax. That is at the $100 budget, so new open question OQ-020 (adopt the cost levers or raise the budget; does the $100 include tax) and ADR-0007 stays Proposed. INFRASTRUCTURE section 9 now states the estimate; the Mumbai prices missing from the V-001 and V-002 results are filled in. Remaining Phase 0 items: V-003, V-002b.
- 2026-12-16: V-004 verified (R-030): uploads use a presigned PUT that signs `Content-Length`, `Content-Type` and `If-None-Match: *`; presigned POST also works but was not chosen. Test results, browser CORS findings and the decision are in PHASE0_SPIKE. API_DESIGN section 3 now states the PUT contract (the example response gains an `If-None-Match` header; the API validates size and type before signing), SECURITY, ARCHITECTURE and INFRASTRUCTURE note the consequences (documents bucket CORS rule). ADR-0005 promoted to Accepted (V-002 and V-004 passed; V-002b still open). V-003 and V-005 still open.
- 2026-12-17: V-002 verified (R-029): GuardDuty Malware Protection for S3 works in `ap-south-1`; event format, tagging behaviour and the IAM role that worked are recorded in PHASE0_SPIKE, and ARCHITECTURE 3.1 now states the real event format. New open item V-002b for the size and archive limits. ADR-0005 stays Proposed until V-004.
- 2026-12-17: Phase 0 spike progress: V-001 verified (Textract works in `ap-south-1`, async limits recorded as R-027) and OQ-019 resolved (R-028, $100 is the account total; `docvault-monthly` AWS budget created). ARCHITECTURE 3.2 now states the OCR limits. V-002 to V-005 still open.
- 2026-12-17: Added `docs/PHASE0_SPIKE.md`, the step-by-step checklist for the Phase 0 verification tasks V-001 to V-005 (and OQ-019), with a results table. No decisions changed.
- 2026-12-17: Audit event writer (FR-AUD-001 to 003 foundation): migration `0002` (`audit_events`), `services/audit.record()`, request context for IP and user agent, a restricted `docvault_app` database role that cannot update or delete audit events (created by `python -m app.db.bootstrap`, run by Compose as `db-bootstrap`) and an append-only trigger. The API and worker now connect as that role; migrations run as the owner. Existing `.env` files need `APP_DB_PASSWORD` (see `.env.example`). No endpoint writes audit events yet.
- 2026-12-16: Auth skeleton in the backend: migration `0001` (users table), Cognito access-token verification (FR-AUTH-004), `GET /api/v1/me`, inactive users rejected on every call (FR-AUTH-005), `authorize()` entry point, problem+json errors and request IDs. Health endpoints moved to `/health/live` and `/health/ready` to match API_DESIGN. Backend tests now run against PostgreSQL (Compose service locally, service container in CI). Sign-in in the frontend, invited-user provisioning, groups and the audit writer are still to do.
- 2026-12-16: CI gains a backend coverage gate (80%, NFR-MNT-001), `pip-audit`, `npm audit --audit-level=high` and a Trivy scan of the backend image (job `image-scan`). The backend Dockerfile now upgrades OS packages and pip so the scan is clean. The placeholder worker entrypoint is excluded from coverage until it has real handlers. The frontend image is not scanned (dev server only).
- 2026-12-15: shadcn/ui initialised in `frontend/` (style `radix-nova`, Radix primitives as ADR-0009 states; first component: Button). Add components with `npx shadcn@latest add <name>`. The generator's default style uses Base UI instead of Radix, so always pass `--base radix` if re-initialising.
- 2026-12-10: Resolved 17 of 18 open questions (R-010 to R-026): product name DocVault; region `ap-south-1`; Terraform; SPA PKCE with in-memory tokens; shared dev Cognito pool; 100 MB uploads; GuardDuty malware scanning; internal-only sharing; no locking; sequential workflows; in-app and email notifications; English only; Tailwind and shadcn/ui; GitHub Actions; no import; Cognito-only users; one developer, no deadline, $100/month budget. Only OQ-012 (retention rules) remains open, plus new OQ-019 (is the budget the total).
- 2026-12-10: Added FR-DOC-010 (malware scan), FR-WF-006 (in-app notifications), NFR-COST-001. FR-WF-005 raised to Must. NFR-AVAIL-001 relaxed to best effort (single-AZ) because of the budget.
- 2026-12-10: Added ADR-0007 (cost-constrained deployment profile, Proposed), ADR-0008 (authentication, Accepted), ADR-0009 (UI stack, Accepted). ADR-0006 promoted to Accepted. ADR-0005 updated for GuardDuty scanning.
- 2026-12-10: INFRASTRUCTURE rewritten for the budget (no NAT, no WAF, single-AZ RDS, ephemeral staging); SECURITY gained compensating controls; ARCHITECTURE upload flow now includes the malware scan; DATA_MODEL gained `quarantined` upload status.
- 2026-12-10: Added Phase 0 verification tasks V-001 to V-005 to OPEN_QUESTIONS and ROADMAP.

### Changed

- 2026-12-15: Verified the local Docker Compose stack end to end (all five services start; health endpoints, backend tests and migrations work in containers). CLAUDE.md command states updated.

### Removed

- 2026-12-15: Dropped the Markdown registry check from the GitHub Actions workflow and deleted `scripts/check_markdown_index.py` (project lead decision). The registry in `docs/README.md` remains but is no longer machine-checked; CLAUDE.md rule 6 was removed.

### Added

- 2026-12-14: Repository scaffold: `backend/` (FastAPI app factory, settings, async DB session, Alembic environment, health endpoints, placeholder worker, tests), `frontend/` (Vite, React, TypeScript, Tailwind, Vitest), `docker-compose.yml`, `.env.example`, `infra/README.md`, and a GitHub Actions CI workflow (Markdown registry, backend, frontend). Frontend lint uses oxlint (Vite template default) rather than ESLint. Image scan, coverage gate and shadcn/ui setup are still to do.
- 2026-12-10: Initial documentation set: requirements, architecture, data model, API design, security, infrastructure, development guide, testing strategy, roadmap, glossary, open questions, ADRs 0001-0006.
- 2026-12-10: `CLAUDE.md` with mandatory Markdown documentation rules.
- 2026-12-10: `docs/README.md` Markdown registry and `scripts/check_markdown_index.py` enforcement script.
