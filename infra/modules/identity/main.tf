# Cognito user pool, one public app client for the single-page app, and the Hosted UI domain.
# Decisions: ADR-0003 (Cognito), ADR-0008 (PKCE, tokens in memory), SECURITY.md section 2.
# Cost: no advanced security features and no SMS, so it stays inside Cognito's free monthly-user allowance.

resource "random_id" "domain_suffix" {
  # The Hosted UI prefix must be unique in the Region. A random suffix keeps the account ID out of the hostname.
  byte_length = 4
}

resource "aws_cognito_user_pool" "this" {
  name = "${var.name}-users"

  deletion_protection      = var.deletion_protection
  mfa_configuration        = var.mfa_configuration
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]

  username_configuration {
    case_sensitive = false
  }

  # FR-AUTH-002: self sign-up is disabled; Admins create users and Cognito emails the invitation.
  admin_create_user_config {
    allow_admin_create_user_only = true

    invite_message_template {
      email_subject = "You have been invited to DocVault"
      # Users sign in with their email address. Cognito requires {username}, which for this pool is an
      # internal ID rather than the email, so the text must not tell people to type it.
      email_message = "You have been invited to DocVault. Sign in with your email address and the temporary password {####}. You will be asked to choose a new password. (Account ID: {username})"
      sms_message   = "DocVault account {username}, temporary password {####}"
    }
  }

  password_policy {
    minimum_length                   = 12
    require_lowercase                = true
    require_uppercase                = true
    require_numbers                  = true
    require_symbols                  = true
    temporary_password_validity_days = 7
  }

  # FR-AUTH-003: authenticator-app (TOTP) codes only.
  software_token_mfa_configuration {
    enabled = true
  }

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }

  # Cognito's built-in sender is free but limited to 50 emails a day. SES needs a domain (OQ-022).
  email_configuration {
    email_sending_account = "COGNITO_DEFAULT"
  }
}

resource "aws_cognito_user_pool_client" "web" {
  name         = "${var.name}-web"
  user_pool_id = aws_cognito_user_pool.this.id

  # Public client: a browser cannot keep a secret. PKCE protects the code exchange.
  generate_secret = false

  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid", "email", "profile"]
  supported_identity_providers         = ["COGNITO"]
  callback_urls                        = var.callback_urls
  logout_urls                          = var.logout_urls

  # The Hosted UI handles the password; the app never sends one. SRP is the standard Cognito sign-in.
  explicit_auth_flows = ["ALLOW_REFRESH_TOKEN_AUTH", "ALLOW_USER_SRP_AUTH"]

  prevent_user_existence_errors = "ENABLED"
  enable_token_revocation       = true

  access_token_validity  = var.access_token_minutes
  id_token_validity      = var.access_token_minutes
  refresh_token_validity = var.refresh_token_hours

  token_validity_units {
    access_token  = "minutes"
    id_token      = "minutes"
    refresh_token = "hours"
  }
}

resource "aws_cognito_user_pool_domain" "this" {
  domain       = "${var.name}-${random_id.domain_suffix.hex}"
  user_pool_id = aws_cognito_user_pool.this.id
}

data "aws_region" "current" {}
