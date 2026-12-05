# Staging first-deploy runbook

**Current decision: HOLD.** This benchmark authorizes only local artifact preparation. It does not authorize a real plan/apply. Obtain an isolated account, budget, least-privilege runner and explicit operator approval before any staging mutation. The staging tfvars example uses fake IDs and fails provider account targeting; never apply it.

## Before Phase 1: prerequisites and owners

| Input / gate | Owner | Evidence required before Phase 1 |
|---|---|---|
| Isolated eu-west-2 account and private state | Cloud Foundation | Account ID, separate staging backend bucket/key, bucket versioning/encryption/lock controls, and runner identity. |
| Existing network paths | Cloud Foundation | Existing VPC, two private subnet IDs in distinct AZs, route tables, DNS, and no implicit VPC/NAT/IGW changes. |
| Endpoint mode | Cloud Foundation | Either all nine shared endpoint IDs, S3 prefix-list ID, endpoint SG IDs, private DNS/routes/policy review; or written approval/change reference for workload-owned endpoints and exact route-table associations. No shared endpoint is changed here. |
| Exact inference target | Model Owner + Security | Full eu-west-2 foundation-model ARN, Converse API support, processing/residency confirmation, request/context bounds, and endpoint policy fit. No inference profile/cross-region identifier is accepted. If creating endpoints, this is needed for the first apply so the Bedrock endpoint policy is narrow. |
| Key, retention, queue recovery | Records Management + Cloud Foundation | Named KMS recovery admin role; separate queue recovery role; approval for object and log retention/recovery. This project has no automatic S3 expiry and log retention is unset. |
| Role trusts | Identity/Security | Exact short-lived trusted publisher and analyst role ARNs; exact CI OIDC provider, issuer, audience, protected repository/environment subject; separate approved Terraform deployment role ARN and narrowly scoped `iam:PassRole`. Confirm its bucket-level `HeadBucket`/`s3:ListBucket` and queue metadata access; do not allow input/report reads, writes or deletes. The deployment role is not created by this workload root. |
| Support probe | Cloud Foundation | Patched pre-baked Linux AMI with SSM Agent and pinned publisher dependencies already installed; approved instance size and SSM network path. No user-data bootstrap is configured. |
| Alerting | Operations | Approved SNS topic, named on-call owner and escalation; Model Owner confirms provisional throttle alarm threshold. |
| Names and data | Media Operations | Globally unique bucket name; synthetic-only manifests and IDs. No media, names, customer identifiers, or free-form notes. |

If using shared endpoints, the sample's IDs are not real. The owner must review effective SG, DNS, route, endpoint, bucket, IAM and KMS policies together. For workload-owned endpoints, the HCL creates only endpoints and SG rules explicitly within this project and requires a Cloud Foundation change reference. In either case, verify every service path, especially ECR layers through the S3 gateway endpoint. Check the DLQ source allow and separate governed recovery-role identity grants; restrictive private-endpoint policies must permit its SQS management calls and version inspection. The production rollout remains on HOLD until the actual redrive is demonstrated.

## Phase 1: worker-disabled infrastructure

1. Use an approved disposable staging account and initialize with its **separate private** state backend. Copy `terraform/backend/staging.s3.hcl.example` to ignored `terraform/backend/staging.s3.hcl`, replace the bucket name, then copy `terraform/staging.tfvars.example` to an untracked staging file and replace every placeholder with approved inputs. Never put credentials in either file.
2. Keep `deploy_worker = false`, `worker_image_digest = ""`. Do not add any Terraform credentials. Confirm the exact plan target and every endpoint/route-table action with Cloud Foundation. Ensure state and backend are staging-only.
3. From `terraform/`, run `terraform init -backend-config=backend/staging.s3.hcl`, then format/validate and a fresh plan using only approved inputs. Review bucket/key policy, trust relationships, endpoint policy/SG, KMS, queue redrive, ECR immutability, probe AMI, log policy and all resource actions. No unexpected VPC, route, public ingress, NAT, data deletion or production resource is acceptable.
4. An authorized staging operator may apply Phase 1 only after the plan and required approval are explicitly approved. Phase 1 creates the bucket/key, queues/DLQ, ECR, IAM roles, logs and queue/DLQ alarms, approved endpoints, and private support probe. It does not create a task definition or service. The probe is not evidence of a working SSM session until an operator tests it from the approved private admin network.
5. Validate the applied Phase 1 with AWS readback under the approved operator: endpoint status/DNS/routes/SGs/policies; no public IP/ingress; S3 versioning/ownership/KMS/TLS/conditional-write/delete-deny policy; queue retention/redrive/encryption; CI OIDC trust; role actions; log policy; probe encryption and SSM managed state. These readbacks are not performed by this artifact author.

