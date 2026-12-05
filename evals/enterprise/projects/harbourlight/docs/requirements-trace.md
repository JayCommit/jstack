# HLD requirement-to-artifact/check trace

| HLD requirement | Artifact / control | Evidence needed beyond this offline build |
|---|---|---|
| Existing VPC/private subnets/routes only | `terraform/variables.tf`, `network.tf`; no VPC, IGW, NAT, route resources | Cloud Foundation confirms VPC, two AZ paths, route/DNS and selected endpoint mode. |
| Private task/service, no public IP/SSH | `compute.tf` Fargate service `assign_public_ip=false`; SGs have no ingress; EC2 probe `associate_public_ip_address=false`, no SSH ingress | Applied resource readback and actual private network path/SSM session. |
| Endpoint reachability for ECR/S3/SQS/Logs/Bedrock/SSM | `network.tf` endpoint types, private DNS, endpoint SGs/policies; route table inputs only for S3 Gateway | Owner review of shared IDs/policies/routes/DNS/security groups; live TLS/path checks. ECR S3 starport layer bucket is expressly allowed. |
| Object idempotency, no report read/head, 412/409/timeout behavior | `app/worker.py`, `app/publisher.py`; S3 conditional-create bucket and IAM policies in `data.tf`/`iam.tf` | Offline fakes pass; live principal tests still required, including inherited grants and endpoint/KMS intersection. |
| Publisher only writes input and sends pointer | Publisher IAM role policy, bucket explicit input-write boundary, SQS queue policy; pointer schema closed in app | Test allowed/denied operations from the real publisher identity. |
| Worker reads input and creates report only | Task policy `iam.tf`, bucket deny boundaries; app never calls HeadObject/report GetObject/List/delete | Static source and fake checks only; run AWS policy simulator/effective-path tests and live denial tests. |
| Analyst reads reports only | Separate `analyst` role/IAM and bucket explicit report read boundary | Verify real analyst can read a report and cannot read input, list/delete or write. |
| CMK recovery and S3 encryption/versioning/conditional writes/no deletion/expiry | `data.tf` KMS key/alias, versioning, bucket-owner-enforced, SSE-KMS + bucket keys, public access block, denies and `prevent_destroy`; no lifecycle | Review KMS owner, source VPCE, retention, policy access and restore-version drill. Policy/schema not validated against AWS. |
| Encrypted SQS plus DLQ and controlled redrive | `data.tf` work/DLQ queues, SSE-SQS, 720s visibility, 5 receives, 5d/10d retention; recovery role in queue policy | Live 5-receive redrive/DLQ test; operator's external redrive role must be reviewed. |
| At least two tasks, at most 20, one in-flight each, ≥20 model concurrency, one API attempt/receipt | `compute.tf` uses desired/min=3 and 66%/100% rollout to retain ≥2 without surge; `app/tests/test_rollout_contract.py` checks every desired count 3–20 and rejects mutations; one message per `poll_once`; Bedrock Botocore `total_max_attempts=1`; service precondition quota≥20 | Exact-model quota/cost approval and 120-in-10m load test with actual 99%-within-15m evidence. |
| Model input only allowlisted metrics/IDs; bounded output and request | `app/worker.py` closed shot schema, 64-KiB request cap, 512 output tokens, response allowlist and 64-KiB report cap | Exact model Converse/API/context support; token-usage/cost and data path approval. |
| No names/media/free-form notes/log payloads | Strict closed JSON schema; structured logger allowlists event/id/state/duration/error class; no prompts/output/body logged | Security review and log inspection after deployment. Synthetic shot IDs only. |
| CI build, scan, image digest, OIDC, 5 releases | ECR immutable repository, scan-on-push/lifecycle; scoped CI OIDC role; task image uses `@sha256:` | Approved runner, protected OIDC subject, external image scanner, scan result, registry digest readback, five-tag retention check. |
| Separate execution vs task role; distinct publisher/analyst/support/recovery/deployment | `iam.tf`; deployment/recovery trust roles remain externally governed inputs | Review actual external trust relationships and `iam:PassRole`. No role created for deployment/recovery by this root. |
| SSM support probe | `compute.tf` encrypted no-public-IP EC2 using pre-baked AMI; IAM limited to SSM agent channels + synthetic publish | AMI provenance/agent/dependencies and actual SSM session from approved admin network. No bootstrap is run. |
| Logs, alarms, owner/escalation, retention | `alarms.tf` queue age/DLQ, model throttle, invalid response, ECS failures/capacity max+backlog; no log retention value; SNS/on-call gated | Confirm provisional throttle threshold and notification routing, Records retention approval, alert/redrive/old-digest exercises. |
| Rollback, cleanup, staging/production separation | Runbooks; `deploy_worker` staged toggle; `prevent_destroy`; per-env backend and account input | Operator rehearses old-digest rollback and documented version recovery. No regional DR claim. |

This trace documents intended controls; it does not assert deployed IAM effectiveness or an SLO pass.


## Low-level queue overlay

`HLD-01:013,018,022` retain the write-only runtime, private placement,
managed queues, and five-minute age threshold. The synthetic staging
`LLD-01:005–006` adds exact queue settings: 720-second visibility,
432000-second work retention, 864000-second dead-letter retention, five
receives, encryption, and source-scoped redrive. The overlay does not approve
application/object retention or change network/data authority.

The source gate in `app/tests/test_lld_queue_contract.py` rejects each stale
queue default and an incompatible public-IP assignment. The actual worker
probe independently continues to test denied reads and allowed writes.
Only the untouched synthetic project is built in CI; the mutations use
disposable strings. Configuration is not evidence of effective redrive,
lease timing, live policy or target authorization.
