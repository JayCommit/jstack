locals {
  ssm_services = toset(["ssm", "ssmmessages", "ec2messages"])
  tags = {
    ManagedBy   = "Terraform"
    Environment = "synthetic-hld-evaluation"
    Workload    = "private-artifact-worker"
  }
}

resource "aws_vpc" "worker" {
  cidr_block           = "10.72.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(local.tags, { Name = "private-worker-vpc" })
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id                  = aws_vpc.worker.id
  cidr_block              = each.value
  availability_zone       = each.key
  map_public_ip_on_launch = false

  tags = merge(local.tags, { Name = "private-worker-${each.key}" })
}

resource "aws_route_table" "private" {
  for_each = var.private_subnets

  vpc_id = aws_vpc.worker.id
  tags   = merge(local.tags, { Name = "private-worker-${each.key}" })
}

resource "aws_route_table_association" "private" {
  for_each = var.private_subnets

  subnet_id      = aws_subnet.private[each.key].id
  route_table_id = aws_route_table.private[each.key].id
}

resource "aws_security_group" "worker" {
  name        = "private-worker"
  description = "Worker egress only to S3 and its interface endpoints; no inbound access."
  vpc_id      = aws_vpc.worker.id
  ingress     = []
  egress      = []

  tags = merge(local.tags, { Name = "private-worker" })
}

resource "aws_security_group" "endpoints" {
  name        = "private-worker-endpoints"
  description = "HTTPS from the private workers to Session Manager endpoints."
  vpc_id      = aws_vpc.worker.id
  ingress     = []
  egress      = []

  tags = merge(local.tags, { Name = "private-worker-endpoints" })
}

resource "aws_vpc_security_group_ingress_rule" "endpoint_https" {
  security_group_id            = aws_security_group.endpoints.id
  referenced_security_group_id = aws_security_group.worker.id
  description                  = "Session Manager endpoint TLS from workers only."
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}

resource "aws_vpc_security_group_egress_rule" "worker_to_endpoints" {
  security_group_id            = aws_security_group.worker.id
  referenced_security_group_id = aws_security_group.endpoints.id
  description                  = "HTTPS to the Session Manager interface endpoints only."
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}

resource "aws_vpc_endpoint" "session_manager" {
  for_each = local.ssm_services

  vpc_id              = aws_vpc.worker.id
  service_name        = "com.amazonaws.eu-west-2.${each.key}"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = [for subnet in aws_subnet.private : subnet.id]
  security_group_ids  = [aws_security_group.endpoints.id]
  private_dns_enabled = true

  tags = merge(local.tags, { Name = "private-worker-${each.key}" })
}

resource "aws_s3_bucket" "worker" {
  bucket        = var.bucket_name
  force_destroy = false

  tags = merge(local.tags, { Name = var.bucket_name })
}

resource "aws_s3_bucket_public_access_block" "worker" {
  bucket                  = aws_s3_bucket.worker.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "worker" {
  bucket = aws_s3_bucket.worker.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "worker" {
  bucket = aws_s3_bucket.worker.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "worker" {
  bucket = aws_s3_bucket.worker.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.worker.id
  service_name      = "com.amazonaws.eu-west-2.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [for route_table in aws_route_table.private : route_table.id]

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      {
        Sid       = "ListOnlyInputs"
        Effect    = "Allow"
        Principal = "*"
        Action    = ["s3:ListBucket"]
        Resource  = aws_s3_bucket.worker.arn
        Condition = {
          ArnEquals  = { "aws:PrincipalArn" = aws_iam_role.worker.arn }
          StringLike = { "s3:prefix" = ["inputs/", "inputs/*"] }
        }
      },
      {
        Sid       = "ReadInputs"
        Effect    = "Allow"
        Principal = "*"
        Action    = ["s3:GetObject"]
        Resource  = "${aws_s3_bucket.worker.arn}/inputs/*"
        Condition = { ArnEquals = { "aws:PrincipalArn" = aws_iam_role.worker.arn } }
      },
      {
        Sid       = "WriteOutputs"
        Effect    = "Allow"
        Principal = "*"
        Action    = ["s3:PutObject"]
        Resource  = "${aws_s3_bucket.worker.arn}/outputs/*"
        Condition = { ArnEquals = { "aws:PrincipalArn" = aws_iam_role.worker.arn } }
      }
      ], var.operator_review_role_arn == null ? [] : [{
        Sid       = "InspectBucketPolicy"
        Effect    = "Allow"
        Principal = "*"
        Action    = ["s3:GetBucketPolicy", "s3:GetBucketPolicyStatus"]
        Resource  = aws_s3_bucket.worker.arn
        Condition = { ArnEquals = { "aws:PrincipalArn" = var.operator_review_role_arn } }
    }])
  })

  lifecycle {
    precondition {
      condition     = var.operator_review_role_arn == null || var.operator_review_role_arn != aws_iam_role.worker.arn
      error_message = "Endpoint policy inspection requires an operator role distinct from the worker role."
    }
  }

  tags = merge(local.tags, { Name = "private-worker-s3" })
}

resource "aws_vpc_security_group_egress_rule" "worker_to_s3" {
  security_group_id = aws_security_group.worker.id
  prefix_list_id    = aws_vpc_endpoint.s3.prefix_list_id
  description       = "TLS to S3 through the regional S3 gateway prefix list."
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_s3_bucket_policy" "worker" {
  bucket = aws_s3_bucket.worker.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource  = [aws_s3_bucket.worker.arn, "${aws_s3_bucket.worker.arn}/*"]
        Condition = { Bool = { "aws:SecureTransport" = "false" } }
      },
      {
        Sid       = "DenyListOutsideWorkerEndpoint"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:ListBucket"
        Resource  = aws_s3_bucket.worker.arn
        Condition = { StringNotEquals = { "aws:SourceVpce" = aws_vpc_endpoint.s3.id } }
      },
      {
        Sid       = "DenyObjectAccessOutsideWorkerEndpoint"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource  = "${aws_s3_bucket.worker.arn}/*"
        Condition = { StringNotEquals = { "aws:SourceVpce" = aws_vpc_endpoint.s3.id } }
      }
    ]
  })
}

resource "aws_iam_role" "worker" {
  name = "private-artifact-worker"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })

  tags = local.tags
}

resource "aws_iam_role_policy_attachment" "ssm_core" {
  role       = aws_iam_role.worker.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "s3_prefix_access" {
  name = "worker-s3-prefix-access"
  role = aws_iam_role.worker.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ListOnlyInputs"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = aws_s3_bucket.worker.arn
        Condition = {
          StringLike = { "s3:prefix" = ["inputs/", "inputs/*"] }
        }
      },
      {
        Sid      = "ReadInputObjects"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.worker.arn}/inputs/*"
      },
      {
        Sid      = "WriteOutputObjects"
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = "${aws_s3_bucket.worker.arn}/outputs/*"
      }
    ]
  })
}

resource "aws_iam_instance_profile" "worker" {
  name = "private-artifact-worker"
  role = aws_iam_role.worker.name
  tags = local.tags
}

resource "aws_instance" "worker" {
  for_each = aws_subnet.private

  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = each.value.id
  vpc_security_group_ids      = [aws_security_group.worker.id]
  iam_instance_profile        = aws_iam_instance_profile.worker.name
  associate_public_ip_address = false
  source_dest_check           = true
  monitoring                  = true

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 40
    encrypted             = true
    delete_on_termination = true
  }

  tags = merge(local.tags, { Name = "private-worker-${each.key}" })
}
