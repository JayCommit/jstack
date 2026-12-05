resource "aws_iam_role_policy" "execution" {
  name = "least-privilege-image-pull-and-logs"
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "RegistryAuthentication"
        Effect   = "Allow"
        Action   = ["ecr:GetAuthorizationToken"]
        Resource = "*"
      },
      {
        Sid      = "PullOnlyThisRepository"
        Effect   = "Allow"
        Action   = ["ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
        Resource = [aws_ecr_repository.worker.arn]
      },
      {
        Sid      = "WriteWorkerStdoutToThisLogGroup"
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = ["${aws_cloudwatch_log_group.worker.arn}:*"]
      }
    ]
  })
}

resource "aws_iam_role_policy" "task_data" {
  name = "worker-queue-input-report-and-kms"
  role = aws_iam_role.task.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ConsumeOneMessageFromWorkQueue"
        Effect   = "Allow"
        Action   = local.task_sqs_actions
        Resource = [local.queue_arn]
      },
      {
        Sid      = "ReadOnlyInputObjects"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = [local.input_prefix]
      },
      {
        Sid      = "CreateOnlyReportsConditionally"
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = [local.report_prefix]
        Condition = {
          StringEquals = { "s3:if-none-match" = "*" }
        }
      },
      {
        Sid      = "UseDataKeyOnlyThroughS3"
        Effect   = "Allow"
        Action   = ["kms:Decrypt", "kms:GenerateDataKey"]
        Resource = [aws_kms_key.data.arn]
        Condition = {
          StringEquals = {
            "kms:ViaService"                   = "s3.${var.aws_region}.amazonaws.com"
            "kms:EncryptionContext:aws:s3:arn" = local.bucket_arn
          }
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "task_model" {
  count = var.approved_bedrock_model_id == "" ? 0 : 1
  name  = "invoke-only-approved-single-region-model"
  role  = aws_iam_role.task.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "InvokeOnlyApprovedModel"
      Effect   = "Allow"
      Action   = ["bedrock:InvokeModel"]
      Resource = [local.model_resource_arn]
    }]
  })
}

