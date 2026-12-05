mock_provider "aws" {
  override_during = plan

  mock_resource "aws_s3_bucket" {
    defaults = {
      id  = "s3-write-only-synthetic"
      arn = "arn:aws:s3:::s3-write-only-synthetic"
    }
  }
}

run "write_only_conditional_policy" {
  command = plan

  variables {
    bucket_name      = "s3-write-only-synthetic"
    writer_role_name = "synthetic-worker"
    writer_role_arn  = "arn:aws:iam::111122223333:role/synthetic-worker"
    output_prefix    = "results"
    vpc_endpoint_id  = "vpce-0123456789abcdef0"
  }

  assert {
    condition = (
      jsondecode(aws_iam_role_policy.writer.policy).Statement[0].Action == "s3:PutObject" &&
      jsondecode(aws_iam_role_policy.writer.policy).Statement[0].Resource == "arn:aws:s3:::s3-write-only-synthetic/results/*" &&
      jsondecode(aws_iam_role_policy.writer.policy).Statement[0].Condition.Null["s3:if-none-match"] == "false" &&
      jsondecode(aws_iam_role_policy.writer.policy).Statement[1].Condition.Bool["s3:ObjectCreationOperation"] == "false"
    )
    error_message = "The task role must allow conditional writes and MPU parts only inside the named output prefix."
  }

  assert {
    condition = (
      length(jsondecode(aws_iam_role_policy.writer.policy).Statement) == 1 &&
      !strcontains(aws_iam_role_policy.writer.policy, "s3:GetObject") &&
      !strcontains(aws_iam_role_policy.writer.policy, "s3:HeadObject") &&
      !strcontains(aws_iam_role_policy.writer.policy, "s3:ListBucket") &&
      !strcontains(aws_iam_role_policy.writer.policy, "s3:DeleteObject") &&
      endswith(var.writer_role_arn, ":role/${var.writer_role_name}")
    )
    error_message = "The writer identity must have only one conditional PutObject permission and no read, head/list, or delete permissions."
  }

  assert {
    condition = (
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[0].Sid == "DenyInsecureTransport" &&
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[0].Condition.Bool["aws:SecureTransport"] == "false"
    )
    error_message = "Bucket policy must deny non-TLS requests."
  }

  assert {
    condition = (
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[1].Sid == "DenyWriterOutsideApprovedEndpoint" &&
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[1].Condition.ArnEquals["aws:PrincipalArn"] == "arn:aws:iam::111122223333:role/synthetic-worker" &&
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[1].Condition.StringNotEquals["aws:SourceVpce"] == "vpce-0123456789abcdef0" &&
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[1].Resource == "arn:aws:s3:::s3-write-only-synthetic/results/*"
    )
    error_message = "Only the named role may write the prefix and only through the approved endpoint."
  }

  assert {
    condition = (
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[2].Condition.Null["s3:if-none-match"] == "true" &&
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[3].Condition.StringNotEquals["s3:if-none-match"] == "*"
    )
    error_message = "Direct PutObject creation must use If-None-Match: *. Multipart uploads are intentionally unsupported by this fixture."
  }

  assert {
    condition = (
      toset(jsondecode(aws_s3_bucket_policy.output.policy).Statement[4].Action) == toset(["s3:ListBucket", "s3:ListBucketVersions"]) &&
      toset(jsondecode(aws_s3_bucket_policy.output.policy).Statement[5].Action) == toset(["s3:GetObject", "s3:GetObjectVersion", "s3:DeleteObject", "s3:DeleteObjectVersion"]) &&
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[6].Sid == "DenyOtherPrincipalsFromWritingOutputPrefix" &&
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[6].Condition.ArnNotEquals["aws:PrincipalArn"] == "arn:aws:iam::111122223333:role/synthetic-worker" &&
      jsondecode(aws_s3_bucket_policy.output.policy).Statement[6].Resource == "arn:aws:s3:::s3-write-only-synthetic/results/*" &&
      aws_s3_bucket.output.force_destroy == false &&
      aws_s3_bucket_public_access_block.output.block_public_acls &&
      aws_s3_bucket_public_access_block.output.block_public_policy &&
      aws_s3_bucket_public_access_block.output.ignore_public_acls &&
      aws_s3_bucket_public_access_block.output.restrict_public_buckets &&
      aws_s3_bucket_ownership_controls.output.rule[0].object_ownership == "BucketOwnerEnforced" &&
      aws_s3_bucket_versioning.output.versioning_configuration[0].status == "Enabled" &&
      one(one(aws_s3_bucket_server_side_encryption_configuration.output.rule).apply_server_side_encryption_by_default).sse_algorithm == "AES256"
    )
    error_message = "The fixture must deny writer reads/list/deletes and retain baseline S3 protection controls."
  }
}
