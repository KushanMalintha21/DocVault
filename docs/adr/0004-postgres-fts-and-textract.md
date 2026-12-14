# ADR-0004: PostgreSQL full-text search with Textract OCR

> **Status:** Accepted | **Owner:** Project lead | **Last updated:** 2026-12-10 | **Related:** [../ARCHITECTURE.md](../ARCHITECTURE.md), [../DATA_MODEL.md](../DATA_MODEL.md)

## Context

Users must search inside document content, including scans. Scale is small. Permission filtering must be exact, and fewer moving parts is preferred.

## Decision

- Index extracted text in PostgreSQL using `tsvector` with a GIN index; query with `websearch_to_tsquery`, rank with `ts_rank_cd`, snippets with `ts_headline`.
- Extract text natively where possible (text PDFs, Office files, plain text); use AWS Textract only for images and PDFs without usable native text.
- Hide OCR behind an `OcrProvider` interface with a fake implementation for local development and tests.

## Alternatives considered

- OpenSearch: better relevance tuning and scale, but extra cost, operations, and a second place to enforce permissions.
- Tesseract in the worker: no per-page cost, but we would run and tune OCR ourselves.

## Consequences

- Permissions are enforced in the same SQL query that searches, so nothing leaks.
- Native-first extraction limits Textract per-page cost.
- Relevance tuning is more limited than a search engine; acceptable at this scale. Revisit if scale grows roughly tenfold or relevance complaints appear.
- Before finalizing region and file-size limits, verify Textract's current availability and limits (V-001; region and limits are recorded in OPEN_QUESTIONS, R-011 and R-015).
