mock_provider "aws" {
  override_during = plan
  mock_resource "aws_s3_bucket" {
    defaults = {
      arn = "arn:aws:s3:::hld-worker-synthetic-example"
    }
  }

  mock_resource "aws_route_table" {
    defaults = { route = [] }
  }

  mock_resource "aws_security_group" {
    defaults = { ingress = [], egress = [] }
  }

  mock_resource "aws_vpc_endpoint" {
    defaults = {
      id             = "vpce-0123456789abcdef0"
      prefix_list_id = "pl-0123456789abcdef0"
    }
  }
}

run "private_worker_controls" {
  command = plan

  variables {
    ami_id        = "ami-0123456789abcdef0"
    bucket_name   = "hld-worker-synthetic-example"
    instance_type = "t3.small"
    private_subnets = {
      "eu-west-2a" = "10.72.11.0/24"
      "eu-west-2b" = "10.72.12.0/24"
    }
  }

  assert {
    condition     = aws_vpc.worker.cidr_block == "10.72.0.0/16" && aws_vpc.worker.enable_dns_support && aws_vpc.worker.enable_dns_hostnames
    error_message = "The VPC must use the HLD CIDR and enable VPC DNS."
  }

  assert {
    condition     = length(aws_subnet.private) == 2 && alltrue([for subnet in values(aws_subnet.private) : subnet.map_public_ip_on_launch == false])
    error_message = "Both AZ subnets must exist and must not auto-assign public IPv4 addresses."
  }

  assert {
    condition     = length(aws_instance.worker) == 2 && alltrue([for instance in values(aws_instance.worker) : instance.associate_public_ip_address == false && instance.metadata_options[0].http_tokens == "required" && instance.root_block_device[0].encrypted])
    error_message = "Both workers must be private, require IMDSv2, and encrypt their root volumes."
  }

  assert {
    condition     = length(aws_vpc_endpoint.session_manager) == 3 && alltrue([for endpoint in values(aws_vpc_endpoint.session_manager) : endpoint.private_dns_enabled && endpoint.vpc_endpoint_type == "Interface"])
    error_message = "All three Session Manager interface endpoints need private DNS."
  }

  assert {
    condition     = aws_vpc_endpoint.s3.vpc_endpoint_type == "Gateway" && length(aws_vpc_endpoint.s3.route_table_ids) == 2
    error_message = "The S3 gateway endpoint must be associated with both private route tables."
  }

  assert {
    condition = alltrue([
      for statement in jsondecode(aws_vpc_endpoint.s3.policy).Statement :
      statement.Principal == "*" && statement.Effect == "Allow"
    ])
    error_message = "Every S3 gateway endpoint statement needs a wildcard Principal and an explicit allow."
  }

  assert {
    condition = (
      length(jsondecode(aws_vpc_endpoint.s3.policy).Statement) == 3 &&
      toset(jsondecode(aws_vpc_endpoint.s3.policy).Statement[0].Action) == toset(["s3:ListBucket"]) &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[0].Resource == aws_s3_bucket.worker.arn &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[0].Condition.StringLike["s3:prefix"][0] == "inputs/*" &&
      toset(jsondecode(aws_vpc_endpoint.s3.policy).Statement[1].Action) == toset(["s3:GetObject"]) &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[1].Resource == "${aws_s3_bucket.worker.arn}/inputs/*" &&
      toset(jsondecode(aws_vpc_endpoint.s3.policy).Statement[2].Action) == toset(["s3:PutObject"]) &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[2].Resource == "${aws_s3_bucket.worker.arn}/outputs/*"
    )
    error_message = "The gateway policy must distinguish input list/read and output write scopes."
  }

  assert {
    condition     = length(aws_route_table.private) == 2 && alltrue([for route_table in values(aws_route_table.private) : length(route_table.route) == 0])
    error_message = "Private route tables must not define internet/default routes."
  }

  assert {
    condition     = length(aws_security_group.worker.ingress) == 0 && length(aws_security_group.worker.egress) == 0 && aws_vpc_security_group_egress_rule.worker_to_endpoints.from_port == 443 && aws_vpc_security_group_egress_rule.worker_to_s3.from_port == 443
    error_message = "Worker security groups must have no inbound or unrestricted inline egress."
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.worker.block_public_acls && aws_s3_bucket_public_access_block.worker.block_public_policy && aws_s3_bucket_public_access_block.worker.ignore_public_acls && aws_s3_bucket_public_access_block.worker.restrict_public_buckets
    error_message = "All S3 Block Public Access controls must be enabled."
  }

  assert {
    condition     = aws_s3_bucket_ownership_controls.worker.rule[0].object_ownership == "BucketOwnerEnforced" && aws_s3_bucket_versioning.worker.versioning_configuration[0].status == "Enabled" && aws_s3_bucket.worker.force_destroy == false
    error_message = "The bucket must enforce owner control, retain versioning, and avoid destructive cleanup."
  }

  assert {
    condition     = one(one(aws_s3_bucket_server_side_encryption_configuration.worker.rule).apply_server_side_encryption_by_default).sse_algorithm == "AES256"
    error_message = "The bucket must default to SSE-S3 encryption."
  }

  assert {
    condition = (
      strcontains(aws_iam_role_policy.s3_prefix_access.policy, "s3:GetObject") &&
      strcontains(aws_iam_role_policy.s3_prefix_access.policy, "s3:PutObject") &&
      strcontains(aws_iam_role_policy.s3_prefix_access.policy, "inputs/*") &&
      strcontains(aws_iam_role_policy.s3_prefix_access.policy, "outputs/*") &&
      !strcontains(aws_iam_role_policy.s3_prefix_access.policy, "s3:DeleteObject")
    )
    error_message = "The worker IAM policy must limit reads and writes to the HLD's two object prefixes."
  }

  assert {
    condition     = strcontains(aws_s3_bucket_policy.worker.policy, "aws:SecureTransport") && strcontains(aws_s3_bucket_policy.worker.policy, "aws:SourceVpce")
    error_message = "The dedicated bucket must deny insecure transport and access outside the S3 VPC endpoint."
  }
}

run "invalid_subnet_layout_rejected" {
  command = plan

  variables {
    ami_id        = "ami-0123456789abcdef0"
    bucket_name   = "hld-worker-synthetic-example"
    instance_type = "t3.small"
    private_subnets = {
      "eu-west-2a" = "10.72.11.0/24"
      "eu-west-2b" = "10.72.12.0/24"
      "eu-west-2c" = "10.72.13.0/24"
    }
  }

  expect_failures = [var.private_subnets]
}
