variable "bucket_name" {
  description = "Globally unique test bucket name. Use only a synthetic name in this fixture."
  type        = string
}

variable "writer_role_name" {
  description = "Name (not ARN) of the pre-existing workload IAM role receiving the inline policy."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9+=,.@_-]{1,64}$", var.writer_role_name))
    error_message = "writer_role_name must be a valid IAM role name without an IAM path."
  }
}

variable "writer_role_arn" {
  description = "Exact IAM role ARN used to scope the bucket's explicit denies."
  type        = string

  validation {
    condition = (
      can(regex("^arn:aws:iam::[0-9]{12}:role/.+$", var.writer_role_arn)) &&
      endswith(var.writer_role_arn, ":role/${var.writer_role_name}")
    )
    error_message = "writer_role_arn must be an AWS commercial IAM role ARN whose final role name exactly matches writer_role_name and has no path."
  }
}

variable "output_prefix" {
  description = "Single object-key prefix, without leading/trailing slashes."
  type        = string

  validation {
    condition = (
      length(var.output_prefix) > 0 &&
      !startswith(var.output_prefix, "/") &&
      !endswith(var.output_prefix, "/") &&
      !strcontains(var.output_prefix, "..")
    )
    error_message = "output_prefix must be a non-empty relative key prefix without leading/trailing slashes or '..'."
  }
}

variable "vpc_endpoint_id" {
  description = "Approved S3 gateway/interface endpoint ID for the writer path."
  type        = string

  validation {
    condition     = can(regex("^vpce-[0-9a-f]+$", var.vpc_endpoint_id))
    error_message = "vpc_endpoint_id must be a synthetic or approved vpce-* ID."
  }
}
