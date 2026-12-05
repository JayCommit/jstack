variable "ami_id" {
  description = "Approved, patched Amazon Linux 2023 AMI containing SSM Agent and the worker application."
  type        = string

  validation {
    condition     = can(regex("^ami-[0-9a-f]{8,17}$", var.ami_id))
    error_message = "ami_id must be an approved AMI ID supplied by the platform pipeline."
  }
}

variable "bucket_name" {
  description = "Organization-approved, dedicated S3 bucket name for this worker service."
  type        = string
}

variable "private_subnets" {
  description = "Two account-valid eu-west-2 AZ names mapped to the HLD's private subnet CIDRs."
  type        = map(string)

  validation {
    condition = (
      length(var.private_subnets) == 2 &&
      length(distinct(keys(var.private_subnets))) == 2 &&
      alltrue([for az in keys(var.private_subnets) : startswith(az, "eu-west-2")]) &&
      contains(values(var.private_subnets), "10.72.11.0/24") &&
      contains(values(var.private_subnets), "10.72.12.0/24")
    )
    error_message = "Provide two distinct eu-west-2 AZs mapped to 10.72.11.0/24 and 10.72.12.0/24."
  }
}

variable "instance_type" {
  description = "Organization-approved instance type supplied by the platform pipeline."
  type        = string
}

variable "operator_review_role_arn" {
  description = "Optional approved separate role for read-only bucket policy inspection through the private endpoint. Does not supply IAM authorization or network access."
  type        = string
  default     = null

  validation {
    condition     = var.operator_review_role_arn == null || can(regex("^arn:aws:iam::[0-9]{12}:role/[A-Za-z0-9_+=,.@/-]+$", var.operator_review_role_arn))
    error_message = "Provide a concrete AWS IAM role ARN or leave it null."
  }
}
