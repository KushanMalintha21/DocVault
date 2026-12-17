terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # Partial configuration: the bucket name contains the account ID, so it is passed at init time.
  #   terraform init -backend-config=backend.hcl      (see backend.hcl.example)
  backend "s3" {}
}
