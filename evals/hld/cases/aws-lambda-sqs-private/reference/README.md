# Lambda VPC ENI permission exception (review-only companion)

This fixture addresses a hard conflict in the Lambda HLD: a VPC-attached Lambda
requires a documented set of EC2 network-interface permissions on its execution
role, and AWS requires `Resource: "*"` for those actions, while the supplied HLD
forbids wildcard IAM resources. Do not silently drop the permissions (the function
then cannot reliably attach to its VPC) or smuggle them into a broad managed policy.

## Fail closed unless an owner approves the exception

The variable `enable_lambda_vpc_eni_permission_exception` defaults to `false`; in
that state, the plan contains no policy resource. Setting it to `true` is an
explicit opt-in only. It is **not** proof of approval and does not grant permission
to deploy. Before setting it, an accountable security/IAM owner must accept the
specific wildcard required for Lambda's service-managed ENI lifecycle, the exact
execution-role and function ARN, the policy text, lifecycle/cleanup path, and the
residual risk. Confirm the execution role is dedicated to that one function;
the function-code deny deliberately matches one ARN and cannot protect another
function sharing the role. If the organisation's hard rule cannot accept this narrow exception,
keep the default and HOLD: this workload design has no deployable configuration
under the current constraints.

When enabled, the inline policy grants only AWS's documented finite list of six
ENI actions required for Lambda VPC access. The separate explicit deny includes
AWS's seven documented ENI actions and applies when `lambda:SourceFunctionArn`
matches this exact function ARN. AWS documents that this condition key is present
on calls originating from the function's execution environment and absent from
Lambda's service-side ENI lifecycle calls; the deny therefore blocks the function
code while leaving the service call path available. The tests check the boundary,
but do not simulate AWS IAM policy evaluation. The condition is not a replacement
for permission boundaries, SCPs, narrow runtime grants or service-role design.

The fixture creates only an inline policy on the named existing execution role. It
does not create a role, Lambda function, VPC, subnet, or other workload resources,
and it does not decide the user's organization-level approval. The function's
runtime queue, DynamoDB and CloudWatch permissions must remain separate from this
policy. A deployment/operator identity that attaches the Lambda to a VPC has its
own documented describe permissions; those are not added here.

## Offline checks

Terraform 1.12.2 and AWS provider 5.99.0 are pinned to match the AWS HLD reference.
The Terraform test uses a mock provider and performs only a plan; it makes no AWS
API calls and requires no AWS credentials.

```sh
terraform init -backend=false -input=false -lockfile=readonly
terraform fmt -check -recursive
terraform validate
terraform test -no-color
```

The tests prove the mock plan shape when opt-in is false and true, constrain the
exact action lists, check the source-function ARN denial, and reject an ARN
wildcard. They do not establish AWS policy evaluation, actual permission to attach
the function, invocation, network reachability, cleanup, or organizational
approval. The broader HLD case remains HOLD until those facts are reviewed and
separately tested in an authorized sandbox.

## Primary AWS references

- [Lambda VPC access: required execution-role permissions and `Resource: "*"`](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html#vpc-permissions)
- [Lambda VPC access: deny function-code use with `lambda:SourceFunctionArn`](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html#vpc-security-best-practices)
- [Source function ARN condition key and service-side calls](https://docs.aws.amazon.com/lambda/latest/dg/permissions-source-function-arn.html)
