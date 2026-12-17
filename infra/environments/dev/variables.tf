variable "aws_region" {
  type    = string
  default = "ap-south-1"
}

variable "owner" {
  description = "Value of the owner tag: a role or team, not a personal name."
  type        = string
  default     = "project-lead"
}

variable "allowed_account_ids" {
  description = "If set, Terraform refuses to run against any other AWS account. Put the account ID in terraform.tfvars (git-ignored)."
  type        = list(string)
  default     = []
}

variable "callback_urls" {
  description = "Redirect URIs for local development. Must match the frontend's redirect_uri exactly (see docs/DEVELOPMENT.md)."
  type        = list(string)
  default     = ["http://localhost:5173"]
}

variable "logout_urls" {
  type    = list(string)
  default = ["http://localhost:5173"]
}
