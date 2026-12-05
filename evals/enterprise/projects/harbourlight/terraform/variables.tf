variable "aws_region" {
  description = "Single approved workload Region. This design is not regional DR."
  type        = string
  default     = "eu-west-2"
  validation {
    condition     = var.aws_region == "eu-west-2"
    error_message = "This HLD is approved only for eu-west-2."
  }
}

variable "account_id" {
  description = "Approved isolated staging account ID; also pins provider allowed_account_ids."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "Set the 12-digit isolated staging account ID."
  }
}

variable "name_prefix" {
  description = "Short lowercase workload prefix used in names and tags."
  type        = string
  default     = "harbourlight-staging"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,24}$", var.name_prefix))
    error_message = "Use 3-25 lowercase letters, numbers, and hyphens, starting with a letter."
  }
}

variable "bucket_name" {
  description = "Globally unique, lowercase S3 bucket name for this isolated environment."
  type        = string
  validation {
    condition     = length(var.bucket_name) >= 3 && length(var.bucket_name) <= 63 && can(regex("^[a-z0-9][a-z0-9.-]+[a-z0-9]$", var.bucket_name)) && !can(regex("\\.\\.", var.bucket_name))
    error_message = "Set a globally unique valid S3 bucket name; don't use the example placeholder."
  }
}

variable "vpc_id" {
  description = "Existing London VPC ID supplied by Cloud Foundation; never created or replaced here."
  type        = string
  validation {
    condition     = can(regex("^vpc-[0-9a-f]{8,17}$", var.vpc_id))
    error_message = "Set the existing VPC ID."
  }
}

variable "private_subnet_ids" {
  description = "Exactly two Cloud-Foundation-approved private subnets, in distinct AZs."
  type        = list(string)
  validation {
    condition     = length(var.private_subnet_ids) == 2 && length(distinct(var.private_subnet_ids)) == 2 && alltrue([for id in var.private_subnet_ids : can(regex("^subnet-[0-9a-f]{8,17}$", id))])
    error_message = "Provide two distinct approved private subnet IDs. Confirm their AZs before deployment."
  }
}

variable "private_route_table_ids" {
  description = "Exactly two approved private route tables; used only for a workload-owned S3 gateway endpoint."
  type        = list(string)
  validation {
    condition     = length(var.private_route_table_ids) == 2 && length(distinct(var.private_route_table_ids)) == 2 && alltrue([for id in var.private_route_table_ids : can(regex("^rtb-[0-9a-f]{8,17}$", id))])
    error_message = "Provide two distinct approved private route-table IDs."
  }
}

variable "create_workload_endpoints" {
  description = "Create private interface and S3 gateway endpoints only after Cloud Foundation approves the scoped endpoint and route-table change."
  type        = bool
  default     = false
}

variable "endpoint_change_approval" {
  description = "Cloud Foundation change/approval reference required when creating workload-owned endpoints. Not a secret."
  type        = string
  default     = ""
}

variable "shared_endpoint_review_reference" {
  description = "Cloud Foundation evidence reference for reviewed shared endpoint IDs, policies, DNS, SGs, and routes when reusing endpoints."
  type        = string
  default     = ""
}

variable "shared_endpoint_ids" {
  description = "Approved existing endpoint IDs keyed by service: ecr.api,ecr.dkr,s3,sqs,logs,bedrock-runtime,ssm,ssmmessages,ec2messages. No shared endpoint is modified."
  type        = map(string)
  default     = {}
}

variable "shared_endpoint_security_group_ids" {
  description = "Security groups on approved shared interface endpoints, to allow only worker/probe egress on TCP 443."
  type        = set(string)
  default     = []
}

variable "s3_prefix_list_id" {
  description = "Existing regional S3 managed prefix-list ID from Cloud Foundation when reusing the S3 gateway endpoint; ignored when creating one."
  type        = string
  default     = ""
}

variable "kms_recovery_admin_role_arn" {
  description = "Records/Cloud Foundation-approved recovery/key administrator role ARN. This role is external and is not created by this project."
  type        = string
  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/.+$", var.kms_recovery_admin_role_arn))
    error_message = "Provide the approved recovery administrator role ARN. No static credentials are accepted."
  }
}

variable "publisher_trusted_role_arn" {
  description = "Exact existing short-lived federated role allowed to assume the workload publisher role."
  type        = string
  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/.+$", var.publisher_trusted_role_arn))
    error_message = "Provide the approved federated publisher role ARN."
  }
}

variable "analyst_trusted_role_arn" {
  description = "Exact existing short-lived federated role allowed to assume the analyst report-reader role."
  type        = string
  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/.+$", var.analyst_trusted_role_arn))
    error_message = "Provide the approved federated analyst role ARN."
  }
}

variable "terraform_deployer_role_arn" {
  description = "Exact external Terraform deployment role. Allows it out of the bucket listing deny for HeadBucket metadata and SQS metadata readback; it has no role in the workload data plane."
  type        = string
  validation {
    condition     = can(regex("^arn:aws:iam::${var.account_id}:role/[^*?]+$", var.terraform_deployer_role_arn))
    error_message = "Set the exact approved Terraform deployment role ARN in the target account."
  }
}

