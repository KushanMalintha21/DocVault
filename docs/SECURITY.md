# Security

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [ARCHITECTURE.md](ARCHITECTURE.md), [INFRASTRUCTURE.md](INFRASTRUCTURE.md), [DATA_MODEL.md](DATA_MODEL.md), [adr/0005-direct-s3-upload-and-sqs-worker.md](adr/0005-direct-s3-upload-and-sqs-worker.md), [adr/0007-cost-constrained-deployment-profile.md](adr/0007-cost-constrained-deployment-profile.md), [adr/0008-browser-and-local-development-authentication.md](adr/0008-browser-and-local-development-authentication.md)

Baseline: OWASP Top 10 and ASVS Level 2 as guidance (NFR-SEC-004), with no specific regulatory regime (R-008). If a regime is adopted later (ISO 27001, SOC 2, GDPR), add a control mapping here.

## 1. Assets and threats

| Asset | Main threats | Primary controls |
| --- | --- | --- |
| Document files | Unauthorized read, public bucket, malicious upload | Private S3, presigned URLs with short expiry, server-side authorization, upload validation |
| Metadata and ACLs | Broken access control, IDOR | Single `authorize()`, permission test matrix, 404 for unauthorized items |
| Identities | Credential theft, session hijack | Cognito, MFA, short-lived tokens, strict CORS and CSP |
| Audit trail | Tampering, deletion | Append-only DB role (INSERT and SELECT only) plus a trigger that rejects changes, written in the same transaction as the action, CloudTrail, restricted admin access |
| AWS account | Over-privileged roles, leaked keys | Least-privilege task roles, no static keys, OIDC for CI |

## 2. Authentication

- Cognito user pool, self sign-up disabled, Admin-invited users only (FR-AUTH-002).
- Authorization Code + PKCE; no implicit flow.
- Password policy and MFA configured in Cognito; MFA enforced for all users once confirmed (FR-AUTH-003). MFA uses authenticator-app (TOTP) codes only: SMS MFA is not enabled because it is billed per message. The dev pool has MFA optional; production sets it to `ON`.
- API validates signature (JWKS), `iss`, `client_id`, `exp` and `token_use=access` on every request.
- Tokens are held in memory only, never in `localStorage` or `sessionStorage`, and all token logic lives in one frontend module ([ADR-0008](adr/0008-browser-and-local-development-authentication.md)). A page reload re-authenticates through the Hosted UI. The only value kept in `sessionStorage` is the PKCE verifier and `state` between leaving for and returning from the Hosted UI; neither is a token, both are deleted on return, and a callback whose `state` does not match is rejected. The authorization code and `state` are removed from the address bar immediately. Sign-out revokes the refresh token and ends the Hosted UI session. The production CSP must allow `connect-src` to the Cognito Hosted UI domain and the API origin.
- Local development uses a separate shared dev Cognito pool. There is no auth bypass or dev-only issuer in the code.
- Users are admin-invited and Cognito-only; there is no external identity provider. An Admin invites a user through `POST /admin/users`; Cognito emails a temporary password and the user must choose a new one at first sign-in. The first Admin is created with `python -m app.cli.create_admin` by someone with database and AWS access.
- The API's task role needs only these Cognito actions on the one user pool: `AdminCreateUser`, `AdminGetUser`, `AdminEnableUser`, `AdminDisableUser`, `AdminUserGlobalSignOut` and `AdminDeleteUser` (the last undoes an invitation whose database write failed).
- An Admin cannot deactivate or demote their own account. Deactivation blocks the next API call through the database flag and also disables the Cognito account and revokes its refresh tokens; the database flag is authoritative if Cognito is unreachable.

## 3. Authorization

- One entry point: `authorize(user, action, resource)`. Routers never implement their own checks.
- Deny by default. Unauthorized single-item reads return 404, not 403, where existence is itself sensitive.
- Search and listing filter in SQL, never after the fact, so snippets and counts do not leak.
- Every endpoint has automated tests for allowed and denied cases across roles; see [TESTING.md](TESTING.md).

