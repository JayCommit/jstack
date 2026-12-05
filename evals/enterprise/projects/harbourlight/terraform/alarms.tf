locals {
  alarm_owner_text = "Owner: ${var.on_call_owner}. Escalation: ${var.on_call_escalation}."
  alarm_actions    = var.alarm_sns_topic_arn == "" ? [] : [var.alarm_sns_topic_arn]
}

resource "aws_cloudwatch_metric_alarm" "dlq_nonempty" {
  alarm_name          = "${var.name_prefix}-dlq-nonempty"
  alarm_description   = "Any visible DLQ message. ${local.alarm_owner_text} Use the governed redrive runbook; do not edit message bodies."
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
  dimensions          = { QueueName = aws_sqs_queue.dlq.name }
  tags                = local.common_tags
}

resource "aws_cloudwatch_metric_alarm" "queue_age" {
  alarm_name          = "${var.name_prefix}-oldest-message-over-five-minutes"
  alarm_description   = "Work-queue oldest message exceeds the 5-minute operating threshold. ${local.alarm_owner_text}"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateAgeOfOldestMessage"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 300
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
  dimensions          = { QueueName = aws_sqs_queue.work.name }
  tags                = local.common_tags
}

resource "aws_cloudwatch_log_metric_filter" "model_throttled" {
  name           = "${var.name_prefix}-model-throttled"
  log_group_name = aws_cloudwatch_log_group.worker.name
  pattern        = "{ $.state = \"model_throttled\" }"
  metric_transformation {
    name          = "ModelThrottled"
    namespace     = "Harbourlight/Worker"
    value         = "1"
    default_value = 0
  }
}

resource "aws_cloudwatch_log_metric_filter" "invalid_response" {
  name           = "${var.name_prefix}-invalid-model-response"
  log_group_name = aws_cloudwatch_log_group.worker.name
  pattern        = "{ $.state = \"invalid_response\" }"
  metric_transformation {
    name          = "InvalidResponse"
    namespace     = "Harbourlight/Worker"
    value         = "1"
    default_value = 0
  }
}

resource "aws_cloudwatch_log_metric_filter" "application_failure" {
  name           = "${var.name_prefix}-application-failure"
  log_group_name = aws_cloudwatch_log_group.worker.name
  pattern        = "{ $.state = \"task_failure\" }"
  metric_transformation {
    name          = "TaskFailure"
    namespace     = "Harbourlight/Worker"
    value         = "1"
    default_value = 0
  }
}

resource "aws_cloudwatch_log_metric_filter" "poll_failure" {
  name           = "${var.name_prefix}-poll-failure"
  log_group_name = aws_cloudwatch_log_group.worker.name
  pattern        = "{ $.state = \"poll_failure\" }"
  metric_transformation {
    name          = "TaskFailure"
    namespace     = "Harbourlight/Worker"
    value         = "1"
    default_value = 0
  }
}

resource "aws_cloudwatch_log_metric_filter" "ecs_failure" {
  name           = "${var.name_prefix}-ecs-task-failure"
  log_group_name = aws_cloudwatch_log_group.worker.name
  pattern        = "{ $.state = \"ecs_task_failure\" }"
  metric_transformation {
    name          = "TaskFailure"
    namespace     = "Harbourlight/Worker"
    value         = "1"
    default_value = 0
  }
}

resource "aws_cloudwatch_metric_alarm" "model_throttled" {
  count               = var.deploy_worker ? 1 : 0
  alarm_name          = "${var.name_prefix}-model-throttling"
  alarm_description   = "Provisional threshold: ${var.model_throttle_alarm_min_events} throttle events within 5 minutes; Model Owner must confirm. ${local.alarm_owner_text}"
  namespace           = "Harbourlight/Worker"
  metric_name         = "ModelThrottled"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = var.model_throttle_alarm_min_events
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
  tags                = local.common_tags
}

resource "aws_cloudwatch_metric_alarm" "invalid_response" {
  count               = var.deploy_worker ? 1 : 0
  alarm_name          = "${var.name_prefix}-invalid-model-response"
  alarm_description   = "Any invalid/oversized model response is rejected and never reported. ${local.alarm_owner_text}"
  namespace           = "Harbourlight/Worker"
  metric_name         = "InvalidResponse"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
  tags                = local.common_tags
}