variable "queue_recovery_role_arn" {
  description = "Exact external role governed by the queue owner for DLQ inspection and controlled redrive. Not created by this project."
  type        = string
  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/.+$", var.queue_recovery_role_arn))
    error_message = "Provide the approved queue recovery role ARN."
  }
}

variable "ci_oidc_provider_arn" {
  description = "Existing, approved CI OIDC provider ARN; CI publisher role is scoped to this provider and exact subject."
  type        = string
  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:oidc-provider/.+$", var.ci_oidc_provider_arn))
    error_message = "Provide the approved OIDC provider ARN."
  }
}

variable "ci_oidc_issuer_host" {
  description = "OIDC issuer host (without scheme), used as the OIDC claim-key prefix."
  type        = string
  validation {
    condition     = can(regex("^[a-zA-Z0-9.-]+$", var.ci_oidc_issuer_host))
    error_message = "Set the exact OIDC issuer host without https://."
  }
}

variable "ci_oidc_audience" {
  description = "Exact expected OIDC audience, commonly sts.amazonaws.com."
  type        = string
  default     = "sts.amazonaws.com"
}

variable "ci_oidc_subject" {
  description = "Exact immutable CI repository/ref or protected-environment subject allowed to publish image artifacts."
  type        = string
  validation {
    condition     = length(var.ci_oidc_subject) > 5 && !strcontains(var.ci_oidc_subject, "REPLACE") && !strcontains(var.ci_oidc_subject, "*") && !strcontains(var.ci_oidc_subject, "?")
    error_message = "Set the exact protected CI OIDC subject; do not use a wildcard."
  }
}

variable "probe_ami_id" {
  description = "Owner-approved, pre-baked, patched Linux AMI with SSM Agent and the pinned publisher runtime already installed; no bootstrap."
  type        = string
  validation {
    condition     = can(regex("^ami-[0-9a-f]{8,17}$", var.probe_ami_id))
    error_message = "Supply the approved pre-baked AMI ID."
  }
}

variable "probe_instance_type" {
  description = "Small approved support-probe instance type; verify regional availability and budget."
  type        = string
  default     = "t3.micro"
}

variable "deploy_worker" {
  description = "Phase 2 only: create the ECS task definition/service after the image is built, tested, scanned, pushed, and digest-pinned."
  type        = bool
  default     = false
}

variable "worker_image_digest" {
  description = "Exact sha256 digest of the approved image already pushed into this ECR repo. Required only when deploy_worker=true."
  type        = string
  default     = ""
  validation {
    condition     = var.worker_image_digest == "" || can(regex("^sha256:[0-9a-f]{64}$", var.worker_image_digest))
    error_message = "Use a complete immutable sha256 digest, not a tag."
  }
}

variable "approved_bedrock_model_id" {
  description = "Exact eu-west-2 foundation-model ARN approved for Converse; inference profiles/cross-Region IDs are intentionally rejected. Leave blank until Model Owner confirms residency, quota and cost."
  type        = string
  default     = ""
  validation {
    condition     = var.approved_bedrock_model_id == "" || can(regex("^arn:aws:bedrock:eu-west-2::foundation-model/[A-Za-z0-9._:-]+$", var.approved_bedrock_model_id))
    error_message = "Provide only the exact eu-west-2 foundation-model ARN; do not use an inference profile or cross-Region ID."
  }
}

variable "confirmed_model_concurrency" {
  description = "Model Owner-confirmed concurrent invocation quota for this exact model in eu-west-2; at least 20 is required to deploy."
  type        = number
  default     = 0
  validation {
    condition     = var.confirmed_model_concurrency >= 0
    error_message = "Concurrency quota cannot be negative."
  }
}

variable "on_call_owner" {
  description = "Named staging on-call owner shown in alarm descriptions; set before enablement."
  type        = string
  default     = "UNASSIGNED"
}

variable "on_call_escalation" {
  description = "Staging escalation route/reference shown in alarm descriptions; set before enablement."
  type        = string
  default     = "UNASSIGNED"
}

variable "alarm_sns_topic_arn" {
  description = "Approved staging alarm-routing topic ARN. Required before enabling the worker; no notification destination is created here."
  type        = string
  default     = ""
  validation {
    condition     = var.alarm_sns_topic_arn == "" || can(regex("^arn:aws:sns:eu-west-2:[0-9]{12}:[A-Za-z0-9_-]+$", var.alarm_sns_topic_arn))
    error_message = "Use an approved SNS topic ARN in eu-west-2."
  }
}

variable "model_throttle_alarm_min_events" {
  description = "Provisional model-throttle event count in a 5-minute window; Model Owner must confirm the operational threshold before enablement."
  type        = number
  default     = 3
  validation {
    condition     = var.model_throttle_alarm_min_events >= 1
    error_message = "Throttle threshold must be at least one event."
  }
}
