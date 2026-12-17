# ADR-0007: Cost-constrained deployment profile

> **Status:** Proposed | **Owner:** Project lead | **Last updated:** 2026-12-17 | **Related:** [../INFRASTRUCTURE.md](../INFRASTRUCTURE.md), [../SECURITY.md](../SECURITY.md), [0002-ecs-fargate-s3-cloudfront.md](0002-ecs-fargate-s3-cloudfront.md)

## Context

The AWS budget is about $100 per month, assumed to cover all environments (OQ-019). The team is one developer. The architecture in ADR-0002 (ALB, Fargate, RDS, S3, CloudFront, Cognito, SQS, Textract) is sound but its fixed costs alone approach this budget, particularly NAT gateways, Multi-AZ RDS, extra always-on tasks and a permanent staging environment. Prices were checked in V-005 (R-031): the estimate is $91.70 a month, $101 to $105 with headroom, which is at the budget; whether to accept it is OQ-020 in [../OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md).

## Decision

Run a minimal production footprint and trade some redundancy and defense in depth for cost, with each trade documented and reversible:

1. **One always-on environment (production).** Staging is created on demand from Terraform for release verification and destroyed afterwards. Local development uses Docker Compose plus a shared dev Cognito user pool.
2. **One AWS account** with environments separated by naming, tags and IAM boundaries.
3. **No NAT gateway.** ECS tasks run in public subnets with public IPs. Security groups allow inbound traffic only from the ALB. RDS stays in isolated subnets with no internet route. An S3 gateway endpoint (free) is used.
4. **RDS single-AZ** (small burstable instance) with automated backups and point-in-time recovery. Multi-AZ is the first upgrade when budget allows.
5. **Smallest practical Fargate sizes.** One API task; the worker runs on Fargate Spot and scales to zero when queues are empty (workers are idempotent).
6. **No WAF in v1.** Application-level rate limiting instead. Add WAF when budget allows.
7. **No general GuardDuty threat detection in v1.** GuardDuty Malware Protection for S3 stays enabled (ADR-0005, R-016).
8. **Secrets in SSM Parameter Store SecureString** where possible.
9. **CloudWatch** with short log retention and a small set of alarms; AWS Budgets alert at 80% and 100% of the monthly budget.

## Alternatives considered

- Keep the full design (private subnets, NAT, Multi-AZ, WAF, permanent staging): better resilience and isolation but likely exceeds the budget.
- Single EC2 with Docker Compose: cheapest, but rejected in ADR-0002 for availability and patching reasons.

## Consequences

- Availability is best effort (single-AZ database, one API task); see NFR-AVAIL-001. Recovery relies on backups and Terraform.
- Tasks having public IPs enlarges the attack surface slightly; compensated by security-group lockdown, no inbound ports except from the ALB, minimal images and task roles.
- Revisit this ADR when the budget rises or usage grows: first Multi-AZ RDS, then private subnets with VPC endpoints, then WAF, then a permanent staging environment.
- Costs must be re-estimated in Phase 0 (V-005). If the estimate exceeds the budget, reduce scope or raise OQ-019 before building.
