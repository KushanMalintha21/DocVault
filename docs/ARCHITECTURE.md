# Architecture

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [REQUIREMENTS.md](REQUIREMENTS.md), [DATA_MODEL.md](DATA_MODEL.md), [INFRASTRUCTURE.md](INFRASTRUCTURE.md), [adr/README.md](adr/README.md)

## 1. Overview

A single-page React app talks to a FastAPI REST API. File bytes never pass through the API: the browser uploads to and downloads from S3 with presigned URLs. A separate worker service (same codebase as the API) processes uploaded files asynchronously through SQS: integrity checks, text extraction, OCR and later previews and retention scans. PostgreSQL holds metadata, permissions, audit events and the full-text index.

```mermaid
flowchart LR
    U[Browser: React SPA] -->|static assets| CF[CloudFront + S3 web bucket]
    U -->|OIDC PKCE| COG[Cognito]
    U -->|REST + JWT| ALB[ALB]
    ALB --> API[API: FastAPI on ECS Fargate]
    U -->|presigned PUT/GET| S3[(S3 documents bucket)]
    API --> DB[(RDS PostgreSQL)]
    API -->|presign| S3
    S3 -->|new object| GD[GuardDuty Malware Protection]
    GD -->|scan result via EventBridge| Q[SQS ingest queue]
    Q --> W[Worker: ECS Fargate Spot]
    W --> DB
    W --> S3
    W --> TX[Textract]
    Q -.->|failures| DLQ[SQS DLQ]
```

## 2. Components

| Component | Responsibility | Tech |
| --- | --- | --- |
| Web app | UI, auth redirect flow, direct S3 transfer | React, TypeScript, Vite, TanStack Query, React Router |
| API | Auth validation, authorization, business rules, metadata, search, presigning, audit | FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic |
| Worker | Async processing from SQS | Same codebase; different entrypoint and image |
| Database | Metadata, ACLs, audit, full-text index | PostgreSQL 16 (RDS) |
| Object storage | Document files, previews | S3 (SSE-KMS, private) |
| Identity | Users, passwords, MFA, tokens | Cognito user pool |
| OCR | Text from scans and images | AWS Textract |

## 3. Key flows

### 3.1 Upload

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant S as S3
    participant G as GuardDuty
    participant Q as SQS
    participant W as Worker
    participant D as PostgreSQL
    B->>A: POST /documents (name, size, type, folder)
    A->>A: authorize(Editor on folder), validate size and type
    A->>D: insert document + version (upload_status = pending)
    A-->>B: presigned PUT URL (exact size, type and no-overwrite signed)
    B->>S: PUT file
    S->>G: new object scanned
    G->>Q: scan result event (via EventBridge)
    Q->>W: finalize_upload
    alt no threats found
        W->>S: read object, verify size, sniff type, compute SHA-256
        W->>D: version available, current_version updated, audit event
        W->>Q: enqueue extract_text
    else threat found
        W->>S: delete object
        W->>D: version quarantined, audit event, alert
    end
    B->>A: GET version status (poll)
