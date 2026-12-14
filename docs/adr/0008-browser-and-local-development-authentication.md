# ADR-0008: Browser and local-development authentication

> **Status:** Accepted | **Owner:** Project lead | **Last updated:** 2026-12-10 | **Related:** [0003-cognito-authentication.md](0003-cognito-authentication.md), [../SECURITY.md](../SECURITY.md)

## Context

ADR-0003 chose Cognito. Two follow-ups remained: how the browser holds tokens (OQ-004) and how developers authenticate locally (OQ-005).

## Decision

- **Browser:** a single-page app using Authorization Code with PKCE through the Cognito Hosted UI. Tokens are held in memory only, never in `localStorage` or `sessionStorage`. All token logic lives in one module, `frontend/src/lib/auth`, so it can later be replaced by a backend-for-frontend with httpOnly cookies.
- **Local development:** use a shared dev Cognito user pool (separate from production) with `http://localhost:5173` as an allowed callback URL. No dev-only token issuer and no auth bypass exists in the code.
- **Tests:** unit and integration tests use JWTs signed with a test key and a stubbed JWKS, so they need no network.

## Alternatives considered

- Backend-for-frontend with httpOnly cookies: stronger against token theft via XSS, but more backend work in v1.
- Dev-only token issuer or Cognito emulator: works offline but adds a code path that differs from production.

## Consequences

- A page reload requires re-authentication through the Hosted UI, which is usually transparent while the Cognito session is valid.
- XSS risk is mitigated through strict CSP, no inline scripts, and dependency scanning (see SECURITY.md).
- Local development needs internet access and an AWS dev user pool. Cognito's cost for this scale is expected to be negligible.
