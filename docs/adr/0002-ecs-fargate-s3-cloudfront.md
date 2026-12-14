# ADR-0002: Run on ECS Fargate; host frontend on S3 + CloudFront

> **Status:** Accepted | **Owner:** Project lead | **Last updated:** 2026-12-10 | **Related:** [../INFRASTRUCTURE.md](../INFRASTRUCTURE.md)

## Context

The system is internal, small (under 100 users, under 100k documents) and run by a small team. It needs containers for the API and a background worker, with minimal operational burden.

## Decision

Run the API and worker as ECS Fargate services behind an ALB. Serve the built React app from a private S3 bucket through CloudFront.

## Alternatives considered

- EKS: powerful but heavy to operate for this scale.
- Single EC2 with Docker Compose: cheapest, but weak availability and patching burden.
- App Runner: simpler, but less control over networking and no first-class worker pattern.

## Consequences

- No servers to patch; per-task IAM roles give least privilege for API and worker separately.
- Fixed costs (ALB, NAT or endpoints, Multi-AZ RDS) matter at this scale; see INFRASTRUCTURE section 9.
- Frontend deploys are an S3 sync plus CloudFront invalidation, decoupled from backend deploys.
