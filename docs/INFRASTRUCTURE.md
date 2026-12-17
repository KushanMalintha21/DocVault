# Infrastructure and Deployment

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [adr/0002-ecs-fargate-s3-cloudfront.md](adr/0002-ecs-fargate-s3-cloudfront.md), [adr/0006-terraform-for-iac.md](adr/0006-terraform-for-iac.md), [adr/0007-cost-constrained-deployment-profile.md](adr/0007-cost-constrained-deployment-profile.md)

Region is `ap-south-1` (Mumbai). Because of the roughly $100/month budget, the deployment follows the cost-constrained profile in [ADR-0007](adr/0007-cost-constrained-deployment-profile.md). Where this file differs from a "textbook" setup, the reason is cost, and the upgrade path is listed in section 9.

## 1. Environments and accounts

| Environment | Purpose | Notes |
| --- | --- | --- |
| local | Developer machine | Docker Compose with LocalStack (S3, SQS); authenticates against the shared dev Cognito pool (ADR-0008) |
| dev (AWS) | Only a Cognito user pool for local development | Near-zero cost |
| staging | Release verification | Created on demand with Terraform, destroyed afterwards; not always on |
| production | Live | Always on, minimal footprint |

One AWS account for all environments, separated by naming (`docvault-<env>-...`), tags and IAM boundaries. Moving production to its own account is an upgrade for when budget and team allow.

