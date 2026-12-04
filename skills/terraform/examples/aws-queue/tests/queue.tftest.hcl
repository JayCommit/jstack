mock_provider "aws" {}

variables {
  aws_region     = "eu-west-2"
  aws_account_id = "123456789012"
  queue_name     = "orders-dev"
}

override_resource {
  target          = aws_sqs_queue.dead_letter
  override_during = plan
  values = {
    arn = "arn:aws:sqs:eu-west-2:123456789012:orders-dev-dlq"
  }
}

override_resource {
  target          = aws_sqs_queue.work
  override_during = plan
  values = {
    arn = "arn:aws:sqs:eu-west-2:123456789012:orders-dev"
  }
}

run "queue_settings" {
  command = plan

  assert {
    condition = (
      aws_sqs_queue.work.sqs_managed_sse_enabled &&
      aws_sqs_queue.dead_letter.sqs_managed_sse_enabled &&
      aws_sqs_queue.work.message_retention_seconds == 345600 &&
      aws_sqs_queue.dead_letter.message_retention_seconds == 1209600
    )
    error_message = "Both queues must use SQS managed encryption and their specified retention."
  }

  assert {
    condition = (
      jsondecode(aws_sqs_queue.work.redrive_policy).deadLetterTargetArn == aws_sqs_queue.dead_letter.arn &&
      jsondecode(aws_sqs_queue.work.redrive_policy).maxReceiveCount == 5 &&
      jsondecode(aws_sqs_queue_redrive_allow_policy.dead_letter.redrive_allow_policy).redrivePermission == "byQueue" &&
      jsondecode(aws_sqs_queue_redrive_allow_policy.dead_letter.redrive_allow_policy).sourceQueueArns == [aws_sqs_queue.work.arn]
    )
    error_message = "Only the work queue should use this dead-letter queue, after five receives."
  }
}

run "reject_fifo_name" {
  command = plan

  variables {
    queue_name = "orders.fifo"
  }

  expect_failures = [var.queue_name]
}

run "reject_empty_region" {
  command = plan

  variables {
    aws_region = ""
  }

  expect_failures = [var.aws_region]
}

run "reject_null_region" {
  command = plan

  variables {
    aws_region = null
  }

  expect_failures = [var.aws_region]
}
