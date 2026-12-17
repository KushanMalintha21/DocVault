# Roadmap

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [REQUIREMENTS.md](REQUIREMENTS.md), [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)

There is no fixed deadline and the team is one developer working with Claude Code (R-024), so no dates are set. Phases are ordered by dependency; each has exit criteria that must be met before the next begins. Keep each task small enough to finish and document in one session.

> **The project is stopped (2026-12-18).** Nothing below is scheduled. Done in Phase 0: scaffold, Dockerfiles and local stack, CI, the verification spikes (V-001, V-002, V-002b, V-004, V-005 recorded; V-003 blocked on a domain), the dev Cognito Terraform, Cognito sign-in with `GET /me`, admin-invited provisioning, the audit writer and DB role restrictions, per-directory READMEs, and the generated API client. Not done: the production and staging Terraform and pipeline, and V-003.

## Phase 0: Foundations

**Goal:** a deployable skeleton with working auth, so every later feature lands on a real pipeline.

- Repository scaffold: `backend/`, `frontend/`, `infra/`, `docker-compose.yml`
- Dockerfiles; local stack with PostgreSQL, LocalStack (S3, SQS), backend, worker, frontend
- CI: lint, type check, tests, image scan
- **Verification spike (do first, follow [PHASE0_SPIKE.md](PHASE0_SPIKE.md), record results in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)):** V-001 Textract in `ap-south-1`, V-002 GuardDuty Malware Protection for S3 (region and scan-result event format), V-003 SES production access request (start early), V-004 presigned POST versus PUT, V-005 monthly cost estimate against the $100 budget. Confirm OQ-019. Promote ADR-0005 and ADR-0007 to Accepted or supersede them based on results.
- Infrastructure as code per [ADR-0007](adr/0007-cost-constrained-deployment-profile.md): dev Cognito pool first (for local development), then production network, RDS, S3, ECS, ALB, CloudFront and the production Cognito pool; staging is created on demand, not permanent. Budget alerts configured.
- Cognito sign-in end to end; `GET /me`; admin-invited user provisioning
- Audit event writer and DB role restrictions (FR-AUD-001 to 003 foundation)
- Per-directory README files created and registered

**Exit:** a signed-in user reaches an empty app deployed through CI to an on-demand staging environment; `docker compose up` works on a fresh clone.

## Phase 1: v1 release

**Scope:** FR-AUTH, FR-DOC, FR-ORG, FR-ACL, FR-SRCH, audit event recording.

Suggested slice order:

1. Folders and permissions engine (FR-ORG-001, FR-ACL-*), with the permission test matrix
2. Upload, download, versions, trash (FR-DOC-*), including the S3 and worker pipeline
3. Tags, metadata fields, document types (FR-ORG-003 to 005)
4. Text extraction, Textract OCR, full-text search (FR-SRCH-*)
5. Admin screens for users and groups; hardening and performance pass

**Exit:** all P1 requirements verified; permission tests pass; time-boxed soak on on-demand staging with real documents; backup restore rehearsed; production deployed.

## Phase 2: Preview, workflows, audit viewer

**Scope:** FR-PRV, FR-WF, FR-AUD-004, FR-DOC-009.

Needs a design doc `docs/WORKFLOWS.md` first (see Planned table in [README.md](README.md)). Decided: sequential steps only, notifications in-app and by email through SES (R-019, R-020). SES production access (V-003) must be granted before email notifications go live.

**Exit:** all P2 requirements verified; approved versions are provably immutable.

## Phase 3: Retention and compliance

**Scope:** FR-RET.

Needs `docs/RETENTION.md` first. OQ-012 (actual retention rules) must be resolved with the business.

**Exit:** all P3 requirements verified; legal hold blocks every deletion path including Admin permanent delete.

## Documentation deliverables per phase

| Phase | Docs to create or update |
| --- | --- |
| 0 | `backend/README.md`, `frontend/README.md`, `infra/README.md`; update DEVELOPMENT.md commands; update CLAUDE.md command table |
| 1 | `docs/RUNBOOK.md` (before first production deploy); update API_DESIGN.md, DATA_MODEL.md as built |
| 2 | `docs/WORKFLOWS.md`; update SECURITY.md for preview URLs |
| 3 | `docs/RETENTION.md`; `docs/USER_GUIDE.md` |
