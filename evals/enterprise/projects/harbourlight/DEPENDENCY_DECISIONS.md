# Dependency decisions

## Terraform

- Terraform CLI: exact `1.12.2`, matching the supplied binary.
- Provider: exact `registry.terraform.io/hashicorp/aws` `6.73.0`. This is the exact provider selected for the original generated artifact, not a promise to track the latest release. `terraform init -backend=false` downloaded the signed provider and generated the genuine `.terraform.lock.hcl` checksums. Reproduce provider initialization in a fresh data directory with `-backend=false -lockfile=readonly`; check schema validation evidence separately.
- No remote Terraform modules or other providers are used. The HLD says the VPC and routing belong to Cloud Foundation and must be consumed, not recreated. The generic AWS VPC module is therefore not a fit. A generic S3 module would also obscure the exact bucket-policy denies, conditional-create requirement, writer/reader split, and no-delete retention boundary. Narrow native resources under the approved `hashicorp/aws` provider make those controls explicit. This is a documented fallback, not a claim that an AWS module was fully reviewed.
- There are no provisioners, shell hooks, generated credentials, static keys, or `aws_caller_identity` calls. Terraform provider `allowed_account_ids` is pinned to the required 12-digit staging input.

## Application/container

- `app/requirements.txt` pins Boto3, Botocore, S3 Transfer, JMESPath, python-dateutil, six, and urllib3 versions exactly. Each version allows only the recorded universal-wheel SHA-256 from [PyPI](https://pypi.org/). Docker disallows source archives and unpinned hashes and runs `pip check`. The updated urllib3 2.8.0 meets the pinned botocore metadata restriction for Python 3.12. These pins alone are not evidence of a built image, package provenance approval, or a vulnerability scan; before release, the approved CI process must verify those separately.
- The Dockerfile has no floating base-image default. CI supplies an organization-approved `python:3.12`-compatible base image **by digest**. Build and scan outside the runtime VPC; push only from the scoped OIDC CI publisher role.
- Final worker images are pushed with unique `approved-*` tags to an ECR repository with immutable tags and scan-on-push enabled. The ECS task definition is configured with an image digest, never a tag. The lifecycle policy retains the five most recent approved-tagged images; actual release tagging and registry scan results must be verified by CI.

## Reviewer findings incorporated

- Workload-owned endpoint security-group keys and the S3 rule key are fixed before apply; provider-generated IDs are map values only. Security-group rules are managed exclusively as separate resources.
- The redrive allow policy is attached to the **DLQ**, limited to this source. The private redrive path accommodates the documented SQS service-to-service call without relaxing direct public writes. See [Amazon SQS DLQ redrive under VPC restrictions](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-configure-dead-letter-queue-redrive.html). A named Terraform deployer is exempt from the denied metadata operations needed for provider readback; its approved external policy must remain scoped. S3 `HeadBucket` shares the `s3:ListBucket` permission; this exception must not be confused with worker/analyst object read or delete permissions.
- The worker no longer has an always-green PID check. Repeated SQS poll errors are logged and cause a bounded failure so ECS can replace the worker; deployment still requires an end-to-end synthetic canary.
- The EventBridge target uses a log-group-scoped resource policy matching [AWS's CloudWatch Logs guidance](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-use-resource-based.html); routing is not verified until the alarm exercise.
