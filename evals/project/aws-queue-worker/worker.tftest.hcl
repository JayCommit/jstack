mock_provider "aws" {
  mock_resource "aws_sqs_queue" {
    defaults = { arn = "arn:aws:sqs:eu-west-2:123456789012:mock-queue" }
  }
}

run "offline_policy_contract" {
  command = plan

  assert {
    condition     = aws_sqs_queue.source.sqs_managed_sse_enabled && aws_sqs_queue.dlq.sqs_managed_sse_enabled
    error_message = "Both queues require SQS-managed encryption."
  }
  assert {
    condition     = length(aws_lambda_event_source_mapping.source.function_response_types) == 1 && contains(aws_lambda_event_source_mapping.source.function_response_types, "ReportBatchItemFailures")
    error_message = "Only failed records should be retried."
  }
  assert {
    condition     = aws_lambda_function.worker.reserved_concurrent_executions == var.max_concurrency
    error_message = "Worker concurrency is not bounded to the selected value."
  }
  assert {
    condition     = aws_cloudwatch_metric_alarm.dlq.threshold == 1 && aws_cloudwatch_metric_alarm.age.treat_missing_data == "notBreaching"
    error_message = "Alarm thresholds do not meet the declared guardrails."
  }
}

run "unsafe_visibility_rejected" {
  command = plan
  variables {
    visibility = 1
  }
  expect_failures = [aws_sqs_queue.source]
}
