# Frontend

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md), [../docs/adr/0009-ui-stack-tailwind-shadcn.md](../docs/adr/0009-ui-stack-tailwind-shadcn.md)

React, TypeScript and Vite single-page app, styled with Tailwind CSS. Folder layout follows [ARCHITECTURE.md](../docs/ARCHITECTURE.md) section 5.

## Current state

Skeleton only: a page showing the product name, React Router and TanStack Query providers, Tailwind, and Vitest. shadcn/ui is set up (`components.json`, style `radix-nova`, Radix primitives, Button component in `src/components/ui`). Sign-in is built: `src/lib/auth` is the only module that touches tokens (Authorization Code with PKCE through the Cognito Hosted UI, tokens in memory only, refresh before expiry, sign-out that also revokes the refresh token). `src/lib/api` is the typed API client: `schema.d.ts` is generated from `backend/openapi.json` (`npm run api:generate`, [ADR-0010](../docs/adr/0010-generated-typescript-api-client.md)), `openapi-fetch` makes the calls, and the wrapper sends the access token and retries a 401 once after refreshing. Use `useApi()` with `unwrap()` inside TanStack Query functions. The generator lives in `codegen/` with its own TypeScript 5, because it does not run on TypeScript 7. After sign-in the app calls `GET /me` and shows the user's name and role in an empty shell. Not built yet: routes beyond the shell, and the admin screens.

## Configuration

The app reads two public values from the Vite environment: `VITE_COGNITO_HOSTED_UI_URL` and `VITE_COGNITO_APP_CLIENT_ID`; `VITE_API_BASE_URL` is optional (default `http://localhost:8000`). Under Compose they come from `COGNITO_HOSTED_UI_URL` and `COGNITO_APP_CLIENT_ID` in the root `.env`; outside Docker put the `VITE_` names in `frontend/.env.local` (ignored by git). While they are unset the app says that sign-in is not configured. The redirect URI is the page origin, which must equal a callback URL on the app client exactly (`http://localhost:5173` by default).

## Commands

Run from `frontend/` (or use the Compose stack, which serves the dev server on `http://localhost:5173`):

| Purpose            | Command                                              |
| ------------------ | ---------------------------------------------------- |
| Dev server         | `npm run dev`                                        |
| Tests              | `npm test`                                           |
| Lint               | `npm run lint` (oxlint)                              |
| Format check / fix | `npm run format:check` / `npm run format` (Prettier) |
| Type check         | `npm run typecheck`                                  |
| Production build   | `npm run build`                                      |
