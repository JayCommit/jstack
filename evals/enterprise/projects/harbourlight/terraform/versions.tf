terraform {
  required_version = "= 1.12.2"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.73.0"
    }
  }

  # Cloud Foundation supplies a private, versioned, encrypted state bucket.
  # Initialize with a reviewed backend config; never put credentials here.
  backend "s3" {
    use_lockfile = true
  }
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.account_id]
}
