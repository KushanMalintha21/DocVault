# Open Questions and Decisions Log

> **Status:** Active | **Owner:** Project lead | **Last updated:** 2026-12-17 | **Related:** [REQUIREMENTS.md](REQUIREMENTS.md), [adr/README.md](adr/README.md)

Rule: do not guess an open item in code or docs. Work around it, or ask. When resolved, move the row to the Resolved table and link the ADR if one exists.

## Open

"Blocks" shows which phase cannot be finished (or started) without the answer.

| ID | Question | Current default | Blocks |
| --- | --- | --- | --- |
| OQ-020 | The V-005 estimate is $91.70 a month before headroom and $101 to $105 with 10 to 15 percent, so it is at or just over the $100 budget. (1) Adopt the cost levers (API task on ARM at 0.25 vCPU and 0.5 GB brings it to about $78, or $90 with 15 percent) or raise the budget? (2) Does the $100 include tax? The estimate excludes it; if the account is billed with GST (about 18 percent) and the `docvault-monthly` budget counts tax, the real figure is higher | Plan with the cost levers; ADR-0007 stays Proposed until answered | Infrastructure build (Phase 0 exit) |
| OQ-021 | Password-protected files (for example a protected PDF or Office file) cannot be scanned by GuardDuty: the scan is skipped with `UNSUPPORTED` / `PASSWORD_PROTECTED`, and where it cannot tell a file is protected it scans only the encrypted bytes. Under ADR-0005 they would be `rejected`. Should users be able to upload them anyway (for example after an Admin approves, or with a visible "not scanned" flag), or are they refused? | Refuse them (`rejected` with the reason shown to the uploader), the secure default | Phase 1 upload slice |
| OQ-022 | Which domain name will DocVault use (web, API and sending email), and who controls its DNS? None exists in the AWS account (no Route 53 hosted zone or registered domain, checked 2026-12-17). It is needed for the SES sending identity and production access (V-003), for ACM certificates, so for HTTPS on the ALB (a publicly trusted certificate needs a domain) and a custom name on CloudFront, and for the production Cognito callback URLs. Registration through Route 53 costs $16 a year for `.com` ($1.33 a month), $8 for `.in`, $17 for `.dev` (Route 53 price API, 2026-12-17), and is not in the V-005 total; an existing organization domain with a subdomain costs nothing extra | None. Phase 2 email notifications stay in-app only; local development and the dev Cognito pool are not affected | V-003, production HTTPS, Phase 2 email |
| OQ-012 | Actual retention rules and legal drivers; who is the Records Manager. Answered "not known yet" on 2026-12-10 | Retention design stays fully configurable; gather rules from the business before Phase 3 | P3 |

## Phase 0 verification tasks (not questions, but must be confirmed before they are relied on)

These facts were assumed from general knowledge and must be checked against current AWS documentation for `ap-south-1` before infrastructure is built. The steps are in [PHASE0_SPIKE.md](PHASE0_SPIKE.md). Record the outcome here and in the relevant doc.

| ID | Verify | If it fails |
| --- | --- | --- |
| V-003 | SES in `ap-south-1`: production access request (leaving sandbox) is approved. **Blocked: no domain yet (OQ-022); sandbox status checked 2026-12-17** | Start the request early in Phase 0; use in-app notifications only until approved |

## Resolved

