# AWS design decisions

## Start with the workload, not the service catalogue

AWS separates account/organization foundations from individual workloads. Use the existing foundation as an input and assess the workload across operational excellence, security, reliability, performance efficiency, cost optimization, and sustainability. Do not turn a narrow design into an organization rollout. [AWS Well-Architected Cloud Workloads](https://docs.aws.amazon.com/wellarchitected/latest/framework/workloads.html)

For each candidate service, ask: which requirement makes this choice preferable; what workload quantity drives its capacity/cost; what failure or limit matters; and who can operate it? A managed service changes the operating tasks but does not erase application, configuration, or data responsibilities. Tie ownership to the selected services. [AWS shared responsibility](https://aws.amazon.com/compliance/shared-responsibility-model/)

## Boundaries and identity

Map environment isolation, owners, and account trust before drawing cross-account arrows. Separate accounts can constrain impact, but dependencies and resource policies still need analysis. Existing accounts and organization policies are constraints, not evidence that access is correct or permission to change foundations. [Multiple-account design considerations](https://docs.aws.amazon.com/whitepapers/latest/organizing-your-aws-environment/benefits-of-using-multiple-aws-accounts.html)

Distinguish human federation from service/workload identity; specify each principal's required operations, resources, and conditions rather than suggesting a shared administrator credential. Assess cross-account trust and resource access together. Keep secrets out of diagrams, examples, and reports. [IAM security guidance](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)

### Private S3 operation contracts

For a bucket reached through a gateway endpoint, check the intersection of the
actual route, endpoint policy, identity policy and bucket policy. An allow on
one prefix does not prove inherited permissions cannot allow another operation.
Trace the effective result for the same principal on the intended key, a
neighbouring prefix, and an alternate endpoint or public path. Test bucket-level
list separately from object read/write/delete. If the HLD requires guaranteed
denial, use a reviewed explicit safeguard (or require evidence of the
pre-existing guard); an absence of an allow in the new code is not a deny.
Keep the platform operator's version recovery and policy recovery reachable
without giving application identities that exception. Do not apply a policy
that would lock out its designated operator.

For a reusable bucket module, trace the policy value through the **exact
released module's resource creation condition**. Passing a policy document
does not prove it is attached: check enable flags, ownership mode and the
resulting policy resource in the plan. Check uploads against the intended
bucket encryption/ownership contract rather than inventing client headers.
Sources: [S3 VPC endpoint bucket policies](https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-bucket-policies-vpc-endpoint.html),
[IAM evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html).


### Write-only S3 result contract for SQS workers

Design the logical job identity before granting S3 access. A useful contract
uses a trusted, globally unique submission ID and the SHA-256 of the immutable
input to derive both an input key and a result key, for example
`incoming/{submission_id}/{sha256}.json` and
`reports/{submission_id}/{sha256}.json`. Validate the queue pointer against
the expected bucket and prefix, then read the input and recompute its digest
before inference. Keep the queue body to identifiers and the pointer, not the
document. A reused submission ID with changed content is a new job or a
permanent contract violation; never overwrite the old input or result.

For manifests/reports small enough for a single `PutObject`, use
`If-None-Match: *` on each create and enforce that condition in the bucket
policy for the relevant prefixes. `HeadObject` is not a cheaper metadata-only
permission: it requires `s3:GetObject`. A worker that is meant to be
write-only must not call `HeadObject`, `GetObject` on reports, `ListBucket`,
or delete APIs. Do not grant read access just to implement replay detection.
Use a computed SHA-256 in the key/contract; an S3 ETag is not a general content
digest, particularly for multipart uploads or encryption.

Use this result state machine:

1. **Conditional put succeeds:** S3 confirms the object was durably created;
   only then delete/acknowledge the SQS message.
2. **HTTP 412 Precondition Failed:** the current key already exists. Treat
   this as a committed duplicate *only* if the key identifies the exact same
   immutable job, the condition is enforced, and the worker is the sole normal
   writer to that prefix. With those controls, acknowledge without reading the
   object. Otherwise fail closed and reconcile through an approved reader.
3. **HTTP 409 Conflict:** this is a concurrent conditional-write conflict,
   not evidence of an existing result. Retry the same conditional put with
   bounded exponential backoff/jitter. If retries are exhausted, do not
   acknowledge; let the queue retry and eventually route the message to its
   configured DLQ.
4. **Timeout or lost response:** the write outcome is ambiguous. Do not
   acknowledge. Replay the same logical job and conditional key: a committed
   first attempt resolves as 412, while an uncommitted one can succeed.
5. **Validation, authorization, or other permanent failure:** create no
   report and do not acknowledge unless a separate durable quarantine record
   has been committed. Otherwise use bounded receive/redrive to make the
   failure visible in the DLQ.

SQS standard queues are at-least-once. A task crash after Bedrock returns but
before the S3 commit can repeat inference, and duplicate concurrent receives
can incur more than one model call. The contract guarantees at most one normal
durable result at the deterministic key, not exactly-once inference or zero
duplicate cost. Bound model tokens, request retries, visibility, and worker
concurrency; expose duplicate, throttling, and DLQ metrics. Acknowledge only
after a successful durable put or the narrowly justified 412 duplicate.

Versioning is recovery support, not immutability. In a versioned bucket,
conditional writes evaluate the current version; a current delete marker can
allow a subsequent conditional create. Deny delete-marker/version deletion to
application, deployment, and routine operator identities; do not configure
result-prefix expiry while retention is unapproved. Keep any break-glass
retention action separately approved, audited, and outside runtime roles. Do
not introduce S3 Object Lock unless Records Management approves the retention
and legal-hold behavior. Sources: [S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html),
[enforce conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes-enforce.html),
[HeadObject permissions](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadObject.html).

Test both code semantics and the deployed principal. Unit tests should make
`head_object` and all report-read calls fail if invoked, then cover success,
412 replay, 409 retry/exhaustion, timeout-after-commit, invalid input, and
DLQ behavior. In a disposable AWS sandbox, verify the actual worker identity
can read only intended inputs and create reports, and is denied report reads,
list, overwrite, and delete after all identity, bucket, endpoint, and key
policies are evaluated. A mock test or IAM simulator result is not deployed
authorization evidence.

### Private managed inference

Trace the application SDK to the specific inference API and privately resolved
runtime endpoint, not the management endpoint. Confirm the selected model or
inference profile and every allowed processing Region before using it; a
caller Region alone does not prove residency. Check the runtime IAM actions
and resource scope for the chosen API, network/endpoint permissions, and both
successful and denied model requests. Treat image pulls, message queues,
operator access and logging as separate private bootstrap/runtime paths.
Keep prompts and outputs out of logs unless data owners approve the handling
and retention. [Bedrock endpoint guidance](https://docs.aws.amazon.com/bedrock/latest/userguide/endpoints.html),
[Bedrock private endpoints](https://docs.aws.amazon.com/bedrock/latest/userguide/vpc-interface-endpoints.html).

## Failure and data behavior


- Trace how an AZ failure affects compute, network paths, state, and dependencies together. A multi-AZ label on one component does not prove workload continuity or regional recovery. [AWS Availability Zone boundaries](https://docs.aws.amazon.com/whitepapers/latest/aws-fault-isolation-boundaries/availability-zones.html)
- Name the exact RDS deployment pattern before asserting failover or read scaling. A Multi-AZ DB instance standby and a Multi-AZ DB cluster have different read-serving behavior. Verify engine, Region, and deployment support when material. [RDS Multi-AZ configurations](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.html)
- Distinguish service availability over a measurement window from recovery after a defined disaster. RTO concerns restoring service; RPO concerns the acceptable recovery-point gap. Include dependent systems, keys, DNS/routing, and operators in the restoration path. [Availability and disaster recovery](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/introduction.html), [recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel13-bp01.html)
- Require a proposed restore/failover exercise that measures elapsed recovery, recovered-data age/integrity, dependency access, and useful application transactions. Record it as planned until executed. A production drill is an operational change, not implied by a design review. [Recovery validation](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel13-bp03.html)

## Queue processing

- Trace receive → business effect → durable result → acknowledgement. SQS standard delivery can repeat. Inspect the crash window between the effect and the durable write even if the queue has deduplication. [SQS delivery behavior](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html)
- Key idempotency by the logical operation, such as charging one invoice. For a separate external effect, check the external service's idempotency scope and lifetime or a reliable status lookup. If its outcome is unknown after a timeout and protection is unavailable or expired, reconcile before retrying. Local uniqueness can protect local writes while leaving the external outcome unknown.
- Size visibility timeouts for processing, bound retry and redrive behavior, and measure oldest-message age against the business deadline. Test duplicate delivery, a timeout after remote success, and a delayed redrive in isolation. Look for one business effect and a durable result that survives replay.
- Before shortening SQS retention, compare the new period with the age of queued messages and the recovery requirement. The change can take up to 15 minutes to propagate and can expire existing messages. Raising retention afterward cannot recover messages already deleted. [SQS queue attribute changes](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/APIReference/API_SetQueueAttributes.html)

For Lambda/SQS, make the source queue visibility timeout at least six times the function timeout plus the maximum batching window, if configured. Bound event-source concurrency by available reserved function concurrency and account for other event sources. Lambda's service-managed mapping polls SQS; do not confuse this with the handler's VPC data path. For partial batch handling, enable `ReportBatchItemFailures` and return failed message IDs. Check replay/idempotency, mixed success/failure, and eventual DLQ redrive separately. Test the handler locally and leave live retry behavior unverified until observed. See AWS guidance on [event source setup](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html), [scaling](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-scaling.html) and [error handling](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html).

For a VPC-attached Lambda function, separate workload permissions from the permissions Lambda needs on the function execution role to create and manage Hyperplane ENIs. Do not assume a service-linked role substitutes for them. If the required AWS VPC attachment permissions conflict with a no-wildcard-resource rule, flag the conflict in the first decision summary and HOLD deployment: ask for an approved, documented exception or a different design. Do not quietly attach a broad managed policy or omit required actions and call the project deployable. Evaluate the [AWS VPC permissions and function-code deny guidance](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html#vpc-permissions) and preserve permissions needed for lifecycle and cleanup.

## Acceptance evidence

Use the brief's SLO/window, load, latency, RTO/RPO, retention, and boundary requirements. Define a check and evidence for each: request success/latency under specified load, denial of an unauthorized principal, failed access across a forbidden data boundary, recovery from a dated restore point, or backpressure and duplicate-job handling. Document unprovided thresholds as decisions for the owner; do not invent an agreement.

Identify quota headroom, service/Region prerequisites, and priced usage as verification dependencies. Avoid promising that a design meets a contractual SLA, a monetary ceiling, or a compliance regime from an architecture diagram alone. If a current fact cannot be checked, provide a conditional design and state which decision depends on it.



## Queue worker shutdown and replay

Trace the task stop signal, worker entrypoint and receive lease. The signal
handler only records a stop request. Do not start a new poll or expensive
step once it is recorded; exercise the race where the current long poll
returns a receipt after the signal. Acknowledge only after a committed
conditional write or verified same-job replay. If a write is ambiguous,
let visibility expire and reconcile by the stable key without granting
result reads, queue visibility changes, or receipt purging just for
deployment. Distinguish socket read/connect settings from an end-to-end
deadline; compare the external stop budget, queue visibility, retries and
max receive count. Deployments that interrupt leases consume deliveries and
can change DLQ behavior, so verify this under a controlled rollout.

See [ECS task stopping](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_StopTask.html)
and [SQS visibility](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html).

## Replica floor and rollout capacity

Translate an HLD's minimum healthy capacity and maximum task/model concurrency into both steady-state and replacement constraints. ECS rolling deployment uses `ceil(desiredCount × minimumHealthyPercent / 100)` and `floor(desiredCount × maximumPercent / 100)`. Check **every permitted desired count**, including the autoscaler minimum and maximum: the planned healthy floor must meet the requirement, a replacement must have a free slot or be allowed to stop at least one old task, and running/pending overlap must remain under the approved ceiling. A desired count of two with 50% minimum allows a planned one-task dip; 100%/100% can deadlock; 100%/200% at an autoscale maximum of 20 can temporarily allow 40 tasks. Do not silently relax a floor, spend ceiling or model quota to make rollout work.

Choose the simplest feasible budgeted configuration. For example, when the requirement is **at least two** tasks and **at most 20**, a steady/autoscale minimum of three with minimumHealthy=66 and maximum=100 permits bounded stop-first replacement while preserving a planned floor of at least two for desired=3…20. It intentionally pays for an extra steady task. This is an example, not a universal preset: obtain owner acceptance of cost and throughput choices and test the actual provider configuration and deployment controller. If exact constraints are infeasible, mark a deployment blocker instead of asserting availability.

For an in-place upgrade, verify effective desired count has entered the safe
range before changing the image/configuration; a Terraform ignored
`desired_count` is not proof that changing the autoscaling minimum took
effect. Separate the capacity-only adjustment from workload rollout when
that ordering matters.

Add an independent assertion on the delivered configuration or resolved plan, exhaustively checking the supported count range and mutation-testing the old failure. Verify controller strategy, autoscaler ownership, availability-zone placement, shutdown/drain and health signals separately. ECS automatic Availability Zone rebalancing requires surge; do not combine it with a 100% maximum. If using bounded stop-first replacement, make rebalancing behavior explicit and verify observed spread as an independent acceptance gate. These arithmetic checks are not a guarantee against an AZ outage, failing processes, depleted IP/quota capacity, or out-of-band scaling. Distinguish the planned replica floor from observed healthy processing capacity. A worker enable/disable flag may mean destruction rather than pause: show exact plan effects and protect routine rollback/pause from accidental service or data retirement.

Sources: [ECS deployment configuration](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_DeploymentConfiguration.html), [ECS task replacement](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-type-ecs.html), [AZ balancing](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-rebalancing.html).
