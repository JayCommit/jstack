resource "aws_ecs_cluster" "worker" {
  name = "${var.name_prefix}-cluster"
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
  tags = local.common_tags
}

resource "aws_instance" "probe" {
  ami                         = var.probe_ami_id
  instance_type               = var.probe_instance_type
  subnet_id                   = var.private_subnet_ids[0]
  vpc_security_group_ids      = [aws_security_group.probe.id]
  iam_instance_profile        = aws_iam_instance_profile.probe.name
  associate_public_ip_address = false
  monitoring                  = true
  ebs_optimized               = true

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
    instance_metadata_tags      = "disabled"
  }

  root_block_device {
    encrypted             = true
    volume_size           = 16
    volume_type           = "gp3"
    delete_on_termination = true
  }

  tags = merge(local.common_tags, { Name = "${var.name_prefix}-support-probe" })

  lifecycle {
    precondition {
      condition = var.create_workload_endpoints ? length(trimspace(var.endpoint_change_approval)) > 0 : (
        local.shared_endpoint_ids_complete && length(trimspace(var.shared_endpoint_review_reference)) > 0 &&
        length(var.shared_endpoint_security_group_ids) > 0 && var.s3_prefix_list_id != ""
      )
      error_message = "The private SSM/S3/SQS path must be approved or verified before creating the support probe."
    }
  }
}

resource "aws_ecs_task_definition" "worker" {
  count                    = var.deploy_worker ? 1 : 0
  family                   = "${var.name_prefix}-worker"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "512"
  memory                   = "1024"
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  tags                     = local.common_tags

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }

  container_definitions = jsonencode([
    {
      name                   = "worker"
      image                  = "${aws_ecr_repository.worker.repository_url}@${var.worker_image_digest}"
      essential              = true
      user                   = "10001:10001"
      readonlyRootFilesystem = true
      stopTimeout            = 120
      linuxParameters = {
        initProcessEnabled = true
        capabilities       = { drop = ["ALL"] }
      }
      environment = [
        { name = "AWS_REGION", value = var.aws_region },
        { name = "BUCKET_NAME", value = var.bucket_name },
        { name = "QUEUE_URL", value = aws_sqs_queue.work.url },
        { name = "MODEL_ID", value = var.approved_bedrock_model_id },
        { name = "MODEL_READ_TIMEOUT_SECONDS", value = "30" }
      ]
      # The worker exits after three failed SQS polls so ECS can replace it.
      # An inert /proc-exists check would report healthy without a working poll loop.
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.worker.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "worker"
          "mode"                  = "non-blocking"
          "max-buffer-size"       = "1m"
        }
      }
    }
  ])
}

resource "aws_ecs_service" "worker" {
  count           = var.deploy_worker ? 1 : 0
  name            = "${var.name_prefix}-worker"
  cluster         = aws_ecs_cluster.worker.id
  task_definition = aws_ecs_task_definition.worker[0].arn
  # Three steady tasks reserve one replacement slot while retaining two.
  # max=100 prevents rollout surge past the 20-task/model-concurrency ceiling.
  desired_count                      = 3
  launch_type                        = "FARGATE"
  platform_version                   = "1.4.0"
  enable_execute_command             = false
  deployment_minimum_healthy_percent = 66
  deployment_maximum_percent         = 100
  availability_zone_rebalancing      = "DISABLED"

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  network_configuration {
    subnets          = var.private_subnet_ids
    security_groups  = [aws_security_group.worker.id]
    assign_public_ip = false
  }

  tags = local.common_tags

  depends_on = [
    aws_iam_role_policy.execution,
    aws_iam_role_policy.task_data,
    aws_iam_role_policy.task_model,
    aws_s3_bucket_policy.data,
    aws_s3_bucket_versioning.data,
    aws_s3_bucket_server_side_encryption_configuration.data,
    aws_sqs_queue_policy.work,
    aws_vpc_security_group_egress_rule.worker_to_endpoints,
    aws_vpc_security_group_egress_rule.worker_to_s3,
  ]

  lifecycle {
    precondition {
      condition     = can(regex("^sha256:[0-9a-f]{64}$", var.worker_image_digest))
      error_message = "The service cannot start until an already-published image digest has been captured and pinned."
    }
    precondition {
      condition     = var.approved_bedrock_model_id != "" && var.confirmed_model_concurrency >= 20
      error_message = "Model Owner must approve the exact eu-west-2 model/API and confirm at least 20 concurrent invocations before task enablement."
    }
    precondition {
      condition     = length(trimspace(var.on_call_owner)) > 0 && trimspace(var.on_call_owner) != "UNASSIGNED" && length(trimspace(var.on_call_escalation)) > 0 && trimspace(var.on_call_escalation) != "UNASSIGNED" && can(regex("^arn:aws:sns:eu-west-2:[0-9]{12}:[A-Za-z0-9_-]+$", var.alarm_sns_topic_arn))
      error_message = "Name a staging on-call owner, escalation route, and approved SNS alarm topic before enablement."
    }
    precondition {
      condition = var.create_workload_endpoints ? length(trimspace(var.endpoint_change_approval)) > 0 : (
        local.shared_endpoint_ids_complete && length(trimspace(var.shared_endpoint_review_reference)) > 0 &&
        length(var.shared_endpoint_security_group_ids) > 0 && var.s3_prefix_list_id != ""
      )
      error_message = "Before enablement, Cloud Foundation must approve created endpoints or verify all shared endpoint IDs, security groups, policies, private DNS, routes, and the S3 prefix list."
    }
    # deploy_worker=false after enablement must not silently remove the service.
    # A separately approved retirement change must remove this guard explicitly.
    prevent_destroy = true
    ignore_changes  = [desired_count]
  }
}

resource "aws_appautoscaling_target" "worker" {
  count              = var.deploy_worker ? 1 : 0
  max_capacity       = 20
  min_capacity       = 3
  resource_id        = "service/${aws_ecs_cluster.worker.name}/${aws_ecs_service.worker[0].name}"
  scalable_dimension = "ecs:service:DesiredCount"
  service_namespace  = "ecs"
}

resource "aws_appautoscaling_policy" "worker_queue" {
  count              = var.deploy_worker ? 1 : 0
  name               = "${var.name_prefix}-visible-backlog"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.worker[0].resource_id
  scalable_dimension = aws_appautoscaling_target.worker[0].scalable_dimension
  service_namespace  = aws_appautoscaling_target.worker[0].service_namespace

  target_tracking_scaling_policy_configuration {
    target_value       = 5
    scale_in_cooldown  = 180
    scale_out_cooldown = 30
    customized_metric_specification {
      metric_name = "ApproximateNumberOfMessagesVisible"
      namespace   = "AWS/SQS"
      statistic   = "Average"
      unit        = "Count"
      dimensions {
        name  = "QueueName"
        value = aws_sqs_queue.work.name
      }
    }
  }
}
