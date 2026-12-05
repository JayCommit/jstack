mock_provider "aws" {}

run "no_approval_creates_no_policy" {
  command = plan

  assert {
    condition     = var.enable_lambda_vpc_eni_permission_exception == false
    error_message = "The opt-in must be false unless an owner explicitly approves the exception."
  }

  assert {
    condition     = length(aws_iam_role_policy.lambda_vpc_eni) == 0
    error_message = "Without approval, do not attach any Lambda VPC ENI exception policy."
  }
}

run "approved_exception_is_exact_and_function_code_denied" {
  command = plan

  variables {
    enable_lambda_vpc_eni_permission_exception = true
    execution_role_name                        = "approved-synthetic-worker-role"
    lambda_function_arn                        = "arn:aws:lambda:eu-west-2:111122223333:function:approved-synthetic-worker"
  }

  assert {
    condition     = length(aws_iam_role_policy.lambda_vpc_eni) == 1
    error_message = "The explicit exception creates exactly one inline execution-role policy."
  }

  assert {
    condition     = aws_iam_role_policy.lambda_vpc_eni[0].role == var.execution_role_name
    error_message = "Attach only to the named Lambda execution role."
  }

  assert {
    condition     = length(jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement) == 2
    error_message = "The exception contains only its exact allow and runtime-code deny statements."
  }

  assert {
    condition = (
      jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[0].Sid == "AllowLambdaVpcEniLifecycle" &&
      jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[0].Effect == "Allow" &&
      jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[0].Resource == "*" &&
      toset(jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[0].Action) == toset([
        "ec2:CreateNetworkInterface",
        "ec2:DescribeNetworkInterfaces",
        "ec2:DescribeSubnets",
        "ec2:DeleteNetworkInterface",
        "ec2:AssignPrivateIpAddresses",
        "ec2:UnassignPrivateIpAddresses",
      ])
    )
    error_message = "Only the six AWS-documented Lambda ENI permissions may use the required wildcard resource."
  }

  assert {
    condition = (
      jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[1].Sid == "DenyFunctionCodeVpcEniCalls" &&
      jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[1].Effect == "Deny" &&
      jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[1].Resource == "*" &&
      toset(jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[1].Action) == toset([
        "ec2:CreateNetworkInterface",
        "ec2:DeleteNetworkInterface",
        "ec2:DescribeNetworkInterfaces",
        "ec2:DescribeSubnets",
        "ec2:DetachNetworkInterface",
        "ec2:AssignPrivateIpAddresses",
        "ec2:UnassignPrivateIpAddresses",
      ]) &&
      jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[1].Condition.ArnEquals["lambda:SourceFunctionArn"] == var.lambda_function_arn
    )
    error_message = "Explicitly deny the AWS-documented ENI actions to this function's runtime code by exact source-function ARN."
  }

  assert {
    condition = (
      jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[0].Action == local.lambda_service_eni_actions &&
      jsondecode(aws_iam_role_policy.lambda_vpc_eni[0].policy).Statement[0].Action != ["ec2:*"]
    )
    error_message = "Do not replace the finite ENI action allowlist with a generic EC2 wildcard."
  }
}

run "malformed_function_arn_rejected" {
  command = plan

  variables {
    enable_lambda_vpc_eni_permission_exception = true
    lambda_function_arn                        = "arn:aws:lambda:*:*:function:*"
  }

  expect_failures = [var.lambda_function_arn]
}
