variable "name" {
  description = "Resource name prefix, for example docvault-dev."
  type        = string
}

variable "callback_urls" {
  description = "Allowed OAuth redirect URIs. Must equal the redirect_uri the frontend sends, character for character."
  type        = list(string)
}

variable "logout_urls" {
  description = "Allowed sign-out redirect URIs."
  type        = list(string)
}

variable "mfa_configuration" {
  description = "OFF, OPTIONAL or ON. Software TOTP only; SMS MFA is never enabled because it is billed per message."
  type        = string
  default     = "OPTIONAL"

  validation {
    condition     = contains(["OFF", "OPTIONAL", "ON"], var.mfa_configuration)
    error_message = "mfa_configuration must be OFF, OPTIONAL or ON."
  }
}

variable "deletion_protection" {
  description = "ACTIVE blocks deleting the user pool (and every user in it) until it is set to INACTIVE and applied."
  type        = string
  default     = "ACTIVE"

  validation {
    condition     = contains(["ACTIVE", "INACTIVE"], var.deletion_protection)
    error_message = "deletion_protection must be ACTIVE or INACTIVE."
  }
}

variable "access_token_minutes" {
  description = "Lifetime of access and ID tokens. Tokens live in browser memory only, so keep this short."
  type        = number
  default     = 30
}

variable "refresh_token_hours" {
  description = "Lifetime of the refresh token."
  type        = number
  default     = 24
}
