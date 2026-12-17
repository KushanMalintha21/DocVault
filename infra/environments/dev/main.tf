# The shared development environment: only a Cognito user pool for local development (ADR-0008).
# Everything else runs locally in Docker Compose.

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = var.allowed_account_ids

  default_tags {
    tags = {
      project     = "docvault"
      environment = "dev"
      owner       = var.owner
      managed_by  = "terraform"
    }
  }
}

module "identity" {
  source = "../../modules/identity"

  name          = "docvault-dev"
  callback_urls = var.callback_urls
  logout_urls   = var.logout_urls

  # Optional for development so a sign-in does not need an authenticator app every time.
  # Production sets ON (SECURITY.md section 2).
  mfa_configuration   = "OPTIONAL"
  deletion_protection = "ACTIVE"
}
