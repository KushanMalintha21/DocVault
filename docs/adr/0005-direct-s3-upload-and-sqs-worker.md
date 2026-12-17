# ADR-0005: Direct-to-S3 uploads, malware scan and an SQS-driven worker

> **Status:** Accepted | **Owner:** Project lead | **Last updated:** 2026-12-17 | **Related:** [../ARCHITECTURE.md](../ARCHITECTURE.md), [../SECURITY.md](../SECURITY.md), [../OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md)

## Context

Documents can be up to 100 MB. Streaming them through the API wastes API capacity, complicates timeouts, and increases attack surface. Post-upload work (malware scan, integrity checks, extraction, OCR, previews) is slow and must be retried safely. Malware scanning with GuardDuty Malware Protection for S3 was chosen on 2026-12-10 (R-016).

## Decision

- The API issues short-lived presigned URLs; browsers upload to and download from S3 directly.
- Uploads use a presigned **PUT** that signs `Content-Length`, `Content-Type` and `If-None-Match: *`, so S3 accepts only the declared size and type and refuses an overwrite through a replayed URL (V-004, R-030).
- GuardDuty Malware Protection for S3 scans each new object in the documents bucket. Its scan-result event (delivered through EventBridge) feeds an SQS ingest queue.
- The worker handles the result: `NO_THREATS_FOUND` leads to finalization (size, content sniffing, SHA-256, mark `available`, enqueue extraction); `THREATS_FOUND` marks the version `quarantined`, removes the object, writes an audit event and alerts; unsupported or failed scans mark the version `rejected` with a reason and allow retry.
- Failures retry and land in a DLQ. Workers are idempotent.
- Finalization is driven by the scan-result event, not by a client "complete" call.
- Locally there is no GuardDuty: LocalStack's S3 ObjectCreated event feeds the same queue through a fake scanner that reports clean, selected by configuration.

## Alternatives considered

- Proxy uploads through the API: simpler to reason about, but poor for large files and scaling.
- Presigned POST with a policy (`content-length-range`, `Content-Type`): also works, but enforces only a size range, adds a `fields` object and `FormData` handling, and overwrite protection was not shown for it (V-004).
- Client "complete" endpoint: the client could skip or forge it.
- ClamAV in the worker: no scan fee, but we would run and update it. This is the fallback if V-002 fails.
- Lambda for processing: fits, but a shared Python codebase on Fargate keeps one deployment and test model.

## Consequences

- API stays small and fast; S3 handles transfer.
- Uploads become available only after the scan completes, adding a short delay.
- GuardDuty Malware Protection has a per-GB scan cost; include it in the budget estimate (V-005).
- Accepted on 2026-12-16 after the Phase 0 spike: V-002 (GuardDuty available in `ap-south-1`, scan-result events as recorded in R-029) and V-004 (presigned PUT, R-030). V-002b (GuardDuty size and archive limits) was checked on 2026-12-17 (R-032) and does not change this design; the one product effect, password-protected files returning `UNSUPPORTED`, is OQ-021.
- Uploads need a CORS rule on the documents bucket for the web origin; the API must validate size and type before signing.
