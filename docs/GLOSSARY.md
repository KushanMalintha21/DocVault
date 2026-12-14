# Glossary

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-10 | **Related:** [REQUIREMENTS.md](REQUIREMENTS.md)

Use these terms consistently in code, docs and conversation. If a new term is introduced, add it here.

| Term | Meaning |
| --- | --- |
| Document | A logical item with a name, folder, metadata and one or more versions. Not the file itself. |
| Version | One uploaded file belonging to a document. Numbered 1, 2, 3 and immutable once available. |
| Current version | The latest available version of a document. Only this version is indexed for search. |
| Folder | A node in the hierarchy that contains folders and documents. |
| Tag | A free-form, organization-wide label attached to documents. |
| Metadata field | An Admin-defined attribute (text, number, date, boolean, single-select). |
| Document type | A named set of metadata fields applied to documents (for example "Contract"). |
| Role | A global capability level: Admin, Member, Viewer (and Records Manager in P3). |
| Permission | A per-item level: Viewer, Editor or Owner, granted on a folder or document. |
| Principal | A user or a group that can be granted a permission. |
| ACL entry | One grant: principal + permission on a folder or document. |
| Effective permission | The result after role, inheritance and explicit grants are combined. The only value the API enforces. |
| Trash | Soft-deleted documents, restorable for 30 days. |
| Presigned URL | A time-limited S3 URL that lets the browser upload or download one object directly. |
| Worker | The background service that consumes SQS queues (finalize upload, extract text, previews, retention scans). |
| Upload status | State of a version after upload: pending, available, rejected, quarantined. |
| Quarantined | A version whose file failed the malware scan; the object is deleted and the version is never available. |
| Rejected | A version whose scan could not complete or whose file failed validation. |
| Processing status | State of a version in the pipeline: Queued, Processing, Indexed, Failed. |
| DocVault | The product name. Used in the UI, Cognito and AWS resource names (`docvault-<env>-...`). |
| Native extraction | Reading text directly from digital files (text PDFs, docx, xlsx, pptx, txt, csv) without OCR. |
| OCR | Optical character recognition, done by AWS Textract for scanned PDFs and images. |
| Audit event | An immutable record of an action: who, what, when, where, outcome. |
| Workflow template | An Admin-defined sequence of approval steps (P2). |
| Task | A pending approval assigned to a user or group (P2). |
| Retention policy | A rule defining how long documents are kept and what happens afterwards (P3). |
| Legal hold | A flag that blocks deletion regardless of retention (P3). |
| Disposition | The reviewed deletion or archival of a document at end of retention (P3). |
| ADR | Architecture Decision Record: a short document capturing one decision and its reasons. |
| Registry | The table in `docs/README.md` listing every Markdown file in the repo. |
