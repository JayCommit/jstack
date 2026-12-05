locals {
  object_arn = "${aws_s3_bucket.output.arn}/${var.output_prefix}/*"

  bucket_policy = {
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = { AWS = "*" }
        Action    = "s3:*"
        Resource  = [aws_s3_bucket.output.arn, "${aws_s3_bucket.output.arn}/*"]
        Condition = { Bool = { "aws:SecureTransport" = "false" } }
      },
      {
        Sid       = "DenyWriterOutsideApprovedEndpoint"
        Effect    = "Deny"
        Principal = { AWS = "*" }
        Action    = "s3:PutObject"
        Resource  = local.object_arn
        Condition = {
          ArnEquals       = { "aws:PrincipalArn" = var.writer_role_arn }
          StringNotEquals = { "aws:SourceVpce" = var.vpc_endpoint_id }
        }
      },
      {
        Sid       = "DenyUnconditionalObjectCreation"
        Effect    = "Deny"
        Principal = { AWS = "*" }
        Action    = "s3:PutObject"
        Resource  = local.object_arn
        Condition = {
          ArnEquals = { "aws:PrincipalArn" = var.writer_role_arn }
          Null      = { "s3:if-none-match" = "true" }
        }
      },
      {
        Sid       = "DenyNonCreateOnlyConditionalWrite"
        Effect    = "Deny"
        Principal = { AWS = "*" }
        Action    = "s3:PutObject"
        Resource  = local.object_arn
        Condition = {
          ArnEquals       = { "aws:PrincipalArn" = var.writer_role_arn }
          StringNotEquals = { "s3:if-none-match" = "*" }
        }
      },
      {
        Sid       = "DenyWriterListingBucket"
        Effect    = "Deny"
        Principal = { AWS = "*" }
        Action    = ["s3:ListBucket", "s3:ListBucketVersions"]
        Resource  = aws_s3_bucket.output.arn
        Condition = { ArnEquals = { "aws:PrincipalArn" = var.writer_role_arn } }
      },
      {
        Sid       = "DenyWriterReadingOrDeletingObjects"
        Effect    = "Deny"
        Principal = { AWS = "*" }
        Action    = ["s3:GetObject", "s3:GetObjectVersion", "s3:DeleteObject", "s3:DeleteObjectVersion"]
        Resource  = "${aws_s3_bucket.output.arn}/*"
        Condition = { ArnEquals = { "aws:PrincipalArn" = var.writer_role_arn } }
      },
      {
        Sid       = "DenyOtherPrincipalsFromWritingOutputPrefix"
        Effect    = "Deny"
        Principal = { AWS = "*" }
        Action    = "s3:PutObject"
        Resource  = local.object_arn
        Condition = { ArnNotEquals = { "aws:PrincipalArn" = var.writer_role_arn } }
      }
    ]
  }

  writer_policy = {
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ConditionalPutWithinOutputPrefix"
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = local.object_arn
        Condition = {
          Null = { "s3:if-none-match" = "false" }
        }
      }
    ]
  }
}

resource "aws_s3_bucket" "output" {
  bucket        = var.bucket_name
  force_destroy = false
}

resource "aws_s3_bucket_public_access_block" "output" {
  bucket                  = aws_s3_bucket.output.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "output" {
  bucket = aws_s3_bucket.output.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_versioning" "output" {
  bucket = aws_s3_bucket.output.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "output" {
  bucket = aws_s3_bucket.output.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_policy" "output" {
  bucket = aws_s3_bucket.output.id
  policy = jsonencode(local.bucket_policy)
}

resource "aws_iam_role_policy" "writer" {
  name   = "${var.writer_role_name}-output-write-only"
  role   = var.writer_role_name
  policy = jsonencode(local.writer_policy)
}
