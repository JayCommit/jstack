resource "aws_kms_key" "data" {
  description             = "Harbourlight staging S3 at-rest key; recovery owner is an external approved role."
  deletion_window_in_days = 30
  enable_key_rotation     = true
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AccountKeyAdministration"
        Effect    = "Allow"
        Principal = { AWS = "arn:aws:iam::${var.account_id}:root" }
        Action    = "kms:*"
        Resource  = "*"
      },
      {
        Sid       = "NamedRecoveryAdministrator"
        Effect    = "Allow"
        Principal = { AWS = var.kms_recovery_admin_role_arn }
        Action = [
          "kms:CancelKeyDeletion", "kms:DescribeKey", "kms:DisableKey", "kms:EnableKey",
          "kms:GetKeyPolicy", "kms:GetKeyRotationStatus", "kms:ListResourceTags",
          "kms:PutKeyPolicy", "kms:ScheduleKeyDeletion", "kms:TagResource", "kms:UntagResource"
        ]
        Resource = "*"
      }
    ]
  })
  tags = local.common_tags

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_kms_alias" "data" {
  name          = "alias/${var.name_prefix}-data"
  target_key_id = aws_kms_key.data.key_id
}

resource "aws_s3_bucket" "data" {
  bucket        = var.bucket_name
  force_destroy = false
  tags          = local.common_tags

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_public_access_block" "data" {
  bucket                  = aws_s3_bucket.data.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "data" {
  bucket = aws_s3_bucket.data.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_versioning" "data" {
  bucket = aws_s3_bucket.data.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.data.arn
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_policy" "data" {
  bucket = aws_s3_bucket.data.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource  = [local.bucket_arn, "${local.bucket_arn}/*"]
        Condition = { Bool = { "aws:SecureTransport" = "false" } }
      },
      {
        Sid       = "DenyOutsideApprovedS3Endpoint"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource  = ["${local.bucket_arn}/*"]
        Condition = { StringNotEquals = { "aws:SourceVpce" = local.s3_endpoint_id } }
      },
      {
        Sid       = "DenyUnconditionalInputCreates"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:PutObject"
        Resource  = [local.input_prefix]
        Condition = { StringNotEquals = { "s3:if-none-match" = "*" } }
      },
      {
        Sid       = "DenyUnconditionalReportCreates"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:PutObject"
        Resource  = [local.report_prefix]
        Condition = { StringNotEquals = { "s3:if-none-match" = "*" } }
      },
      {
        Sid       = "DenyInputReadExceptWorkerAndRecovery"
        Effect    = "Deny"
        Principal = "*"
        Action    = ["s3:GetObject", "s3:GetObjectVersion"]
        Resource  = [local.input_prefix]
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [aws_iam_role.task.arn, var.kms_recovery_admin_role_arn] } }
      },
      {
        Sid       = "DenyReportReadExceptAnalystAndRecovery"
        Effect    = "Deny"
        Principal = "*"
        Action    = ["s3:GetObject", "s3:GetObjectVersion"]
        Resource  = [local.report_prefix]
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [aws_iam_role.analyst.arn, var.kms_recovery_admin_role_arn] } }
      },
      {
        Sid       = "DenyBucketListingExceptRecovery"
        Effect    = "Deny"
        Principal = "*"
        Action    = ["s3:ListBucket", "s3:ListBucketVersions"]
        Resource  = [local.bucket_arn]
        # Terraform's HeadBucket requires s3:ListBucket. Keep this metadata
        # exception to the approved deployer and recovery role; no object reads.
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [var.kms_recovery_admin_role_arn, var.terraform_deployer_role_arn] } }
      },
      {
        Sid       = "DenyAllObjectDeletionUntilSeparateRetentionApproval"
        Effect    = "Deny"
        Principal = "*"
        Action    = ["s3:DeleteObject", "s3:DeleteObjectVersion"]
        Resource  = ["${local.bucket_arn}/*"]
      },
      {
        Sid       = "DenyInputWritesExceptPublisherAndProbe"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:PutObject"
        Resource  = [local.input_prefix]
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [aws_iam_role.publisher.arn, aws_iam_role.probe.arn] } }
      },
      {
        Sid       = "DenyReportWritesExceptWorker"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:PutObject"
        Resource  = [local.report_prefix]
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = [aws_iam_role.task.arn] } }
      }
    ]
  })
}

