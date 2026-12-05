mock_provider "aws" {
  override_during = plan
  mock_resource "aws_s3_bucket" {
    defaults = {
      arn = "arn:aws:s3:::hld-worker-synthetic-example"
    }
  }

  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::111122223333:role/worker-synthetic" }
  }

  mock_resource "aws_route_table" {
    defaults = { route = [] }
  }

  mock_resource "aws_security_group" {
    defaults = { ingress = [], egress = [] }
  }

  override_resource {
    target          = aws_subnet.private["eu-west-2a"]
    override_during = plan
    values          = { id = "subnet-aaaa0123456789abcde" }
  }

  override_resource {
    target          = aws_subnet.private["eu-west-2b"]
    override_during = plan
    values          = { id = "subnet-bbbb0123456789abcde" }
  }

  override_resource {
    target          = aws_route_table.private["eu-west-2a"]
    override_during = plan
    values          = { id = "rtb-aaaa0123456789abcde" }
  }

  override_resource {
    target          = aws_route_table.private["eu-west-2b"]
    override_during = plan
    values          = { id = "rtb-bbbb0123456789abcde" }
  }

  mock_resource "aws_vpc_endpoint" {
    defaults = {
      id             = "vpce-0123456789abcdef0"
      prefix_list_id = "pl-0123456789abcdef0"
    }
  }
}

override_resource {
  target          = aws_security_group.worker
  override_during = plan
  values          = { id = "sg-worker-synthetic" }
}

