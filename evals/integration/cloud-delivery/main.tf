terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "sandbox_account_id" {
  type = string
}

provider "aws" {
  region              = "eu-west-2"
  allowed_account_ids = [var.sandbox_account_id]
}

resource "aws_sqs_queue" "orders" {
  name                      = "jstack-qualification-orders"
  message_retention_seconds = 3600
}
