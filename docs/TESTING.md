# Testing Strategy

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [DEVELOPMENT.md](DEVELOPMENT.md), [SECURITY.md](SECURITY.md), [REQUIREMENTS.md](REQUIREMENTS.md)

## 1. Principles

- Tests trace to requirements: name or tag tests with the requirement ID (for example `FR-ACL-003`).
- Access control is the highest-risk area and gets the most rigorous testing.
- Tests run locally with Docker Compose and in CI without any AWS account (NFR-PORT-001).

## 2. Test layers

| Layer | Scope | Tools |
| --- | --- | --- |
| Unit (backend) | Services, permission logic, validators, extraction helpers | `pytest` |
| Integration (backend) | API with a real PostgreSQL and emulated S3/SQS | `pytest`, `httpx`, Testcontainers or Compose Postgres, LocalStack or `moto` |
| Contract | The committed `backend/openapi.json` equals what the app generates (pytest), and the frontend's generated types equal what that file produces (CI regenerates and diffs); optionally Schemathesis later | pytest, `npm run api:generate` |
| Unit (frontend) | Components, hooks, auth module (PKCE, state check, single use of the code, refresh, sign-out, no token in storage); the Hosted UI is replaced by an injected fake `fetch` | Vitest, Testing Library |
| End to end | Critical user journeys against the full Compose stack | Playwright |
| Security | Permission matrix, upload validation, dependency and image scans | `pytest`, `pip-audit`, `npm audit`, Trivy |
| Performance | Search and folder listing at target scale | k6 or Locust, run before release |

## 3. Permission test matrix (mandatory)

For each endpoint, tests cover this grid of actors against a resource:

| Actor | Expected |
| --- | --- |
| Unauthenticated | 401 |
| Inactive user | 401 or 403 |
| Global Viewer with Editor grant | Read allowed, write denied (cap rule) |
| Member with no grant | Denied (404 or 403 per API rules) |
| Member with Viewer / Editor / Owner grant | Allowed only for actions at or below the grant |
| Group-granted member | Same as direct grant |
| Inherited vs broken inheritance | Parent grant applies only when inheritance is on |
| Admin | Allowed |

Search tests additionally verify that unauthorized documents, counts and snippets never appear.

Backend integration tests run against a real PostgreSQL 16 (a Compose service locally, a service container in CI) in a dedicated test database that is rebuilt from the Alembic migrations on every run; each test is rolled back afterwards. The suite also connects as the restricted application role to prove it cannot update, delete or truncate audit events (FR-AUD-003).

## 4. What is mocked

| Dependency | Unit and integration | Staging |
| --- | --- | --- |
| S3, SQS | LocalStack or `moto` | Real |
| Textract | Fake `OcrProvider` returning fixed text | Real, small smoke test |
| Cognito | Test JWTs signed with a test key and a stubbed JWKS; the admin API (invite, disable) is a fake `IdentityProvider` in `tests/fakes.py`, and the real adapter is tested with botocore's stubber (tests never need the network) | Real (production-like pool) |
| Malware scanner | Fake scanner reporting clean, infected, unsupported or failed on demand; tests cover quarantine and rejection paths (FR-DOC-010) | Real GuardDuty Malware Protection, with the EICAR test file |
| Clock and IDs | Injectable | n/a |

## 5. Test data

- Small fixture set in `backend/tests/fixtures/`: text PDF, scanned PDF, docx, xlsx, png, an oversized file, a mislabeled file (wrong extension), an empty file.
- Factories for users, folders, documents and ACL entries; no shared mutable fixtures between tests.

## 6. CI gates

A pull request cannot merge unless: lint and type checks pass, all unit and integration tests pass, backend business-logic coverage is at least 80% (NFR-MNT-001), frontend tests pass, and the dependency and image scans report no high or critical findings without a recorded exception. In CI this is `pytest --cov` (fails under 80%, configured in `backend/pyproject.toml`), `pip-audit`, `npm audit --audit-level=high` and a Trivy scan of the backend image (high and critical, unfixed ignored). The frontend image is a local dev server and is not scanned. Exceptions go in `.trivyignore` with a reason.

## 7. Release checks

Before each production release: e2e suite green on staging, migration applied on a copy of production data shape, search performance within NFR-PERF-001, and (for Phase 1) a backup restore rehearsal.
