# Open Questions and Decisions Log

> **Status:** Active | **Owner:** Project lead | **Last updated:** 2026-12-17 | **Related:** [REQUIREMENTS.md](REQUIREMENTS.md), [adr/README.md](adr/README.md)

Rule: do not guess an open item in code or docs. Work around it, or ask. When resolved, move the row to the Resolved table and link the ADR if one exists.

## Open

"Blocks" shows which phase cannot be finished (or started) without the answer.

| ID | Question | Current default | Blocks |
| --- | --- | --- | --- |
| OQ-012 | Actual retention rules and legal drivers; who is the Records Manager. Answered "not known yet" on 2026-12-10 | Retention design stays fully configurable; gather rules from the business before Phase 3 | P3 |
| OQ-019 | Is the $100/month AWS budget the total across all environments (production plus any staging and dev)? Assumed yes | Assume total; staging is ephemeral, see [ADR-0007](adr/0007-cost-constrained-deployment-profile.md) | P0 |

## Phase 0 verification tasks (not questions, but must be confirmed before they are relied on)

These facts were assumed from general knowledge and must be checked against current AWS documentation for `ap-south-1` before infrastructure is built. The steps are in [PHASE0_SPIKE.md](PHASE0_SPIKE.md). Record the outcome here and in the relevant doc.

| ID | Verify | If it fails |
| --- | --- | --- |
| V-001 | Textract is available in `ap-south-1`; check supported file types, page and size limits for the async API | Choose Singapore (`ap-southeast-1`) or use a cross-region Textract call; supersede the region decision |
| V-002 | GuardDuty Malware Protection for S3 is available in `ap-south-1`; check its scan-result event format and size limits | Fall back to ClamAV in the worker (supersede ADR-0005 parts) |
| V-003 | SES in `ap-south-1`: production access request (leaving sandbox) is approved | Start the request early in Phase 0; use in-app notifications only until approved |
| V-004 | Presigned POST versus PUT: which enforces the 100 MB limit and content type | Choose POST with conditions; update API_DESIGN |
| V-005 | Monthly cost estimate for the minimal production footprint using the AWS Pricing Calculator | Reduce footprint or raise OQ-019 with the numbers |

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