Phase 0 verification before relying on regional services: V-001 (Textract), V-002 (GuardDuty Malware Protection for S3), V-003 (SES production access), see [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

## 2. AWS service map

| Need | Service | Notes |
| --- | --- | --- |
| Static frontend | S3 (private) + CloudFront with Origin Access Control | SPA fallback to `index.html`; security headers policy |
| API | ECS Fargate service behind an Application Load Balancer | One small task in v1; autoscaling configured but minimum 1 |
| Worker | ECS Fargate service on Fargate Spot | Scales on SQS queue depth, down to zero when idle |
| Database | RDS PostgreSQL 16, small burstable instance | Single-AZ in v1, encrypted, PITR, deletion protection |
| File storage | S3 documents bucket | SSE-KMS (or SSE-S3 if KMS cost matters), versioning, Block Public Access, TLS-only policy |
| Malware scanning | GuardDuty Malware Protection for S3 | Scan result events routed through EventBridge to SQS |
| Queues | SQS standard queues + DLQ | `ingest` (scan results), `extract` |
| OCR | Textract | Called by the worker only, after native extraction fails |
| Identity | Cognito user pool + app client (PKCE) | Hosted UI domain; separate dev and production pools. The API task role may call the Cognito admin actions listed in SECURITY section 2 on its pool |
| Secrets | SSM Parameter Store SecureString | Secrets Manager only where a service requires it (for example RDS managed password) |
| Images | ECR | Scan on push; lifecycle policy keeps only recent images |
| Email (P2) | SES | Production access request needed (V-003) |
| Logs and metrics | CloudWatch Logs and alarms | Short log retention (for example 14 days) |
| Audit | CloudTrail (management events) | Single trail |
| Budget control | AWS Budgets | Alerts at 80% and 100% of the monthly budget |
| DNS and TLS | Route 53, ACM | |
| Not in v1 | WAF, general GuardDuty threat detection, NAT gateways, Multi-AZ RDS | See section 9 |

## 3. Network

```mermaid
flowchart TB
    Internet --> CF[CloudFront]
    Internet --> ALB[ALB in public subnets]
    ALB -->|only allowed inbound| API[API task: public subnet, locked-down SG]
    W[Worker task: public subnet, no inbound] --> S3EP[S3 gateway endpoint]
    API --> RDS[(RDS: isolated subnets, no internet route)]
    W --> RDS
    API --> AWSAPIS[AWS service APIs over TLS]
    W --> AWSAPIS
```

- Two AZs for subnets (ALB requires it), but only one AZ's worth of tasks and database in v1.
- **No NAT gateway.** ECS tasks run in public subnets with public IPs so they can reach AWS APIs and ECR. Their security groups allow **no inbound** traffic except API port from the ALB security group. Workers have no inbound rules at all.
- RDS sits in isolated subnets with no internet route; it accepts connections only from the API and worker security groups.
- An S3 gateway endpoint (free) keeps S3 traffic off the internet path. Interface endpoints are not used in v1 because each has an hourly cost.
- Browsers upload and download directly with S3 using presigned URLs. The documents bucket needs a CORS rule for the web origin (and `http://localhost:5173` in dev) allowing `PUT` with the headers `content-type` and `if-none-match`; without it browser uploads fail at the preflight (V-004). The spike signed URLs for the regional endpoint (`<bucket>.s3.ap-south-1.amazonaws.com`); keep that.
- Public IPv4 addresses are billed; the number of tasks and load balancer subnets affects cost.

## 4. Docker

| Image | Contents | Notes |
| --- | --- | --- |
| `backend` | FastAPI app (uvicorn/gunicorn) | Multi-stage, slim Python 3.12 base, non-root user, no build tools in final stage |
| `worker` | Same code, different command | In P2 gains LibreOffice for Office-to-PDF; becomes its own Dockerfile target |
| `frontend` (dev only) | Vite dev server | Production is static files in S3, not a container |

Rules: one process per container; configuration via environment variables only; images tagged with the git SHA; `latest` is never deployed.

### Local stack (`docker-compose.yml`, planned)

| Service | Image | Purpose |
| --- | --- | --- |
| db | `postgres:16` | Database with extensions installed by migrations |
| localstack | LocalStack | S3 and SQS emulation |
| backend | local build | API with reload; validates tokens from the shared dev Cognito pool |
| worker | local build | SQS consumer with fake OCR provider and fake malware scanner reporting clean |
| frontend | local build | Vite dev server on port 5173 (registered Cognito callback URL) |
| mailpit (P2) | Mailpit | Capture outgoing email |

## 5. CI/CD (GitHub Actions)

| Stage | Steps |
| --- | --- |
| Pull request | Lint, type check, unit and integration tests, frontend tests, dependency and image scan |
| Merge to `main` | Build images, push to ECR with git SHA tag, run tests; optionally deploy to an on-demand staging environment |
| Release | Manual approval, then deploy the same image digests to production; run migrations as a one-off ECS task before the new tasks start |

CI authenticates to AWS through GitHub OIDC; no stored AWS keys. Database migrations must be backward compatible with the previous app version (expand, then contract).

## 6. Infrastructure as code

Terraform ([ADR-0006](adr/0006-terraform-for-iac.md)) under `infra/` with modules for network, database, storage, identity, compute and observability, and one root per environment. State in an S3 backend with S3-native locking (`use_lockfile`, no DynamoDB table); the state bucket comes from a one-time `infra/bootstrap` root. So far there is the `identity` module and the `dev` root (the Cognito pool used for local development); see [../infra/README.md](../infra/README.md). All resources tagged `project=docvault`, `environment`, `owner`. Staging must be fully destroyable with one command.

## 7. Backup and disaster recovery

| Data | Mechanism | Target |
| --- | --- | --- |
| PostgreSQL | Automated backups with PITR; 7-day retention to limit cost *(proposed)* | RPO 15 min, RTO 4 h (NFR-DR-001) |
| S3 documents | Versioning; no cross-region replication in v1 | Durable by design |
| Configuration | Everything in Terraform | Rebuild environment from code |

A single-AZ database means an AZ outage causes downtime until restored; this is accepted for v1 (NFR-AVAIL-001). A restore rehearsal is a Phase 1 exit criterion ([ROADMAP.md](ROADMAP.md)).

## 8. Observability

- JSON logs to CloudWatch with request ID correlation; short retention.
- Alarms (kept few to limit cost): ALB 5xx, API task restarts, SQS oldest message age, DLQ depth greater than zero, RDS CPU, free storage and connections.
- Malware detections raise an alert (SNS email) in addition to the audit event.
- One simple CloudWatch dashboard for production.

## 9. Cost and upgrade path

Budget: about $100 per month in total (NFR-COST-001, OQ-019).

Main cost drivers in this design: the ALB (about $23 a month), the API Fargate task ($19), RDS ($18) and public IPv4 addresses ($11), together about 78 percent of the total. GuardDuty Malware Protection (per GB scanned) and Textract (per page) are small at the assumed volumes but scale with usage. CloudFront, Cognito, SQS, S3 and SSM are small at this scale.

The V-005 estimate (R-031, from the AWS price lists for `ap-south-1`, excluding tax) is **$91.70 per month** for the minimal production footprint plus a few hours of staging, and $101 to $105 with 10 to 15 percent headroom. That is at or just over the budget, so it is open question OQ-020. The assumptions and what moves the number are in [PHASE0_SPIKE.md](PHASE0_SPIKE.md) (V-005 estimate details). The cheapest changes are running the API task on ARM (Graviton) and at 0.25 vCPU and 0.5 GB, which together bring the total to about $78.

Cost controls already in the design: native text extraction before Textract, worker on Fargate Spot scaling to zero, no NAT, no WAF, ephemeral staging, short log retention, ECR lifecycle policy, and budget alerts.

Upgrade order when the budget allows: Multi-AZ RDS, then a second API task, then private subnets with VPC endpoints, then WAF, then GuardDuty threat detection, then a permanent staging environment (and separate AWS accounts).