```

Why the scan-result event and not a client "complete" call: the client cannot skip or fake finalization, a failed browser tab does not leave a half-finished version, and nothing becomes available before it is scanned. Scan failures or unsupported results mark the version `rejected` with a reason. The event format was verified on 2026-12-17 (R-029): detail-type `GuardDuty Malware Protection Object Scan Result`, with `detail.scanResultDetails.scanResultStatus` of `NO_THREATS_FOUND` or `THREATS_FOUND` (a threat entry carries the name and engine) and the object in `detail.s3ObjectDetails`; results arrive about a second after upload, and the object is also tagged `GuardDutyMalwareScanStatus`. The worker must ignore events for keys it did not expect, because GuardDuty creates and scans its own `malware-protection-resource-validation-object`. Any status other than `NO_THREATS_FOUND` or `THREATS_FOUND` marks the version `rejected` with the reason. The AWS documentation (R-032, not yet observed in a real event) lists three more: `UNSUPPORTED` with a reason in `statusReasons` (password-protected, over a size, file-count, depth or compression-ratio limit, or an unsupported storage class), `ACCESS_DENIED` (a permission or configuration fault, or `OBJECT_E_TAG_CHANGED`, meaning the object was replaced and a newer scan follows, so the worker must not reject the version for that reason alone) and `FAILED` (a GuardDuty internal error; the object can be scanned again on demand). None of the limits is near our 100 MB cap. Sample events are in [PHASE0_SPIKE.md](PHASE0_SPIKE.md). Locally there is no GuardDuty: LocalStack's S3 event feeds the same queue through a fake scanner that reports clean ([ADR-0005](adr/0005-direct-s3-upload-and-sqs-worker.md)).

### 3.2 Text extraction and OCR

1. Worker picks `extract_text` for the version.
2. **Native first:** text PDFs (pypdf), docx, xlsx, pptx, txt and csv are parsed in the worker.
3. **OCR when needed:** images, and PDFs whose native text is empty or very sparse, go to Textract (asynchronous API on the S3 object). The worker polls for completion with backoff.
4. Text is stored in `document_content` with a `tsvector`; processing status becomes Indexed. Errors retry, then go to the DLQ and the status becomes Failed (FR-SRCH-005).

Extraction is behind an `OcrProvider` interface so local development and tests use a fake provider (NFR-PORT-001). Verified on 2026-12-17 (R-027): Textract works in `ap-south-1`; the async API takes PDF and TIFF up to 500 MB and 3,000 pages, and JPEG and PNG up to 10 MB, but not GIF. The worker therefore sends only supported files within those limits to Textract; anything else is indexed from native text if possible and otherwise marked as not searchable with a reason, never retried (see ADR-0004).

### 3.3 Download

1. Browser calls `GET /documents/{id}/versions/{n}/download`.
2. API runs `authorize(Viewer)`, writes an audit event, and returns a presigned GET URL (short expiry, `Content-Disposition: attachment`).
3. Browser downloads from S3.

### 3.4 Search

1. `GET /search?q=...&filters...`
2. API builds a query using `websearch_to_tsquery`, ranks with `ts_rank_cd`, creates snippets with `ts_headline`.
3. The query joins the effective-permission check so unauthorized documents and snippets never leave the database (FR-ACL-005).

### 3.5 Authentication and authorization

- Browser signs in with Cognito Hosted UI (Authorization Code + PKCE) and sends the access token as `Authorization: Bearer`.
- API verifies signature (JWKS, cached), issuer, audience/client, expiry and `token_use`. It maps `sub` to `users`, rejects inactive users, and loads global role.
- Authorization is a single function, `authorize(user, action, resource)`, combining global role, explicit ACL entries and inheritance. See [SECURITY.md](SECURITY.md) and [DATA_MODEL.md](DATA_MODEL.md).

## 4. Backend structure

```text
backend/
├── app/
│   ├── main.py              # FastAPI app factory
│   ├── api/v1/              # Routers (thin)
│   ├── core/                # config, security (JWT), logging, errors, request context
│   ├── db/                  # engine, session, base
│   ├── models/              # SQLAlchemy models
│   ├── schemas/             # Pydantic request/response models
│   ├── services/            # Business logic: access.py, documents.py, folders.py, search.py, audit.py ...
│   ├── storage/             # S3 client abstraction
│   ├── ocr/                 # OcrProvider interface, textract.py, fake.py
│   └── worker/              # SQS consumer loop and job handlers
├── alembic/                 # Migrations
└── tests/
```

Rules: routers call services; services own transactions and call `authorize()` and `audit.record()`; only `storage/` talks to S3 and only `ocr/` talks to Textract.

## 5. Frontend structure

```text
frontend/src/
├── app/            # routes, providers, layout
├── features/       # documents, folders, search, admin, auth ...
├── components/     # shared UI
├── lib/            # api client (generated from OpenAPI), auth module, utils
└── test/
```

The API client types are generated from the backend OpenAPI schema (`backend/openapi.json`) with `openapi-typescript` and called through `openapi-fetch`, so types cannot drift; both files are committed and checked in CI ([ADR-0010](adr/0010-generated-typescript-api-client.md)). All token handling lives in one `lib/auth` module with in-memory tokens ([ADR-0008](adr/0008-browser-and-local-development-authentication.md)). UI is Tailwind CSS with shadcn/ui components in `components/ui` ([ADR-0009](adr/0009-ui-stack-tailwind-shadcn.md)).

## 6. Cross-cutting concerns

| Concern | Approach |
| --- | --- |
| Configuration | Environment variables validated by Pydantic Settings; secrets from SSM Parameter Store injected by ECS |
| Logging | JSON logs with `request_id`, `user_id`; no document content or tokens in logs |
| Errors | RFC 9457 problem+json responses; see [API_DESIGN.md](API_DESIGN.md) |
| Auditing | `audit.record()` called inside the same DB transaction as the change |
| Idempotency | Workers are idempotent; SQS delivery is at-least-once |
| Background jobs | SQS standard queues with a DLQ and a max-receive count |
| Time | All timestamps `timestamptz`, UTC |

## 7. Scale and limits

At under 100 users and under 100k documents, a single small RDS instance (single-AZ in v1 because of the budget, see [ADR-0007](adr/0007-cost-constrained-deployment-profile.md)) with a GIN index on the search vector is adequate; no separate search cluster is needed (ADR-0004). If scale grows by an order of magnitude, the first things to revisit are search (OpenSearch), ACL evaluation cost, and audit table partitioning.
