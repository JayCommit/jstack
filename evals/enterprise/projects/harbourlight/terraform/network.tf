resource "aws_security_group" "worker" {
  name        = local.worker_sg_name
  description = "Egress only to approved Harbourlight private service endpoints and regional S3 prefix list."
  vpc_id      = var.vpc_id
  tags        = merge(local.common_tags, { Name = local.worker_sg_name })

  # No ingress rules. Egress is declared as separate SG-to-SG/prefix-list rules below.
  revoke_rules_on_delete = true
}

resource "aws_security_group" "probe" {
  name                   = local.probe_sg_name
  description            = "No ingress; support probe may reach approved service endpoints and S3 only."
  vpc_id                 = var.vpc_id
  tags                   = merge(local.common_tags, { Name = local.probe_sg_name })
  revoke_rules_on_delete = true
}

resource "aws_security_group" "endpoints" {
  count                  = var.create_workload_endpoints ? 1 : 0
  name                   = local.endpoint_sg_name
  description            = "Harbourlight interface endpoint ingress on TLS from worker and support probe only."
  vpc_id                 = var.vpc_id
  tags                   = merge(local.common_tags, { Name = local.endpoint_sg_name })
  revoke_rules_on_delete = true
}

resource "aws_vpc_security_group_ingress_rule" "endpoints_from_worker" {
  count                        = var.create_workload_endpoints ? 1 : 0
  security_group_id            = aws_security_group.endpoints[0].id
  referenced_security_group_id = aws_security_group.worker.id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
  description                  = "TLS from the ECS worker only."
}

resource "aws_vpc_security_group_ingress_rule" "endpoints_from_probe" {
  count                        = var.create_workload_endpoints ? 1 : 0
  security_group_id            = aws_security_group.endpoints[0].id
  referenced_security_group_id = aws_security_group.probe.id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
  description                  = "TLS from the SSM-managed synthetic-publish probe only."
}

resource "aws_vpc_security_group_egress_rule" "worker_to_endpoints" {
  for_each                     = local.endpoint_sg_ids
  security_group_id            = aws_security_group.worker.id
  referenced_security_group_id = each.value
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
  description                  = "TLS to approved service endpoints only."
}

resource "aws_vpc_security_group_egress_rule" "probe_to_endpoints" {
  for_each                     = local.endpoint_sg_ids
  security_group_id            = aws_security_group.probe.id
  referenced_security_group_id = each.value
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
  description                  = "TLS to approved service endpoints only."
}

resource "aws_vpc_security_group_egress_rule" "worker_to_s3" {
  for_each          = local.s3_egress_prefix_lists
  security_group_id = aws_security_group.worker.id
  prefix_list_id    = each.value
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  description       = "TLS to the regional S3 gateway endpoint prefix list only."
}

resource "aws_vpc_security_group_egress_rule" "probe_to_s3" {
  for_each          = local.s3_egress_prefix_lists
  security_group_id = aws_security_group.probe.id
  prefix_list_id    = each.value
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  description       = "TLS to the regional S3 gateway endpoint prefix list only."
}