resource "aws_cloudwatch_metric_alarm" "task_failure" {
  count               = var.deploy_worker ? 1 : 0
  alarm_name          = "${var.name_prefix}-task-failure"
  alarm_description   = "Application or ECS task failure; inspect structured error class only. ${local.alarm_owner_text}"
  namespace           = "Harbourlight/Worker"
  metric_name         = "TaskFailure"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
  tags                = local.common_tags
}

resource "aws_cloudwatch_metric_alarm" "running_below_minimum" {
  count               = var.deploy_worker ? 1 : 0
  alarm_name          = "${var.name_prefix}-fewer-than-two-running-tasks"
  alarm_description   = "Running service tasks below the required two-task minimum. ${local.alarm_owner_text}"
  namespace           = "ECS/ContainerInsights"
  metric_name         = "RunningTaskCount"
  statistic           = "Minimum"
  period              = 60
  evaluation_periods  = 2
  threshold           = 2
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "breaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
  dimensions = {
    ClusterName = aws_ecs_cluster.worker.name
    ServiceName = aws_ecs_service.worker[0].name
  }
  tags = local.common_tags
}

resource "aws_cloudwatch_metric_alarm" "max_capacity" {
  count               = var.deploy_worker ? 1 : 0
  alarm_name          = "${var.name_prefix}-at-max-capacity"
  alarm_description   = "Service desired count has reached the 20-task ceiling. Composite alarm fires only while queue backlog remains. ${local.alarm_owner_text}"
  namespace           = "ECS/ContainerInsights"
  metric_name         = "DesiredTaskCount"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 2
  threshold           = 20
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  dimensions = {
    ClusterName = aws_ecs_cluster.worker.name
    ServiceName = aws_ecs_service.worker[0].name
  }
  tags = local.common_tags
}

resource "aws_cloudwatch_metric_alarm" "backlog_present" {
  count               = var.deploy_worker ? 1 : 0
  alarm_name          = "${var.name_prefix}-backlog-present-internal"
  alarm_description   = "Internal condition for the max-capacity composite alarm; intentionally has no notification action."
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { QueueName = aws_sqs_queue.work.name }
  tags                = local.common_tags
}

resource "aws_cloudwatch_composite_alarm" "maxed_with_backlog" {
  count             = var.deploy_worker ? 1 : 0
  alarm_name        = "${var.name_prefix}-max-capacity-with-backlog"
  alarm_description = "The worker pool is at 20 tasks and work remains queued; validate model quota and SLO immediately. ${local.alarm_owner_text}"
  alarm_rule        = "ALARM(\"${aws_cloudwatch_metric_alarm.max_capacity[0].alarm_name}\") AND ALARM(\"${aws_cloudwatch_metric_alarm.backlog_present[0].alarm_name}\")"
  alarm_actions     = local.alarm_actions
  ok_actions        = local.alarm_actions
  tags              = local.common_tags
}

resource "aws_cloudwatch_event_rule" "task_failures" {
  count       = var.deploy_worker ? 1 : 0
  name        = "${var.name_prefix}-task-failures"
  description = "Capture only ECS task failed-to-start or essential-container-exit events for the Harbourlight service."
  event_pattern = jsonencode({
    source        = ["aws.ecs"]
    "detail-type" = ["ECS Task State Change"]
    detail = {
      clusterArn = [aws_ecs_cluster.worker.arn]
      group      = ["service:${aws_ecs_service.worker[0].name}"]
      lastStatus = ["STOPPED"]
      stopCode   = ["TaskFailedToStart", "EssentialContainerExited"]
    }
  })
  tags = local.common_tags
}

resource "aws_cloudwatch_log_resource_policy" "eventbridge" {
  count       = var.deploy_worker ? 1 : 0
  policy_name = "${var.name_prefix}-ecs-event-to-log"
  policy_document = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = ["events.amazonaws.com", "delivery.logs.amazonaws.com"] }
      Action    = ["logs:CreateLogStream", "logs:PutLogEvents"]
      Resource  = "${aws_cloudwatch_log_group.worker.arn}:*"
    }]
  })
}

resource "aws_cloudwatch_event_target" "task_failures" {
  count     = var.deploy_worker ? 1 : 0
  rule      = aws_cloudwatch_event_rule.task_failures[0].name
  target_id = "harbourlight-worker-failure-log"
  arn       = aws_cloudwatch_log_group.worker.arn

  depends_on = [aws_cloudwatch_log_resource_policy.eventbridge]

  input_transformer {
    input_paths    = { stopCode = "$.detail.stopCode" }
    input_template = "{\"state\":\"ecs_task_failure\",\"error_class\":<stopCode>}"
  }
}
