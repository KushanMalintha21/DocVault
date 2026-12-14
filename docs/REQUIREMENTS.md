# Requirements

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-10 | **Related:** [ROADMAP.md](ROADMAP.md), [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md), [GLOSSARY.md](GLOSSARY.md)

IDs are stable and never reused. Priority: **M** = Must, **S** = Should, **C** = Could. Phase refers to [ROADMAP.md](ROADMAP.md) (P1 = v1 release, P2, P3 later). Items marked *(proposed)* are my defaults awaiting confirmation; see [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

## 1. Context and scope

- **Users:** one organization, internal staff only. Fewer than 100 users, fewer than 100,000 documents.
- **Product:** DocVault.
- **Goal:** a secure, searchable, auditable repository for the organization's documents.
- **Team and constraints:** one developer working with Claude Code; no fixed deadline; AWS budget of about $100 per month (see NFR-COST-001, [adr/0007-cost-constrained-deployment-profile.md](adr/0007-cost-constrained-deployment-profile.md)).
- **Out of scope (decided 2026-12-10):** multi-tenancy, external or anonymous sharing links, check-out or locking of documents (versions are sufficient), conditional or parallel approval routing, notifications through Teams or Slack, e-signature, real-time co-editing, email ingestion, native mobile apps, multi-region deployment, and languages other than English.

## 2. Roles

| Role | Scope | Capabilities |
| --- | --- | --- |
| Admin | Global | Everything, including user, group, metadata-field and workflow administration |
| Member | Global | Create and manage content they have permission for |
| Viewer | Global | Read-only, even where a folder grants Editor |
| Records Manager | Global (P3) | Manage retention policies, legal holds, disposition review |

Per-item permissions (Viewer, Editor, Owner) are granted on folders and documents; see FR-ACL.

## 3. Functional requirements

### 3.1 Authentication and users (AUTH)

| ID | Requirement | Pri | Phase |
| --- | --- | --- | --- |
| FR-AUTH-001 | Users sign in through Amazon Cognito using Authorization Code flow with PKCE | M | P1 |
| FR-AUTH-002 | Self sign-up is disabled; Admins create or invite users | M | P1 |
| FR-AUTH-003 | MFA can be enforced for all users by configuration | S | P1 |
| FR-AUTH-004 | The API validates the Cognito JWT on every request and maps `sub` to an application user | M | P1 |
| FR-AUTH-005 | Admins can deactivate a user; deactivation takes effect on the next API call | M | P1 |
| FR-AUTH-006 | Admins manage groups and group membership | M | P1 |

### 3.2 Documents and versions (DOC)

| ID | Requirement | Pri | Phase |
| --- | --- | --- | --- |
| FR-DOC-001 | Upload one or many files into a folder (drag and drop), directly to S3 | M | P1 |
| FR-DOC-002 | Download the current or any earlier version | M | P1 |
| FR-DOC-003 | Uploading a new file to an existing document creates a new version; earlier versions are immutable and remain downloadable | M | P1 |
| FR-DOC-004 | A version can carry a change note | S | P1 |
| FR-DOC-005 | Restoring an earlier version creates a new version that copies it | S | P1 |
| FR-DOC-006 | Maximum file size is 100 MB. Default allow-list: PDF, Office (docx, xlsx, pptx, doc, xls, ppt), OpenDocument, images (png, jpg, tiff, gif), text, CSV. Both are configuration | M | P1 |
| FR-DOC-007 | A SHA-256 checksum is recorded for every version | M | P1 |
| FR-DOC-008 | Deleting a document moves it to Trash; it can be restored for 30 days; permanent deletion is an Admin action *(proposed)* | M | P1 |
| FR-DOC-009 | Warn when an uploaded file's checksum matches an existing document | C | P2 |
| FR-DOC-010 | Every upload is scanned for malware (GuardDuty Malware Protection for S3) before it becomes available; infected files are quarantined, removed, audited and reported to the uploader and Admins | M | P1 |

### 3.3 Organization: folders, tags, metadata (ORG)

| ID | Requirement | Pri | Phase |
| --- | --- | --- | --- |
| FR-ORG-001 | Hierarchical folders: create, rename, move, delete | M | P1 |
| FR-ORG-002 | Move documents between folders | M | P1 |
| FR-ORG-003 | Org-wide tags; add, remove and filter by tag | M | P1 |
| FR-ORG-004 | Admin-defined custom metadata fields (text, number, date, boolean, single-select) with optional required flag | M | P1 |
| FR-ORG-005 | Document types that bundle a set of metadata fields | S | P1 |
| FR-ORG-006 | Folder browsing with breadcrumbs, sorting and filtering | M | P1 |
| FR-ORG-007 | Folder names are unique within a parent; document names are unique within a folder | M | P1 |

### 3.4 Access control and sharing (ACL)

| ID | Requirement | Pri | Phase |
| --- | --- | --- | --- |
| FR-ACL-001 | Global roles Admin, Member, Viewer apply | M | P1 |
| FR-ACL-002 | Permissions Viewer, Editor, Owner can be granted to users or groups on a folder or a document | M | P1 |
| FR-ACL-003 | Permissions inherit from the parent folder; inheritance can be broken on an item | M | P1 |
| FR-ACL-004 | Owners share by granting access to internal users or groups; links require login and permission (no anonymous links) | M | P1 |
| FR-ACL-005 | Permissions are enforced server-side on every endpoint and in search results, including snippets | M | P1 |

### 3.5 Search and OCR (SRCH)

| ID | Requirement | Pri | Phase |
| --- | --- | --- | --- |
| FR-SRCH-001 | Search by name, tags and metadata | M | P1 |
| FR-SRCH-002 | Full-text search over document content with ranking and highlighted snippets | M | P1 |
| FR-SRCH-003 | Scanned PDFs and images are OCRed with AWS Textract; digital files use native text extraction | M | P1 |
| FR-SRCH-004 | Filters by folder, tag, document type, date range, owner and metadata | M | P1 |
| FR-SRCH-005 | Processing status (Queued, Processing, Indexed, Failed) is visible per version, with retry for Failed | M | P1 |
| FR-SRCH-006 | Only the current version's content is indexed | M | P1 |

### 3.6 Preview (PRV)

| ID | Requirement | Pri | Phase |
| --- | --- | --- | --- |
| FR-PRV-001 | In-browser preview of PDF, images and plain text | M | P2 |
| FR-PRV-002 | Office files (docx, xlsx, pptx) are converted to PDF by the worker for preview | S | P2 |
| FR-PRV-003 | Preview uses short-lived presigned URLs issued after a permission check | M | P2 |

### 3.7 Approval workflows (WF)

| ID | Requirement | Pri | Phase |
| --- | --- | --- | --- |
| FR-WF-001 | Admins define workflow templates with sequential approval steps (approver is a user or group) | M | P2 |
| FR-WF-002 | A document version can be submitted for approval; approvers approve or reject with a comment | M | P2 |
| FR-WF-003 | Lifecycle status: Draft, In Review, Approved, Rejected; an approved version cannot be changed, only superseded by a new version | M | P2 |
| FR-WF-004 | "My tasks" inbox lists pending approvals | M | P2 |
| FR-WF-005 | Email notification (Amazon SES) for new tasks and decisions | M | P2 |
| FR-WF-006 | In-app notifications (bell and list) for new tasks and decisions | M | P2 |

### 3.8 Audit trail (AUD)

| ID | Requirement | Pri | Phase |
| --- | --- | --- | --- |
| FR-AUD-001 | Every security-relevant or state-changing action writes an audit event: sign-in, view, download, upload, new version, move, delete, restore, permission change, admin action, workflow decision | M | P1 |
| FR-AUD-002 | An event records actor, action, target, outcome, timestamp, IP, user agent, request ID and details | M | P1 |
| FR-AUD-003 | The application's database role cannot update or delete audit events | M | P1 |
| FR-AUD-004 | Admin audit viewer with filtering and CSV export | M | P2 |

Recording audit events begins in P1 so no history is lost; the viewer ships in P2.

### 3.9 Retention and compliance (RET)

| ID | Requirement | Pri | Phase |
| --- | --- | --- | --- |
| FR-RET-001 | Retention policies: period, start trigger (created, last modified, or a date field) and end action (review or delete) | M | P3 |
| FR-RET-002 | Policies are assigned to folders or document types | M | P3 |
| FR-RET-003 | A legal hold blocks deletion and disposition of covered documents | M | P3 |
| FR-RET-004 | A disposition review queue lets the Records Manager approve deletion; a minimal tombstone record is retained | M | P3 |
| FR-RET-005 | Retention and legal-hold reports | S | P3 |

## 4. Non-functional requirements

| ID | Requirement | Phase |
| --- | --- | --- |
| NFR-PERF-001 | API p95 latency under 500 ms for metadata operations and under 1 s for search at target scale | P1 |
| NFR-PERF-002 | File transfer bypasses the API; throughput is limited only by client and S3 | P1 |
| NFR-AVAIL-001 | Best-effort availability with no formal SLA: single region, single-AZ database and one API task in v1 because of the budget. Multi-AZ RDS is the first upgrade (ADR-0007) *(proposed)* | P1 |
| NFR-DR-001 | RPO 15 minutes (RDS point-in-time recovery) and RTO 4 hours using backups and Terraform; S3 data is durable and versioned *(proposed)* | P1 |
| NFR-COST-001 | Total AWS spend of about $100 per month across all environments (assumed, OQ-019); budget alerts at 80% and 100%; staging is created on demand | P1 |
| NFR-SEC-001 | TLS 1.2+ everywhere; encryption at rest for RDS and S3 (KMS) | P1 |
| NFR-SEC-002 | Least-privilege IAM roles per service; no long-lived access keys; secrets in SSM Parameter Store SecureString or Secrets Manager | P1 |
| NFR-SEC-003 | S3 buckets are private with Block Public Access on | P1 |
| NFR-SEC-004 | OWASP Top 10 and ASVS Level 2 are the security baseline | P1 |
| NFR-OBS-001 | Structured JSON logs with request ID; CloudWatch alarms for error rate, queue depth, DLQ messages, RDS CPU and storage | P1 |
| NFR-MNT-001 | CI gates on lint, type check, tests and image scan; backend business-logic coverage of at least 80% *(proposed)* | P1 |
| NFR-PORT-001 | The full stack runs locally with Docker Compose without an AWS account (emulated S3 and SQS, fake OCR provider) | P1 |
| NFR-A11Y-001 | UI targets WCAG 2.1 AA | P1 |
| NFR-BRW-001 | Latest two versions of Chrome, Edge, Firefox and Safari | P1 |

## 5. Assumptions and constraints

1. AWS region is `ap-south-1` (Mumbai). Textract, GuardDuty Malware Protection for S3 and SES availability there must be verified in Phase 0 (V-001 to V-003 in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)).
2. Cognito is the only identity store; users are admin-invited. No external identity provider exists.
3. Textract handles OCR for scanned PDFs and images; limits must be verified for the region.
4. The system starts empty; no document import is required.
5. English-only UI, OCR and search configuration.
6. The $100 monthly budget is assumed to cover all environments (OQ-019).
7. Retention rules are not yet known (OQ-012); Phase 3 stays configurable until they are.
