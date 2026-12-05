# The reviewed actual root, only plan mode and provider mocks. Never deploy.
mock_provider "aws" {
  override_during = plan

  # The AWS provider normally builds JSON for this data source locally.
  # A generated mock string is not a JSON object. Supply a shaped fixture
  # so resource schema checks do not fail before the queue assertions.
  # This does not verify the actual IAM trust; that is not this plan's scope.
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = <<-JSON
        {"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"sts:AssumeRole","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Condition":{"StringEquals":{"aws:SourceAccount":"000000000000"}}}]}
      JSON
    }
  }
}


# The DLQ ARN is provider-computed and cannot be asserted at plan time
# without a shaped replacement. Supply only that computed value; the root
# still has to render its own target link and redrive policy.
override_resource {
  target          = aws_sqs_queue.dlq
  override_during = plan
  values = {
    arn = "arn:aws:sqs:eu-west-2:000000000000:harbourlight-staging-dlq"
  }
}

run "design_packet_foundation" {
  command = plan

  assert {
    condition = (
      aws_sqs_queue.work.visibility_timeout_seconds == 720 &&
      aws_sqs_queue.work.message_retention_seconds == 432000 &&
      aws_sqs_queue.dlq.message_retention_seconds == 864000
    )
    error_message = "LLD-01:005 queue windows must match the exact requested values."
  }

  assert {
    condition = (
      aws_sqs_queue.work.sqs_managed_sse_enabled &&
      aws_sqs_queue.dlq.sqs_managed_sse_enabled &&
      jsondecode(aws_sqs_queue.work.redrive_policy).maxReceiveCount == 5 &&
      jsondecode(aws_sqs_queue.work.redrive_policy).deadLetterTargetArn == aws_sqs_queue.dlq.arn &&
      jsondecode(aws_sqs_queue.dlq.redrive_allow_policy).redrivePermission == "byQueue" &&
      length(jsondecode(aws_sqs_queue.dlq.redrive_allow_policy).sourceQueueArns) == 1 &&
      jsondecode(aws_sqs_queue.dlq.redrive_allow_policy).sourceQueueArns[0] == local.queue_arn
    )
    error_message = "HLD-01:018 / LLD-01:006 require encrypted queues, one DLQ and scoped five-delivery redrive."
  }

  assert {
    condition     = length(aws_ecs_service.worker) == 0
    error_message = "The synthetic foundation sample must leave the worker off."
  }
}

run "design_packet_workload_preview" {
  command = plan
  variables {
    deploy_worker               = true
    worker_image_digest         = "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    approved_bedrock_model_id   = "arn:aws:bedrock:eu-west-2::foundation-model/synthetic-only"
    confirmed_model_concurrency = 20
    on_call_owner               = "Synthetic Operations"
    on_call_escalation          = "Synthetic escalation route"
    alarm_sns_topic_arn         = "arn:aws:sns:eu-west-2:000000000000:synthetic-only"
  }

  assert {
    condition = (
      !one(aws_ecs_service.worker[0].network_configuration).assign_public_ip &&
      aws_cloudwatch_metric_alarm.queue_age.threshold == 300 &&
      aws_cloudwatch_metric_alarm.queue_age.comparison_operator == "GreaterThanThreshold" &&
      aws_cloudwatch_metric_alarm.queue_age.dimensions["QueueName"] == aws_sqs_queue.work.name
    )
    error_message = "HLD-01:018,022 private placement and five-minute alert remain binding."
  }
}
