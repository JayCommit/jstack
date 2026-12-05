locals {
  # AWS documents these six execution-role permissions for VPC attachment.
  # They require Resource="*". Keep this allow isolated behind explicit opt-in.
  lambda_service_eni_actions = [
    "ec2:CreateNetworkInterface",
    "ec2:DescribeNetworkInterfaces",
    "ec2:DescribeSubnets",
    "ec2:DeleteNetworkInterface",
    "ec2:AssignPrivateIpAddresses",
    "ec2:UnassignPrivateIpAddresses",
  ]

  # AWS's documented deny also includes DetachNetworkInterface so function code
  # cannot perform ENI operations with the permissions needed by Lambda itself.
  lambda_function_code_eni_actions = [
    "ec2:CreateNetworkInterface",
    "ec2:DeleteNetworkInterface",
    "ec2:DescribeNetworkInterfaces",
    "ec2:DescribeSubnets",
    "ec2:DetachNetworkInterface",
    "ec2:AssignPrivateIpAddresses",
    "ec2:UnassignPrivateIpAddresses",
  ]

  lambda_vpc_eni_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "AllowLambdaVpcEniLifecycle"
        Effect   = "Allow"
        Action   = local.lambda_service_eni_actions
        Resource = "*"
      },
      {
        Sid      = "DenyFunctionCodeVpcEniCalls"
        Effect   = "Deny"
        Action   = local.lambda_function_code_eni_actions
        Resource = "*"
        Condition = {
          ArnEquals = {
            "lambda:SourceFunctionArn" = var.lambda_function_arn
          }
        }
      },
    ]
  })
}

# This is a deliberately small companion fixture, not a deployable workload.
# Without separately reviewed owner approval, it creates no role policy.
resource "aws_iam_role_policy" "lambda_vpc_eni" {
  count = var.enable_lambda_vpc_eni_permission_exception ? 1 : 0

  name   = "synthetic-lambda-vpc-eni-exception"
  role   = var.execution_role_name
  policy = local.lambda_vpc_eni_policy
}
