# Frontend

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-15 | **Related:** [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md), [../docs/adr/0009-ui-stack-tailwind-shadcn.md](../docs/adr/0009-ui-stack-tailwind-shadcn.md)

React, TypeScript and Vite single-page app, styled with Tailwind CSS. Folder layout follows [ARCHITECTURE.md](../docs/ARCHITECTURE.md) section 5.

## Current state

Skeleton only: a page showing the product name, React Router and TanStack Query providers, Tailwind, and Vitest. shadcn/ui is set up (`components.json`, style `radix-nova`, Radix primitives, Button component in `src/components/ui`). The generated API client and Cognito auth module are not added yet.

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