## 4. Data protection

| Area | Control |
| --- | --- |
| In transit | TLS 1.2+ on CloudFront, ALB, RDS connections and S3; HSTS |
| At rest | RDS encrypted with KMS; S3 SSE-KMS; EBS/ephemeral storage encrypted |
| S3 | Block Public Access on; bucket policy denies non-TLS; documents bucket accessible only through presigned URLs and task roles; versioning on; access logging enabled |
| Backups | RDS automated backups with point-in-time recovery; restore rehearsal before go-live |
| Logs | No tokens, passwords or document content in logs; PII limited to user ID and email |

## 5. Upload and download safety

- Size limit and type allow-list enforced at presign time and re-checked by the worker (FR-DOC-006). The presigned PUT signs the exact size and type, so S3 itself rejects anything else (V-004).
- Worker sniffs content type from bytes; mismatches are rejected.
- Downloads served with `Content-Disposition: attachment`; previews (P2) render PDFs and images only, never raw HTML.
- Presigned URLs expire in minutes and are scoped to one object and method. Upload URLs also sign `If-None-Match: *`, so replaying one cannot overwrite the object.
- Every upload is scanned with GuardDuty Malware Protection for S3 and stays unavailable until the scan reports clean (FR-DOC-010, [ADR-0005](adr/0005-direct-s3-upload-and-sqs-worker.md)). Infected objects are removed, the version is marked `quarantined`, an audit event is written and an alert is sent. Scan failures or unsupported results mark the version `rejected`.
- Office-to-PDF conversion (P2) runs in an isolated worker container with no network egress beyond S3 and no secrets.

## 6. Web application security

- CORS allows only the web origin.
- CloudFront response headers policy sets CSP, `X-Content-Type-Options`, `Referrer-Policy`, `Frame-Options`/`frame-ancestors`.
- Input validated with Pydantic; SQL only through SQLAlchemy parameters; no string-built SQL.
- Application-level rate limiting on search, upload-initiation and admin endpoints in v1. WAF is deferred for cost ([ADR-0007](adr/0007-cost-constrained-deployment-profile.md)); add it when the budget allows.

## 7. Secrets and access

- Secrets in SSM Parameter Store SecureString (Secrets Manager only where a service requires it), injected into ECS tasks; never in images, repo, or `.env` files committed to git.
- Separate ECS task roles for API and worker, each limited to the exact buckets, queues and actions needed.
- CI authenticates to AWS with GitHub OIDC; no stored AWS keys.
- Production access by SSO roles; no shared accounts.

## 8. Audit and monitoring

- Application audit events (FR-AUD-*) are written in the same transaction as the change.
- AWS-level: CloudTrail management events enabled. General GuardDuty threat detection is deferred for cost; GuardDuty Malware Protection for S3 is enabled.
- Alarms: 5xx rate, auth failures spike, DLQ not empty, RDS CPU and free storage.

## 9. Supply chain and build

- Dependency scanning: Dependabot, `pip-audit`, `npm audit` in CI.
- Container image scan (for example Trivy) in CI; images run as non-root with minimal base images.
- Pin dependencies with lock files; review updates through PRs.

## 10. Compensating controls for the cost-constrained network

To avoid NAT gateway cost, ECS tasks run in public subnets with public IPs ([ADR-0007](adr/0007-cost-constrained-deployment-profile.md)). Compensating controls:

- Security groups allow no inbound traffic to tasks except the API port from the ALB security group; the worker has no inbound rules.
- RDS is in isolated subnets with no internet route and accepts only the API and worker security groups.
- Task roles are least privilege, so a compromised container cannot reach other resources.
- Containers run as non-root with minimal base images and read-only root filesystems where possible.
- Outbound access is limited by IAM, not by network; the worker and API make only AWS API calls.

Revisit when the budget allows: move tasks to private subnets with VPC endpoints.

## 11. Incident response

A short runbook will live in `docs/RUNBOOK.md` (planned, before first production deploy): who to contact, how to disable a user or rotate secrets, how to restore the database, how to preserve audit evidence.