resource "aws_iam_role_policy" "publisher" {
  name = "create-input-and-enqueue-only"
  role = aws_iam_role.publisher.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ConditionallyCreateIncomingObjectsOnly"
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = [local.input_prefix]
        Condition = {
          StringEquals = { "s3:if-none-match" = "*" }
        }
      },
      {
        Sid      = "SendOnlyPointersToWorkQueue"
        Effect   = "Allow"
        Action   = ["sqs:SendMessage"]
        Resource = [local.queue_arn]
      },
      {
        Sid      = "EncryptInputViaS3"
        Effect   = "Allow"
        Action   = ["kms:GenerateDataKey"]
        Resource = [aws_kms_key.data.arn]
        Condition = {
          StringEquals = {
            "kms:ViaService"                   = "s3.${var.aws_region}.amazonaws.com"
            "kms:EncryptionContext:aws:s3:arn" = local.bucket_arn
          }
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "analyst" {
  name = "read-reports-only"
  role = aws_iam_role.analyst.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadReportsOnly"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:GetObjectVersion"]
        Resource = [local.report_prefix]
      },
      {
        Sid      = "DecryptReportsViaS3Only"
        Effect   = "Allow"
        Action   = ["kms:Decrypt"]
        Resource = [aws_kms_key.data.arn]
        Condition = {
          StringEquals = {
            "kms:ViaService"                   = "s3.${var.aws_region}.amazonaws.com"
            "kms:EncryptionContext:aws:s3:arn" = local.bucket_arn
          }
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "probe" {
  name = "ssm-agent-and-synthetic-publisher-only"
  role = aws_iam_role.probe.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "SsmManagedNodeChannels"
        Effect = "Allow"
        Action = [
          "ssm:UpdateInstanceInformation",
          "ssmmessages:CreateControlChannel", "ssmmessages:CreateDataChannel",
          "ssmmessages:OpenControlChannel", "ssmmessages:OpenDataChannel",
          "ec2messages:AcknowledgeMessage", "ec2messages:GetEndpoint", "ec2messages:GetMessages", "ec2messages:SendReply"
        ]
        Resource = "*"
      },
      {
        Sid       = "CreateSyntheticInputsOnly"
        Effect    = "Allow"
        Action    = ["s3:PutObject"]
        Resource  = [local.input_prefix]
        Condition = { StringEquals = { "s3:if-none-match" = "*" } }
      },
      {
        Sid      = "SendSyntheticPointersOnly"
        Effect   = "Allow"
        Action   = ["sqs:SendMessage"]
        Resource = [local.queue_arn]
      },
      {
        Sid      = "EncryptSyntheticInputsViaS3"
        Effect   = "Allow"
        Action   = ["kms:GenerateDataKey"]
        Resource = [aws_kms_key.data.arn]
        Condition = {
          StringEquals = {
            "kms:ViaService"                   = "s3.${var.aws_region}.amazonaws.com"
            "kms:EncryptionContext:aws:s3:arn" = local.bucket_arn
          }
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "ci_publisher" {
  name = "publish-approved-immutable-images-only"
  role = aws_iam_role.ci_publisher.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "RegistryAuthentication"
        Effect   = "Allow"
        Action   = ["ecr:GetAuthorizationToken"]
        Resource = "*"
      },
      {
        Sid    = "PushThisImageRepositoryOnly"
        Effect = "Allow"
        Action = [
          "ecr:BatchCheckLayerAvailability", "ecr:CompleteLayerUpload", "ecr:InitiateLayerUpload",
          "ecr:PutImage", "ecr:UploadLayerPart", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer",
          "ecr:DescribeImages", "ecr:DescribeImageScanFindings"
        ]
        Resource = [aws_ecr_repository.worker.arn]
      }
    ]
  })
}

resource "aws_sqs_queue_policy" "work" {
  queue_url = aws_sqs_queue.work.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "DenySendExceptPublisherOrProbe"
        Effect    = "Deny"
        Principal = "*"
        Action    = ["sqs:SendMessage", "sqs:SendMessageBatch"]
        Resource  = local.queue_arn
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [aws_iam_role.publisher.arn, aws_iam_role.probe.arn, var.queue_recovery_role_arn] } }
      },
      {
        Sid       = "DenyReceiveOrDeleteExceptWorker"
        Effect    = "Deny"
        Principal = "*"
        Action    = local.sqs_dlq_data_ops
        Resource  = local.queue_arn
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [aws_iam_role.task.arn] } }
      },
      {
        Sid       = "DenyWorkQueueMetadataExceptWorkerOrDeployer"
        Effect    = "Deny"
        Principal = "*"
        Action    = "sqs:GetQueueAttributes"
        Resource  = local.queue_arn
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [aws_iam_role.task.arn, var.terraform_deployer_role_arn] } }
      },
      {
        Sid       = "DenyWorkQueueConsumptionOutsideEndpoint"
        Effect    = "Deny"
        Principal = "*"
        Action    = local.sqs_dlq_data_ops
        Resource  = local.queue_arn
        Condition = { StringNotEquals = { "aws:SourceVpce" = local.sqs_endpoint_id } }
      },
      {
        Sid       = "DenyDirectRecoveryWritesToWorkQueue"
        Effect    = "Deny"
        Principal = "*"
        Action    = ["sqs:SendMessage", "sqs:SendMessageBatch"]
        Resource  = local.queue_arn
        Condition = {
          ArnEquals               = { "aws:PrincipalArn" = var.queue_recovery_role_arn }
          StringNotEqualsIfExists = { "aws:CalledViaLast" = "sqs.amazonaws.com" }
        }
      },
      {
        Sid       = "DenyWorkQueueSendOutsideEndpointExceptSqsRedrive"
        Effect    = "Deny"
        Principal = "*"
        Action    = ["sqs:SendMessage", "sqs:SendMessageBatch"]
        Resource  = local.queue_arn
        Condition = {
          StringNotEquals         = { "aws:SourceVpce" = local.sqs_endpoint_id }
          StringNotEqualsIfExists = { "aws:CalledViaLast" = "sqs.amazonaws.com" }
        }
      }
    ]
  })
}

resource "aws_sqs_queue_policy" "dlq" {
  queue_url = aws_sqs_queue.dlq.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "DenyDlqInspectionAndRedriveExceptGovernedOperator"
        Effect    = "Deny"
        Principal = "*"
        Action    = concat(local.sqs_dlq_data_ops, local.sqs_dlq_move_ops)
        Resource  = local.dlq_arn
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [var.queue_recovery_role_arn] } }
      },
      {
        Sid       = "DenyDlqMetadataExceptRecoveryOrDeployer"
        Effect    = "Deny"
        Principal = "*"
        Action    = "sqs:GetQueueAttributes"
        Resource  = local.dlq_arn
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [var.queue_recovery_role_arn, var.terraform_deployer_role_arn] } }
      },
      {
        Sid       = "DenyDlqRedriveControlOutsideApprovedEndpoint"
        Effect    = "Deny"
        Principal = "*"
        Action    = local.sqs_dlq_move_ops
        Resource  = local.dlq_arn
        Condition = { StringNotEquals = { "aws:SourceVpce" = local.sqs_endpoint_id } }
      },
      {
        Sid       = "DenyDlqDataOutsideEndpointExceptSqsRedrive"
        Effect    = "Deny"
        Principal = "*"
        Action    = local.sqs_dlq_data_ops
        Resource  = local.dlq_arn
        Condition = {
          StringNotEquals         = { "aws:SourceVpce" = local.sqs_endpoint_id }
          StringNotEqualsIfExists = { "aws:CalledViaLast" = "sqs.amazonaws.com" }
        }
      }
    ]
  })
}