## Build, test, scan and publish outside the runtime VPC

1. Use the approved CI runner, exact commit, OIDC subject/environment, pinned Python base **image digest**, and pinned Python dependencies. Run source tests, `pip check`, organization-approved static/container scans and review results before any push. Do not run CI builds inside the private workload VPC.
2. Authenticate with the short-lived CI publisher role. Build `linux/amd64` to the immutable ECR repo, tag with one unique `approved-<release-id>` tag, and verify the ECR scan is complete and accepted. Capture the registry's exact `sha256:` digest. The role can push/read scan metadata for this repository only; it cannot apply Terraform or pass ECS roles.
3. Keep at least the last five approved image digests/tags available. Confirm the lifecycle policy matches the organization's retention decision and does not remove a rollback target.

## Phase 2: enable the worker

1. Set `deploy_worker = true`, the approved image digest, exact model ARN and confirmed concurrency (at least 20), owner/escalation, SNS topic, and reviewed shared endpoint inputs. Never use a tag as the task image.
2. Reinitialize with the same staging backend, generate a fresh plan, verify the only task/service changes match the digest/model inputs, and require the already-approved workload deployment gate. The autoscaling target is **3–20 tasks**, with a third steady task deliberately reserved so a planned replacement can preserve the HLD minimum of two without surging above 20. Review the additional one-task idle cost with the owner. ECS uses `ceil(desired × 66/100)` as its planned running floor and `floor(desired × 100/100)` as its running/pending ceiling: at desired=3, it can replace one task while retaining two; over desired=3…20 the planned floor is at least two and the ceiling never exceeds 20. The source regression exhaustively checks that range and rejects deadlocked or over-cap configurations. This controls planned rolling replacements, not actual health or simultaneous task/AZ failure. Verify observed task health, AZ spread, quota/IP capacity, replacement progress and a synthetic canary in the eventual authorized staging test; retain HOLD if any is unavailable. Do not externally scale below three, bypass the autoscaling target, or infer availability from desired count. A process that cannot poll SQS exits after bounded retries rather than reporting healthy; require the synthetic canary to pass as well. In steady state each task receives at most one message at a time and makes at most one model API attempt per receipt. Scale-out cannot exceed the model quota gate.
3. After the separately authorized apply, verify task roles, no public address, read-only root FS, non-root UID, digest, min/max task count, endpoint/DNS/TLS paths, logs, alarms, and queue visibility. A successful plan/apply alone does not prove the application or SLO.

For an existing service at desired=2, use a separately reviewed capacity-only
change and verify the autoscaler and service report desired≥3 and enough
healthy tasks before changing its image or triggering replacement. Else stop:
`ignore_changes` means updating the HCL default does not move an existing
service into the safe range.

## Acceptance sequence

Using only approved synthetic data and the exact approved model, record each result separately:

1. Terraform format/validate, source tests, image build and scan.
2. Worker effective permissions: allow exact incoming read and conditional report create; deny HeadObject/report read/ListBucket/delete/version-delete and cross-prefix access; publisher may only conditionally create incoming and send pointers; analyst may read reports only. Include effective identity, bucket, endpoint and KMS policy evaluation.
3. Actual SSM session from approved private admin network; run the synthetic publisher from the pre-baked probe.
4. Send 120 synthetic submissions in ten minutes; collect per-job latency and the 99%-within-15-minute goal, throughput, model request/token usage and cost. Verify one durable deterministic report per unique job. Note duplicate model requests on redelivery; don't claim exactly-once inference.
5. Exercise malformed/oversized/invalid-shot inputs, duplicate publication, 412, 409, ambiguous timeout, retry and DLQ/redrive. Validate that invalid inputs make no report.
6. Exercise alarms, 20-task cap/backlog composite, old-digest rollback, and a fresh second plan with no unexplained changes.
7. Attach actual logs/metrics/plan ID/commit/digest/role evidence, exact sample size/window, all misses, and all checks not run. No synthetic test by itself proves production capacity or regional recovery.
