# ADR-0009: UI stack with Tailwind CSS and shadcn/ui

> **Status:** Accepted | **Owner:** Project lead | **Last updated:** 2026-12-10 | **Related:** [0001-technology-stack.md](0001-technology-stack.md), [../ARCHITECTURE.md](../ARCHITECTURE.md)

## Context

The frontend needs an accessible, consistent component set (NFR-A11Y-001) that a single developer can maintain and that Claude Code can modify easily.

## Decision

Use Tailwind CSS for styling and shadcn/ui components (built on Radix UI primitives), copied into `frontend/src/components/ui` so the code is owned by the repo. Supporting libraries: TanStack Query for server state, React Router, React Hook Form with Zod for forms, and `pdf.js` (via `react-pdf`) for preview in Phase 2.

## Alternatives considered

- MUI: complete and accessible, but heavier with a strong Material look.
- Ant Design: strong data components, but opinionated styling and larger bundle.

## Consequences

- Components are editable source, not a dependency, so upgrades are manual.
- Radix primitives give accessible dialogs, menus and focus handling by default.
- Data-heavy views (file lists, tables) are built with TanStack Table where needed.
