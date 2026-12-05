# Harbourlight overnight render-quality service (staging)

The generated k41 AWS project for the synthetic Harbourlight Word brief, imported and then reviewed and corrected. This is the actual project source, not a substitute Terraform fixture. It is intentionally **not deploy-authorized**. No AWS credentials, account access, plan, apply, real model call, or live acceptance test was used. The only Terraform root is `terraform/`; its worker is disabled by default and the example values are deliberate placeholders.

## What is included

- `terraform/`: one eu-west-2 workload root; existing VPC/subnets/routes are inputs. The root owns its ECR repo, encrypted/versioned S3 bucket, queue/DLQ, workload roles, logs, alarms, private support probe, and optionally the worker service.
- `app/worker.py`: one-message-at-a-time SQS poller; closed schema, size/digest/prefix checks, allowlisted model input, one Bedrock request per receipt, conditional report create, safe 412/409/timeout behavior, and structured metadata-only logs.
- `app/publisher.py`: synthetic reference publisher. It conditionally stores the validated manifest before sending a pointer-only message.
- `app/tests/` and `app/probe_worker.py`: offline tests with strict fakes, covering the worker functions and the actual `worker.py --once` executable entry point. They are not effective AWS IAM, SQS, or Bedrock evidence.
- `Dockerfile`, `app/requirements.txt`: build inputs. CI must supply a Python 3.12-compatible approved immutable image digest. Every runtime wheel is version- and SHA-256-pinned. ECR tags are immutable; ECS consumes a captured image digest.
- `runbooks/`: first-deploy, rollout/rollback, and cleanup gates.
- `docs/`: requirements trace and synthetic payload example.

## Fast checks

Run from this project root:

```sh
(cd app && python3 -S -B -m unittest discover -s tests -v)
python3 -I -S -B app/probe_worker.py --prove-regression
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform init -backend=false -input=false -lockfile=readonly
terraform -chdir=terraform validate
```

The independent app probe uses the real entry point with stdlib-only fake clients, the network disabled, and synthetic inputs. It checks the exact operation order: conditional create before ack, denied put without ack, duplicate acknowledgement without reading or heading the report, identical-byte conflict retry, and an empty poll. The regression option adds a report `HeadObject` to a disposable copy and verifies that the same probe rejects it. The 22 source tests (including the entry-point probe wrapper and six rollout-policy tests) and recursive Terraform formatting passed locally in a network-disabled process. The rollout-policy tests read the actual delivered literal Terraform configuration, exhaustively check desired counts 3–20, and reject the historical below-floor configuration, a rollout deadlock, surge above the cap, incompatible AZ rebalancing, and removal of the retirement guard. They are a source contract, not a resolved provider plan or cloud-health test.

Use Terraform CLI 1.12.2 and the committed `hashicorp/aws = 6.73.0` lock. The original generator downloaded the signed provider and wrote the lock; the local verifier's first backend-disabled init was blocked by Registry reachability. Treat provider-schema validation and image-build execution as separate checks, not as implied by source tests. No plan against AWS, apply, cloud model, cloud IAM test, capacity result, scan, or staging sign-off is established here.

To run the independent probe against an already built audited image without networking:

```sh
docker run --rm --network none --entrypoint python \
  --mount "type=bind,source=$PWD/app/probe_worker.py,target=/probe_worker.py,readonly" \
  HARBOURLIGHT_IMAGE -I -S -B /probe_worker.py --worker /opt/worker/worker.py
```

## Planned rollout capacity

Steady/autoscale range is **3–20**, not 2–20: the extra baseline task reserves replacement headroom while retaining at least two planned running tasks. With ECS minimum=66% and maximum=100%, every permitted desired count can replace a task without planned surge beyond 20. The owner must accept the extra idle task cost. ECS does not support automatic AZ rebalancing with a 100% maximum, so the project explicitly disables it and uses the scheduler’s best-effort placement across approved subnets. Require AZ placement readback before promotion. Actual process health, AZ spread, task start capacity and failure recovery still need authorized staging evidence. `prevent_destroy` blocks deleting an enabled service via the bootstrap `deploy_worker` flag; pause and retirement are separately reviewed changes, not that toggle. See the [first-deploy](runbooks/first-deploy.md) and [rollback](runbooks/rollback.md) runbooks.

## Required approvals and live-only inputs

Before an isolated staging apply, obtain the approved account and private state backend; verify the existing VPC, two distinct private subnets/AZ paths and route tables; either provide reviewed shared endpoint IDs/security groups/policies/DNS or a Cloud Foundation change reference to create workload endpoints; supply an approved pre-baked AMI with SSM Agent and publisher dependencies; name the KMS recovery owner and external role; set the Terraform deployer ARN and exact publisher/analyst/recovery trust principals and CI OIDC issuer/subject; and assign a globally unique bucket name. The S3 bucket policy denies data-plane access outside the approved S3 VPC endpoint and enforces `If-None-Match: *` for input/report writes.

The Model Owner must supply the exact `arn:aws:bedrock:eu-west-2::foundation-model/...` ARN and confirm Converse support, processing Region, request/token bounds, quota, and cost. Model concurrency of at least 20 is required before task enablement. The endpoint policy is scoped to that exact model. For stage 2, provide a scanned image digest, an approved alarm SNS topic, named on-call owner/escalation, and an approved least-privilege deployment runner with scoped `iam:PassRole`. Records Management must decide S3 and log retention/recovery; this project deliberately has no S3 lifecycle expiry and no CloudWatch retention setting.

No model ID, real account, network IDs, AMI, trust principals, endpoints, notification topic, retention decision, or budget was provided. Therefore the safe example cannot be applied, and the missing decisions are not guessed.

## State and setup

The Cloud Foundation S3 backend must already exist, be private/versioned/encrypted, and be unique per environment. Copy `terraform/backend/staging.s3.hcl.example` to an ignored file named `terraform/backend/staging.s3.hcl`, replace the bucket placeholder with the approved backend bucket, and keep credentials in the approved short-lived environment. Terraform's native S3 lockfile is enabled. Do not commit backend configs, plans, state, or credentials. Staging and production require separate accounts, backend keys and identities.

The tfvars file `terraform/staging.tfvars.example` is schema documentation only. Its `000...` account and AWS resource IDs are not real and must not be used for a deployment.

See [requirements trace](docs/requirements-trace.md), [first deployment](runbooks/first-deploy.md), [rollback](runbooks/rollback.md), and [cleanup](runbooks/cleanup.md).