locals {
  ecr_layer_bucket_arn = "arn:aws:s3:::prod-${var.aws_region}-starport-layer-bucket/*"

  endpoint_policies = {
    "ecr.api" = jsonencode({
      Version = "2012-10-17"
      Statement = [
        {
          Effect    = "Allow"
          Principal = "*"
          Action    = ["ecr:GetAuthorizationToken"]
          Resource  = "*"
          Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.execution.arn] } }
        },
        {
          Effect    = "Allow"
          Principal = "*"
          Action    = ["ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
          Resource  = [aws_ecr_repository.worker.arn]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.execution.arn] } }
        }
      ]
    })
    "ecr.dkr" = jsonencode({
      Version = "2012-10-17"
      Statement = [
        {
          Effect    = "Allow"
          Principal = "*"
          Action    = ["ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
          Resource  = [aws_ecr_repository.worker.arn]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.execution.arn] } }
        }
      ]
    })
    "s3" = jsonencode({
      Version = "2012-10-17"
      Statement = [
        {
          Sid       = "RuntimeImageLayers"
          Effect    = "Allow"
          Principal = "*"
          Action    = ["s3:GetObject"]
          Resource  = [local.ecr_layer_bucket_arn]
        },
        {
          Sid       = "PublisherAndProbeInputCreate"
          Effect    = "Allow"
          Principal = "*"
          Action    = ["s3:PutObject"]
          Resource  = [local.input_prefix]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.publisher.arn, aws_iam_role.probe.arn] } }
        },
        {
          Sid       = "WorkerInputRead"
          Effect    = "Allow"
          Principal = "*"
          Action    = ["s3:GetObject"]
          Resource  = [local.input_prefix]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.task.arn] } }
        },
        {
          Sid       = "WorkerReportCreate"
          Effect    = "Allow"
          Principal = "*"
          Action    = ["s3:PutObject"]
          Resource  = [local.report_prefix]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.task.arn] } }
        },
        {
          Sid       = "AnalystReportRead"
          Effect    = "Allow"
          Principal = "*"
          Action    = ["s3:GetObject", "s3:GetObjectVersion"]
          Resource  = [local.report_prefix]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.analyst.arn] } }
        },
        {
          Sid       = "GovernedRecoveryVersionInspection"
          Effect    = "Allow"
          Principal = "*"
          Action    = ["s3:GetObject", "s3:GetObjectVersion"]
          Resource  = [local.input_prefix, local.report_prefix]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [var.kms_recovery_admin_role_arn] } }
        },
        {
          Sid       = "GovernedRecoveryVersionListing"
          Effect    = "Allow"
          Principal = "*"
          Action    = ["s3:ListBucket", "s3:ListBucketVersions"]
          Resource  = [local.bucket_arn]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [var.kms_recovery_admin_role_arn] } }
        }
      ]
    })
    "sqs" = jsonencode({
      Version = "2012-10-17"
      Statement = [
        {
          Effect    = "Allow"
          Principal = "*"
          Action    = ["sqs:SendMessage"]
          Resource  = [local.queue_arn]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.publisher.arn, aws_iam_role.probe.arn] } }
        },
        {
          Effect    = "Allow"
          Principal = "*"
          Action    = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:ChangeMessageVisibility", "sqs:GetQueueAttributes"]
          Resource  = [local.queue_arn]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.task.arn] } }
        },
        {
          Effect    = "Allow"
          Principal = "*"
          Action    = ["sqs:SendMessage"]
          Resource  = [local.queue_arn]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [var.queue_recovery_role_arn] } }
        },
        {
          Effect    = "Allow"
          Principal = "*"
          Action    = concat(local.sqs_dlq_data_ops, local.sqs_dlq_move_ops, ["sqs:GetQueueAttributes"])
          Resource  = [local.dlq_arn]
          Condition = { ArnEquals = { "aws:PrincipalArn" = [var.queue_recovery_role_arn] } }
        }
      ]
    })
    "logs" = jsonencode({
      Version = "2012-10-17"
      Statement = [{
        Effect    = "Allow"
        Principal = "*"
        Action    = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource  = ["${aws_cloudwatch_log_group.worker.arn}:*"]
        Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.execution.arn] } }
      }]
    })
    "bedrock-runtime" = jsonencode({
      Version = "2012-10-17"
      Statement = [{
        Effect    = "Allow"
        Principal = "*"
        Action    = ["bedrock:InvokeModel"]
        Resource  = local.model_resource_arn == "" ? "arn:aws:bedrock:${var.aws_region}::foundation-model/not-enabled" : local.model_resource_arn
        Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.task.arn] } }
      }]
    })
    "ssm" = jsonencode({
      Version = "2012-10-17"
      Statement = [{
        Effect    = "Allow"
        Principal = "*"
        Action    = ["ssm:UpdateInstanceInformation"]
        Resource  = "*"
        Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.probe.arn] } }
      }]
    })
    "ssmmessages" = jsonencode({
      Version = "2012-10-17"
      Statement = [{
        Effect    = "Allow"
        Principal = "*"
        Action    = ["ssmmessages:CreateControlChannel", "ssmmessages:CreateDataChannel", "ssmmessages:OpenControlChannel", "ssmmessages:OpenDataChannel"]
        Resource  = "*"
        Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.probe.arn] } }
      }]
    })
    "ec2messages" = jsonencode({
      Version = "2012-10-17"
      Statement = [{
        Effect    = "Allow"
        Principal = "*"
        Action    = ["ec2messages:AcknowledgeMessage", "ec2messages:GetEndpoint", "ec2messages:GetMessages", "ec2messages:SendReply"]
        Resource  = "*"
        Condition = { ArnEquals = { "aws:PrincipalArn" = [aws_iam_role.probe.arn] } }
      }]
    })
  }
}

resource "aws_vpc_endpoint" "workload" {
  for_each = var.create_workload_endpoints ? local.endpoint_services : {}

  vpc_id              = var.vpc_id
  service_name        = each.value.service
  vpc_endpoint_type   = each.value.type
  private_dns_enabled = each.value.type == "Interface" ? true : null
  subnet_ids          = each.value.type == "Interface" ? var.private_subnet_ids : null
  route_table_ids     = each.value.type == "Gateway" ? var.private_route_table_ids : null
  security_group_ids  = each.value.type == "Interface" ? [aws_security_group.endpoints[0].id] : null
  policy              = local.endpoint_policies[each.key]
  tags                = merge(local.common_tags, { Name = "${var.name_prefix}-${replace(each.key, ".", "-")}" })

  lifecycle {
    precondition {
      condition     = !var.create_workload_endpoints || length(trimspace(var.endpoint_change_approval)) > 0
      error_message = "Creating workload-owned endpoints changes shared networking. Record Cloud Foundation approval before plan/apply."
    }
    precondition {
      condition     = each.key != "bedrock-runtime" || var.approved_bedrock_model_id != ""
      error_message = "The Bedrock endpoint policy is scoped to the exact approved single-Region foundation model; supply that model before creating endpoints."
    }
  }
}
