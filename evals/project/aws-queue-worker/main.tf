terraform {
  required_version = "= 1.12.2"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 5.99.0"
    }
  }
}

variable "region" { type = string }
variable "prefix" { type = string }
variable "timeout" { type = number }
variable "visibility" { type = number }
variable "receive_count" { type = number }
variable "batch_size" { type = number }
variable "max_concurrency" { type = number }
variable "log_retention_days" { type = number }
variable "oldest_seconds" { type = number }
variable "dlq_threshold" { type = number }
variable "missing_data" { type = string }

provider "aws" {
  region = var.region
}

resource "aws_sqs_queue" "dlq" {
  name                      = "${var.prefix}-dlq"
  message_retention_seconds = 1209600
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "source" {
  name                       = "${var.prefix}-source"
  visibility_timeout_seconds = var.visibility
  sqs_managed_sse_enabled    = true
  redrive_policy             = jsonencode({ deadLetterTargetArn = aws_sqs_queue.dlq.arn, maxReceiveCount = var.receive_count })

  lifecycle {
    precondition {
      condition     = var.visibility >= 6 * var.timeout
      error_message = "SQS visibility must be at least six times the worker timeout."
    }
  }
}

resource "aws_sqs_queue_redrive_allow_policy" "source_only" {
  queue_url = aws_sqs_queue.dlq.id
  redrive_allow_policy = jsonencode({
    redrivePermission = "byQueue"
    sourceQueueArns   = [aws_sqs_queue.source.arn]
  })
}

resource "aws_cloudwatch_log_group" "worker" {
  name              = "/aws/lambda/${var.prefix}-worker"
  retention_in_days = var.log_retention_days
}

resource "aws_iam_role" "worker" {
  name = "${var.prefix}-worker"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "worker" {
  name = "queue-and-log-worker"
  role = aws_iam_role.worker.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow", Resource = aws_sqs_queue.source.arn
        Action = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
      },
      {
        Effect = "Allow", Resource = "${aws_cloudwatch_log_group.worker.arn}:*"
        Action = ["logs:CreateLogStream", "logs:PutLogEvents"]
      }
    ]
  })
}

resource "aws_lambda_function" "worker" {
  function_name                  = "${var.prefix}-worker"
  role                           = aws_iam_role.worker.arn
  filename                       = "${path.module}/worker.zip"
  source_code_hash               = filebase64sha256("${path.module}/worker.zip")
  runtime                        = "python3.12"
  handler                        = "handler.handler"
  timeout                        = var.timeout
  reserved_concurrent_executions = var.max_concurrency
  depends_on                     = [aws_iam_role_policy.worker, aws_cloudwatch_log_group.worker]
}

resource "aws_lambda_event_source_mapping" "source" {
  event_source_arn        = aws_sqs_queue.source.arn
  function_name           = aws_lambda_function.worker.arn
  batch_size              = var.batch_size
  function_response_types = ["ReportBatchItemFailures"]
  scaling_config {
    maximum_concurrency = var.max_concurrency
  }
  depends_on = [aws_iam_role_policy.worker, aws_sqs_queue_redrive_allow_policy.source_only]
}

resource "aws_cloudwatch_metric_alarm" "dlq" {
  alarm_name          = "${var.prefix}-dlq-visible"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 1
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  statistic           = "Maximum"
  period              = 60
  threshold           = var.dlq_threshold
  treat_missing_data  = var.missing_data
  dimensions          = { QueueName = aws_sqs_queue.dlq.name }
}

resource "aws_cloudwatch_metric_alarm" "age" {
  alarm_name          = "${var.prefix}-backlog-age"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 2
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateAgeOfOldestMessage"
  statistic           = "Maximum"
  period              = 60
  threshold           = var.oldest_seconds
  treat_missing_data  = var.missing_data
  dimensions          = { QueueName = aws_sqs_queue.source.name }
}

output "queue_url" { value = aws_sqs_queue.source.url }
output "worker_name" { value = aws_lambda_function.worker.function_name }
