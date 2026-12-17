# ADR-0010: Generated TypeScript API client with openapi-typescript and openapi-fetch

> **Status:** Accepted | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [0001-technology-stack.md](0001-technology-stack.md), [../API_DESIGN.md](../API_DESIGN.md), [../TESTING.md](../TESTING.md)

## Context

ADR-0001 chose FastAPI partly so that a typed frontend client could be generated from its OpenAPI schema. That left open which generator to use and how to keep the schema, the types and the code in step. The frontend runs on TypeScript 7, whose compiler no longer offers the JavaScript API that most OpenAPI generators build on.

## Decision

- The API's OpenAPI schema is exported to `backend/openapi.json` (`python -m app.cli.export_openapi`) and committed. A backend test fails when the file is out of date, so a route or schema change cannot merge without it.
- `openapi-typescript` turns that file into `frontend/src/lib/api/schema.d.ts` (`npm run api:generate`), also committed. CI regenerates it and fails on any difference.
- At runtime the app uses `openapi-fetch`, a small typed `fetch` wrapper (no generated runtime code). `frontend/src/lib/api` adds the access token to every request and retries a 401 once after refreshing the token. Token handling stays in `lib/auth` (ADR-0008).
- The generator lives in its own package, `frontend/codegen/`, with TypeScript 5 pinned there, because `openapi-typescript` (and `@hey-api/openapi-ts`, which was also tried) fail on TypeScript 7. The app itself stays on TypeScript 7.
- Error responses are declared in the schema as `application/problem+json` with a `ProblemDetails` body, matching what the API returns.

## Alternatives considered

- `@hey-api/openapi-ts`, Orval: generate runtime clients and hooks, so more code to review and own; Hey API also failed on TypeScript 7.
- Hand-written types and calls: no tool, but the types drift from the API, which is what this decision exists to prevent.
- Downgrading the app to TypeScript 5: avoids a second package, but gives up the project's TypeScript version for a build-time tool.

## Consequences

- Changing an endpoint takes two commands (`export_openapi`, then `npm run api:generate`); both are checked in CI.
- Two extra generated files are committed and reviewed in pull requests, which makes API changes visible in the diff.
- `frontend/codegen/` needs its own `npm ci`; `npm run api:generate` does it. It can be removed when the generator supports TypeScript 7.
