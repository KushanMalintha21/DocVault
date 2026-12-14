# ADR-0003: Use Amazon Cognito for authentication

> **Status:** Accepted | **Owner:** Project lead | **Last updated:** 2026-12-10 | **Related:** [../SECURITY.md](../SECURITY.md), [../OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md)

## Context

Internal users need secure sign-in with MFA, without the team building and maintaining password storage, reset flows and token issuance.

## Decision

Use a Cognito user pool as the identity store. Users sign in via the Hosted UI with Authorization Code + PKCE. The API validates Cognito-issued JWTs and maps `sub` to an application `users` row. Authorization (roles, ACLs) stays in the application database, not in Cognito groups.

## Alternatives considered

- Custom JWT auth in FastAPI: full control but we would own credential security.
- Corporate SSO only: depends on an identity provider we have not confirmed (OQ-018, since answered: none exists, R-026). Cognito can federate with one later.

## Consequences

- MFA, password policy and recovery are managed by AWS.
- Application permissions are independent of the identity provider, so federation later does not change the data model.
- Follow-ups were resolved in [ADR-0008](0008-browser-and-local-development-authentication.md). On 2026-12-10 the organization confirmed it has no identity provider to federate (R-026), so users are Cognito-only and admin-invited.