override_resource {
  target          = aws_security_group.endpoints
  override_during = plan
  values          = { id = "sg-endpoints-synthetic" }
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
    condition = (
      aws_vpc_endpoint.s3.vpc_endpoint_type == "Gateway" &&
      toset(aws_vpc_endpoint.s3.route_table_ids) == toset([for table in aws_route_table.private : table.id])
    )
    error_message = "The S3 gateway endpoint must be associated with exactly both private route tables."
  }

  assert {
    condition = (
      toset(aws_vpc_endpoint.session_manager["ssm"].subnet_ids) == toset([for subnet in aws_subnet.private : subnet.id]) &&
      toset(aws_vpc_endpoint.session_manager["ssm"].security_group_ids) == toset([aws_security_group.endpoints.id]) &&
      toset(aws_vpc_endpoint.session_manager["ssmmessages"].security_group_ids) == toset([aws_security_group.endpoints.id]) &&
      toset(aws_vpc_endpoint.session_manager["ec2messages"].security_group_ids) == toset([aws_security_group.endpoints.id])
    )
    error_message = "Each interface endpoint must use both private subnets and only the endpoint security group."
  }

  assert {
    condition = (
      aws_vpc_security_group_ingress_rule.endpoint_https.security_group_id == aws_security_group.endpoints.id &&
      aws_vpc_security_group_ingress_rule.endpoint_https.referenced_security_group_id == aws_security_group.worker.id &&
      aws_vpc_security_group_ingress_rule.endpoint_https.ip_protocol == "tcp" &&
      aws_vpc_security_group_ingress_rule.endpoint_https.from_port == 443 &&
      aws_vpc_security_group_ingress_rule.endpoint_https.to_port == 443 &&
      aws_vpc_security_group_egress_rule.worker_to_endpoints.security_group_id == aws_security_group.worker.id &&
      aws_vpc_security_group_egress_rule.worker_to_endpoints.referenced_security_group_id == aws_security_group.endpoints.id &&
      aws_vpc_security_group_egress_rule.worker_to_endpoints.ip_protocol == "tcp" &&
      aws_vpc_security_group_egress_rule.worker_to_endpoints.from_port == 443 &&
      aws_vpc_security_group_egress_rule.worker_to_endpoints.to_port == 443 &&
      aws_vpc_security_group_egress_rule.worker_to_s3.security_group_id == aws_security_group.worker.id &&
      aws_vpc_security_group_egress_rule.worker_to_s3.prefix_list_id == aws_vpc_endpoint.s3.prefix_list_id
    )
    error_message = "Worker-to-endpoint rules must reference the exact security groups and S3 prefix list, not CIDR ranges."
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
      toset(jsondecode(aws_vpc_endpoint.s3.policy).Statement[0].Condition.StringLike["s3:prefix"]) == toset(["inputs/", "inputs/*"]) &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[0].Condition.ArnEquals["aws:PrincipalArn"] == aws_iam_role.worker.arn &&
      toset(jsondecode(aws_vpc_endpoint.s3.policy).Statement[1].Action) == toset(["s3:GetObject"]) &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[1].Resource == "${aws_s3_bucket.worker.arn}/inputs/*" &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[1].Condition.ArnEquals["aws:PrincipalArn"] == aws_iam_role.worker.arn &&
      toset(jsondecode(aws_vpc_endpoint.s3.policy).Statement[2].Action) == toset(["s3:PutObject"]) &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[2].Resource == "${aws_s3_bucket.worker.arn}/outputs/*" &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[2].Condition.ArnEquals["aws:PrincipalArn"] == aws_iam_role.worker.arn
    )
    error_message = "The gateway policy must distinguish input list/read and output write scopes."
  }

  assert {
    condition     = length(aws_route_table.private) == 2 && alltrue([for route_table in values(aws_route_table.private) : length(route_table.route) == 0])
    error_message = "Private route tables must not define internet/default routes."
  }

  assert {
    condition = (
      length(aws_security_group.worker.ingress) == 0 &&
      length(aws_security_group.worker.egress) == 0 &&
      length(aws_security_group.endpoints.ingress) == 0 &&
      length(aws_security_group.endpoints.egress) == 0 &&
      aws_vpc_security_group_egress_rule.worker_to_s3.from_port == 443 &&
      aws_vpc_security_group_egress_rule.worker_to_s3.to_port == 443
    )
    error_message = "Security groups must have no inline rules; standalone rules must scope exact endpoint identities."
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
    condition = (
      length(jsondecode(aws_s3_bucket_policy.worker.policy).Statement) == 3 &&
      jsondecode(aws_s3_bucket_policy.worker.policy).Statement[0].Effect == "Deny" &&
      jsondecode(aws_s3_bucket_policy.worker.policy).Statement[0].Condition.Bool["aws:SecureTransport"] == "false" &&
      jsondecode(aws_s3_bucket_policy.worker.policy).Statement[1].Effect == "Deny" &&
      jsondecode(aws_s3_bucket_policy.worker.policy).Statement[1].Action == "s3:ListBucket" &&
      jsondecode(aws_s3_bucket_policy.worker.policy).Statement[1].Condition.StringNotEquals["aws:SourceVpce"] == aws_vpc_endpoint.s3.id &&
      jsondecode(aws_s3_bucket_policy.worker.policy).Statement[2].Effect == "Deny" &&
      jsondecode(aws_s3_bucket_policy.worker.policy).Statement[2].Action == "s3:*" &&
      jsondecode(aws_s3_bucket_policy.worker.policy).Statement[2].Condition.StringNotEquals["aws:SourceVpce"] == aws_vpc_endpoint.s3.id
    )
    error_message = "Bucket access must require TLS and the intended endpoint for bucket listing and object actions."
  }

  assert {
    condition = (
      toset(jsondecode(aws_iam_role_policy.s3_prefix_access.policy).Statement[0].Action) == toset(["s3:ListBucket"]) &&
      toset(jsondecode(aws_iam_role_policy.s3_prefix_access.policy).Statement[0].Condition.StringLike["s3:prefix"]) == toset(["inputs/", "inputs/*"]) &&
      toset(jsondecode(aws_iam_role_policy.s3_prefix_access.policy).Statement[1].Action) == toset(["s3:GetObject"]) &&
      toset(jsondecode(aws_iam_role_policy.s3_prefix_access.policy).Statement[2].Action) == toset(["s3:PutObject"]) &&
      !strcontains(aws_iam_role_policy.s3_prefix_access.policy, "s3:DeleteObject") &&
      !strcontains(aws_iam_role_policy.s3_prefix_access.policy, "s3:DeleteObjectVersion")
    )
    error_message = "The worker must not get bucket/object/version deletion permissions."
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

run "optional_operator_policy_inspection" {
  command = plan

  variables {
    ami_id                   = "ami-0123456789abcdef0"
    bucket_name              = "hld-worker-synthetic-example"
    instance_type            = "t3.small"
    operator_review_role_arn = "arn:aws:iam::111122223333:role/reviewer-synthetic"
    private_subnets          = { "eu-west-2a" = "10.72.11.0/24", "eu-west-2b" = "10.72.12.0/24" }
  }

  assert {
    condition = (
      length(jsondecode(aws_vpc_endpoint.s3.policy).Statement) == 4 &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[3].Principal == "*" &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[3].Condition.ArnEquals["aws:PrincipalArn"] == var.operator_review_role_arn &&
      jsondecode(aws_vpc_endpoint.s3.policy).Statement[3].Resource == aws_s3_bucket.worker.arn &&
      toset(jsondecode(aws_vpc_endpoint.s3.policy).Statement[3].Action) == toset(["s3:GetBucketPolicy", "s3:GetBucketPolicyStatus"]) &&
      alltrue([
        for index, entry in jsondecode(aws_vpc_endpoint.s3.policy).Statement :
        entry.Condition.ArnEquals["aws:PrincipalArn"] == aws_iam_role.worker.arn if index < 3
      ]) &&
      aws_s3_bucket.worker.force_destroy == false
    )
    error_message = "The approved reviewer path can inspect only the specified bucket policy and must not widen worker or deletion access."
  }
}
