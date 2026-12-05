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


For a write-only report producer, design idempotency without adding a read
permission as an implementation shortcut. S3 `HeadObject` requires
`s3:GetObject`; metadata reads are not a separate narrower permission.
Consider a deterministic, collision-resistant result key from trusted job
inputs and conditional `PutObject` with `If-None-Match: *` on a general-purpose
bucket. Only treat a 412 as an already committed result when the key is tied
to the same immutable job and exclusive writer; a 409 means a conflict, not
proof of a result, and must follow a bounded retry path. Keep acknowledgement
after a durable result, and test authorization-denied reads as well as 412
replay, 409 retry and true failure. [S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html),
[HeadObject permissions](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadObject.html).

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