resource "aws_sqs_queue" "dlq" {
  name                      = local.dlq_name
  message_retention_seconds = 864000 # LLD-01:005: 10 days, longer than the 5-day work queue.
  sqs_managed_sse_enabled   = true
  redrive_allow_policy = jsonencode({
    redrivePermission = "byQueue"
    sourceQueueArns   = [local.queue_arn]
  })
  tags = local.common_tags
}

resource "aws_sqs_queue" "work" {
  name                       = local.queue_name
  visibility_timeout_seconds = 720 # LLD-01:005: bounded attempt plus recovery margin.
  message_retention_seconds  = 432000
  receive_wait_time_seconds  = 20
  sqs_managed_sse_enabled    = true
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 5
  })
  tags = local.common_tags
}

resource "aws_ecr_repository" "worker" {
  name                 = local.repository_name
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false
  image_scanning_configuration {
    scan_on_push = true
  }
  encryption_configuration {
    encryption_type = "AES256"
  }
  tags = local.common_tags
}

resource "aws_ecr_lifecycle_policy" "worker" {
  repository = aws_ecr_repository.worker.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Retain the five most recently approved immutable releases."
      selection = {
        tagStatus     = "tagged"
        tagPrefixList = ["approved-"]
        countType     = "imageCountMoreThan"
        countNumber   = 5
      }
      action = { type = "expire" }
    }]
  })
}

resource "aws_cloudwatch_log_group" "worker" {
  name = local.log_group_name
  # No retention_in_days or lifecycle expiry: Records Management has not approved expiry.
  tags = local.common_tags
}

resource "aws_iam_role" "execution" {
  name               = "${var.name_prefix}-ecs-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_trust.json
  tags               = local.common_tags
}

resource "aws_iam_role" "task" {
  name               = "${var.name_prefix}-ecs-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_trust.json
  tags               = local.common_tags
}

resource "aws_iam_role" "publisher" {
  name = "${var.name_prefix}-publisher"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { AWS = var.publisher_trusted_role_arn }
      Action    = "sts:AssumeRole"
      Condition = { ArnEquals = { "aws:PrincipalArn" = var.publisher_trusted_role_arn } }
    }]
  })
  tags = local.common_tags
}

resource "aws_iam_role" "analyst" {
  name = "${var.name_prefix}-analyst"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { AWS = var.analyst_trusted_role_arn }
      Action    = "sts:AssumeRole"
      Condition = { ArnEquals = { "aws:PrincipalArn" = var.analyst_trusted_role_arn } }
    }]
  })
  tags = local.common_tags
}

resource "aws_iam_role" "probe" {
  name = "${var.name_prefix}-support-probe"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
  tags = local.common_tags
}

resource "aws_iam_role" "ci_publisher" {
  name = "${var.name_prefix}-ci-image-publisher"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = var.ci_oidc_provider_arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "${var.ci_oidc_issuer_host}:aud" = var.ci_oidc_audience
          "${var.ci_oidc_issuer_host}:sub" = var.ci_oidc_subject
        }
      }
    }]
  })
  tags = local.common_tags
}

data "aws_iam_policy_document" "ecs_tasks_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [var.account_id]
    }
    condition {
      test     = "ArnLike"
      variable = "aws:SourceArn"
      values   = ["arn:aws:ecs:${var.aws_region}:${var.account_id}:*"]
    }
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_instance_profile" "probe" {
  name = "${var.name_prefix}-support-probe"
  role = aws_iam_role.probe.name
  tags = local.common_tags
}
