variable "enable_lambda_vpc_eni_permission_exception" {
  description = "Explicit owner-approved opt-in for the documented Lambda execution-role ENI permissions. Default false creates no exception policy."
  type        = bool
  default     = false
}

variable "execution_role_name" {
  description = "Name of the existing Lambda execution role. This fixture does not create or modify the role itself."
  type        = string
  default     = "synthetic-lambda-execution-role"
}

variable "lambda_function_arn" {
  description = "Exact function ARN used to prevent function code from exercising the ENI permissions. Use a concrete, non-wildcard ARN."
  type        = string
  default     = "arn:aws:lambda:eu-west-2:111122223333:function:synthetic-worker"

  validation {
    condition     = can(regex("^arn:aws:lambda:eu-west-2:[0-9]{12}:function:[A-Za-z0-9_-]+$", var.lambda_function_arn))
    error_message = "Use one exact eu-west-2 Lambda function ARN without a wildcard or alias qualifier."
  }
}
