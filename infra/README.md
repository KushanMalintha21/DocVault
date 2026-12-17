# Infrastructure

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [../docs/INFRASTRUCTURE.md](../docs/INFRASTRUCTURE.md), [../docs/adr/0006-terraform-for-iac.md](../docs/adr/0006-terraform-for-iac.md), [../docs/adr/0007-cost-constrained-deployment-profile.md](../docs/adr/0007-cost-constrained-deployment-profile.md), [../docs/adr/0008-browser-and-local-development-authentication.md](../docs/adr/0008-browser-and-local-development-authentication.md)

Terraform for DocVault ([ADR-0006](../docs/adr/0006-terraform-for-iac.md)). Check the cost rules in [INFRASTRUCTURE.md](../docs/INFRASTRUCTURE.md) section 9 before adding any AWS resource.

## Layout

| Path | What it is |
| --- | --- |
| `bootstrap/` | One-time root that creates the S3 bucket holding Terraform state for every other root. Its own state is a local, git-ignored file |
| `modules/identity/` | Cognito user pool, one public app client for the single-page app, and the Hosted UI domain |
| `environments/dev/` | The shared development environment: only the Cognito pool used for local development ([ADR-0008](../docs/adr/0008-browser-and-local-development-authentication.md)) |

Production, staging, network, database, storage and compute roots come later (see [ROADMAP.md](../docs/ROADMAP.md) Phase 0). Staging must be destroyable with one command.

## What the dev Cognito pool is

- Self sign-up is off; only an Admin can create users (FR-AUTH-002). Cognito's built-in email sender delivers the invitation (free, limited to 50 emails a day; SES needs a domain, OQ-022).
- Sign-in is Authorization Code with PKCE through the Hosted UI. The app client is public (no secret) and allows only the redirect and sign-out URI `http://localhost:5173` by default. The frontend's `redirect_uri` must equal it exactly.
- MFA is optional in dev and uses authenticator-app (TOTP) codes only. SMS MFA is never enabled because it is billed per message. Production sets MFA to `ON` (FR-AUTH-003).
- Access and ID tokens last 30 minutes and the refresh token 24 hours, since tokens live only in browser memory.
- Deletion protection is on, so `terraform destroy` fails until the pool is explicitly unprotected. Recreating the pool changes its IDs and loses its users.
- No advanced security features and no SMS, so the cost stays at the free monthly-user allowance.

## Current state

No AWS resources exist. The dev Cognito pool, the Terraform state bucket and the `docvault-monthly` budget were deleted on 2026-12-18 when the project was stopped. The setup below recreates the state bucket and the dev pool (the bucket and the pool both have deletion safeguards, so removing them again means turning those off first: set `deletion_protection = "INACTIVE"` and apply, empty every version in the bucket, and set `prevent_destroy = false`).

## First-time setup

Needs Terraform 1.10 or newer and the AWS CLI signed in (`aws sso login --profile <profile>`, then `export AWS_PROFILE=<profile>`). Everything is in `ap-south-1`.

1. **State bucket** (once per AWS account):

   ```bash
   cd infra/bootstrap
   terraform init
   terraform apply
   ```

   Copy the `state_bucket` output. Optionally add a `terraform.tfvars` with `allowed_account_ids = ["<account-id>"]` so Terraform refuses to run against the wrong account.

2. **Dev Cognito pool:**

   ```bash
   cd ../environments/dev
   cp backend.hcl.example backend.hcl         # put the bucket name in it
   cp terraform.tfvars.example terraform.tfvars   # put the account ID in it
   terraform init -backend-config=backend.hcl
   terraform plan
   terraform apply
   ```

3. **Point local development at it:** copy `cognito_user_pool_id`, `cognito_app_client_id` and `cognito_hosted_ui_base_url` from `terraform output` into `.env` as `COGNITO_USER_POOL_ID`, `COGNITO_APP_CLIENT_ID` and `COGNITO_HOSTED_UI_URL`, then restart the backend and frontend (`docker compose up -d`). All three are public identifiers, not secrets. The frontend then shows a Sign in button that goes to the Hosted UI.

`backend.hcl` and `terraform.tfvars` are git-ignored. The lock file `.terraform.lock.hcl` is committed.

## Creating the first user

The API answers `401` for any Cognito user that has no row in its `users` table, so create the first Admin with the backend command, which creates (or links) the Cognito account and the row together:

```bash
docker compose run --rm backend python -m app.cli.create_admin you@example.com --name "Your Name"
```

It needs real AWS credentials (see [../backend/README.md](../backend/README.md)). Without putting them in `.env`, pass your SSO session for just this command (Git Bash):

```bash
eval "$(aws configure export-credentials --profile <profile> --format env-no-export | sed 's/^/export /')"
docker compose run --rm -e COGNITO_AWS_ACCESS_KEY_ID="$AWS_ACCESS_KEY_ID" -e COGNITO_AWS_SECRET_ACCESS_KEY="$AWS_SECRET_ACCESS_KEY" -e COGNITO_AWS_SESSION_TOKEN="$AWS_SESSION_TOKEN" \
  backend python -m app.cli.create_admin you@example.com --name "Your Name"
```

Cognito emails you a temporary password; sign in at `http://localhost:5173` with your email address and that password, and choose a new one. After that, invite everyone else with `POST /api/v1/admin/users`.

If the emailed password is rejected, set one directly (it is still temporary, and Cognito makes you change it at first sign-in): `aws cognito-idp admin-set-user-password --user-pool-id <pool-id> --username <email> --password '<temporary password>' --no-permanent`.

This flow was run end to end on 2026-12-18 against the real dev pool: create the Admin, sign in through the Hosted UI, `GET /me`.

## CI

The `terraform` job runs `terraform fmt -check` and `terraform validate` on every pull request. It has no AWS credentials; plan and apply are run by hand for now.