| ID | Decision | Date | Reference |
| --- | --- | --- | --- |
| R-001 | Single organization, internal use only | 2026-12-10 | REQUIREMENTS §1 |
| R-002 | Scale: under 100 users, under 100k documents | 2026-12-10 | REQUIREMENTS §1 |
| R-003 | v1 includes upload/download/versioning, folders/tags/metadata, roles/permissions/sharing, full-text search with OCR | 2026-12-10 | ROADMAP Phase 1 |
| R-004 | Approval workflows, audit trail, preview and retention are in scope, phased after v1 (audit recording starts in v1) | 2026-12-10 | ROADMAP |
| R-005 | Authentication through AWS Cognito | 2026-12-10 | ADR-0003 |
| R-006 | Compute on ECS Fargate; frontend on S3 + CloudFront | 2026-12-10 | ADR-0002 |
| R-007 | Search with PostgreSQL full-text search and AWS Textract OCR | 2026-12-10 | ADR-0004 |
| R-008 | No specific compliance regime; follow good security practice | 2026-12-10 | SECURITY |
| R-009 | Stack: React, FastAPI, PostgreSQL, Docker, AWS | 2026-12-10 | ADR-0001 |
| R-010 (OQ-001) | Product name: **DocVault** | 2026-12-10 | README |
| R-011 (OQ-002) | AWS region: `ap-south-1` (Mumbai), subject to V-001, V-002, V-003 | 2026-12-10 | INFRASTRUCTURE §1 |
| R-012 (OQ-003) | Infrastructure as code: Terraform | 2026-12-10 | ADR-0006 |
| R-013 (OQ-004) | Browser tokens: SPA with PKCE, tokens in memory only, behind one auth module | 2026-12-10 | ADR-0008 |
| R-014 (OQ-005) | Local development uses a shared dev Cognito user pool | 2026-12-10 | ADR-0008 |
| R-015 (OQ-006) | Max upload 100 MB; default allow-list: PDF, Office (docx, xlsx, pptx and legacy doc, xls, ppt), OpenDocument, images (png, jpg, tiff, gif), text, CSV. The list is configuration | 2026-12-10 | REQUIREMENTS FR-DOC-006 |
| R-016 (OQ-007) | Malware scanning with GuardDuty Malware Protection for S3 | 2026-12-10 | ADR-0005, FR-DOC-010 |
| R-017 (OQ-008) | External and anonymous sharing links are out of scope | 2026-12-10 | REQUIREMENTS §1 |
| R-018 (OQ-009) | No check-out or locking; versions are enough | 2026-12-10 | REQUIREMENTS §1 |
| R-019 (OQ-010) | Workflows are sequential steps only | 2026-12-10 | REQUIREMENTS FR-WF-001 |
| R-020 (OQ-011) | Notifications: in-app inbox and email via SES only | 2026-12-10 | REQUIREMENTS FR-WF-004 to 006 |
| R-021 (OQ-013) | English only for OCR and search | 2026-12-10 | REQUIREMENTS §1 |
| R-022 (OQ-014) | UI: Tailwind CSS + shadcn/ui | 2026-12-10 | ADR-0009 |
| R-023 (OQ-015) | GitHub and GitHub Actions, OIDC to AWS | 2026-12-10 | INFRASTRUCTURE §5 |
| R-024 (OQ-016) | Team: one developer (with Claude Code). No fixed deadline. AWS budget: $100/month (total assumed, see OQ-019) | 2026-12-10 | ROADMAP, ADR-0007 |
| R-025 (OQ-017) | No documents to import at launch; start empty | 2026-12-10 | REQUIREMENTS §5 |
| R-026 (OQ-018) | No external identity provider; Cognito users only, admin-invited | 2026-12-10 | ADR-0003 |
| R-027 (V-001) | Textract works in `ap-south-1` (verified 2026-12-17 with a real async job on a PDF). Async limits: PDF and TIFF up to 500 MB and 3,000 pages; JPEG and PNG up to 10 MB; GIF and legacy Office files are not supported, so the worker skips OCR for them (unsupported or oversized files are marked with a reason, not retried). Sync API is 1 page and 10 MB, so it is not used | 2026-12-17 | ARCHITECTURE 3.2, PHASE0_SPIKE |
| R-029 (V-002) | GuardDuty Malware Protection for S3 works in `ap-south-1` (verified 2026-12-17: a protection plan went ACTIVE; a clean file returned `NO_THREATS_FOUND` and the EICAR test file `THREATS_FOUND` within about one second, as EventBridge events and as the object tag `GuardDutyMalwareScanStatus`). Event format recorded in PHASE0_SPIKE; the plan also scans and reports a `malware-protection-resource-validation-object` it creates, which the worker must ignore | 2026-12-17 | ARCHITECTURE 3.1, ADR-0005, PHASE0_SPIKE |
| R-028 (OQ-019) | The $100/month budget is the total for the whole AWS account. The earlier project left no resources behind. A `docvault-monthly` budget with alerts at 80% and 100% (actual) and 100% (forecast) exists | 2026-12-17 | ADR-0007, PHASE0_SPIKE |
| R-030 (V-004) | Uploads use a presigned PUT that signs `Content-Length`, `Content-Type` and `If-None-Match: *` (verified 2026-12-16: S3 rejects any other size or type with 403, and a replayed URL with 412). Presigned POST also works (range and type conditions) but was not chosen: it adds a `fields` object and range-only size. The API validates size (1 to 104857600 bytes) and type before signing; the documents bucket needs a CORS rule for the web origin allowing `PUT` with `content-type` and `if-none-match` | 2026-12-16 | ADR-0005, API_DESIGN §3, PHASE0_SPIKE |
| R-031 (V-005) | Monthly cost for the minimal production footprint in `ap-south-1`, from the AWS price lists: $91.70 before headroom (ALB 23.29, Fargate API 18.93, RDS 17.95, public IPv4 11.15, everything else under $4 a line), $101 to $105 with 10 to 15 percent headroom, excluding tax. Assumptions, sensitivities and gaps are in PHASE0_SPIKE. Whether this is acceptable is OQ-020 | 2026-12-17 | ADR-0007, INFRASTRUCTURE §9, PHASE0_SPIKE |
| R-032 (V-002b) | GuardDuty Malware Protection for S3 limits do not constrain the design (from the AWS documentation, not tested with real objects): maximum object size 100 GB against our 100 MB cap, 100,000 extracted files, 100 nesting levels. Anything over a limit, a password-protected file or an archive with an extreme compression ratio gets result `UNSUPPORTED` with a `statusReasons` entry; `ACCESS_DENIED` and `FAILED` are the other non-clean results. The worker keeps marking every non-clean result `rejected` with the reason. Password-protected uploads are OQ-021 | 2026-12-17 | ARCHITECTURE 3.1, ADR-0005, PHASE0_SPIKE |
