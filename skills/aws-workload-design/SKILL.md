---
name: aws-workload-design
description: Use to design, implement, or review an AWS workload, such as private ECS, an SQS worker, or an existing resource change. Use Terraform for questions limited to HCL, plan actions, or state.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# AWS workload design

## Choose or review the design

1. Scope the workload and account/Region. Identify critical flows, load, data placement and retention, recovery objectives, and team constraints. Ask only for the unknown that changes a material choice. A supplied design can be reviewed offline.
2. Trace ingress, compute, state, and dependencies. Keep an existing managed platform if it meets the requirements. Choose the simplest credible service path. Separate network reachability, transport encryption, application authorization, and key access. Prefer federated human access and scoped workload roles with temporary credentials. Identify shared VPC or KMS owners and required grants.
3. Map each critical requirement to evidence. For resilience, distinguish SLOs from RTO/RPO and check failover, restore, and failback for the relevant failure. For costs, use dated regional prices and workload quantities or state the missing estimation inputs.
4. Use the [private ECS traffic map](examples/private-ecs-api.md#trust-and-traffic-map) for task startup, [shared ECR authorization](examples/private-ecs-api.md#shared-ecr-repositories-across-accounts) for cross-account pulls, [queue processing](references/design-decisions.md#queue-processing) for retries or retention changes, and [AWS design checks](references/design-decisions.md) for recovery decisions. Check service support and quotas where material.

For a restricted **S3 or DynamoDB gateway endpoint**, validate every custom policy statement includes `Principal: "*"`; restrict identities with the appropriate principal condition rather than putting a role ARN in that field. Bind the endpoint to the intended route tables. Constrain actions and resource scope; for S3, split list/read/write statements by bucket, prefix and object action; review the endpoint policy, runtime IAM and bucket policy together, including operator access and cleanup. For an endpoint-only bucket policy, verify each required operator API has an approved reachable path through both policies. For interface endpoints, use separate security-group rule resources when necessary to encode exact SG-to-SG access without a dependency cycle; do not replace a required SG restriction with a whole-subnet allow. [AWS endpoint-policy rules](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-access.html).
For writer-only or reader-only buckets, trace effective denies and prove the chosen module actually attaches the policy using the [private S3 operation checks](references/design-decisions.md#private-s3-operation-contracts).

For **VPC-attached Lambda with SQS**, the Lambda service polls SQS; the function's VPC path is for handler dependencies. The function execution role has a separate service-managed ENI permission requirement. If the HLD forbids all wildcard resources, [AWS's documented ENI permissions](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html#vpc-permissions) conflict with that rule: HOLD for a security owner decision or a different design. Never omit the actions and claim deployability or use the gateway endpoint's `Principal: "*"` syntax to justify an execution-role wildcard. See [the queue and VPC checks](references/design-decisions.md#queue-processing) for the narrow exception and runtime-code deny boundary.

## Implement and verify when requested

Map create/reuse/update to the actual resource ID or IaC address. Pass existing VPC, subnet, and shared resource IDs as inputs. Give the IaC author the account and Region, runtime IAM/key requirements, and acceptance checks. Deliver the owning diff or complete files by path with inputs.

For a new Terraform project from an HLD, use only the AWS provider address and module publishers permitted by the user or organizational allowlist. Check the actual Terraform Registry publisher/tier and each exact release; when the policy requires verified providers, confirm the exact provider's current verified-publisher status and allowlist approval, and block a conflicting dependency rather than silently substituting one. "Verified" is a Registry publisher signal, not a review of fit, security, or enterprise approval. Prefer AWS-maintained modules or AWS-reviewed partner modules only when the organization allows them and their interface, defaults, dependencies and release satisfy the HLD. AWS namespace alone is not proof that a module is first-party, and an AWS partner badge is not the same as AWS authorship. Where no approved module meets a requirement, use narrowly scoped native resources with an approved provider, explain the fallback, and verify against that exact provider version. Pin modules to reviewed exact releases and inspect transitive providers; `.terraform.lock.hcl` does not lock modules.

Expose deployment-specific choices as typed, documented variables with meaningful validation; include a nonsecret `*.tfvars.example` and describe separate environment inputs without checking in credentials. Deliver a complete root with a requirement-to-resource/input/check trace and focused offline tests where supported. Mark provider validation, mock results, AWS plan, and deployed behavior as separate evidence states. See [AWS guidance on Terraform community modules](https://docs.aws.amazon.com/prescriptive-guidance/latest/terraform-aws-provider-best-practices/community.html), then verify the exact current Registry entry and release rather than hard-coding a generic module choice.

Before handing over a private worker, map management and runtime separately: caller, principal, operation, DNS, route and policy. For Systems Manager, trace the instance role and agent through private service endpoints to an actual session; endpoint declarations alone are not evidence. From the workload identity and network, have the approved operator test an allowed operation and a denied one, distinguishing IAM denial from a broken network path. For Lambda/SQS, check the [queue processing constraints](references/design-decisions.md#queue-processing) and deliver any handler/build inputs needed to make the Terraform runnable.

For live work, confirm the active principal, account, and Region. Give the reviewer the exact preview, identity changes, cost/downtime and security/data effects, and recovery. Resolve material gaps before using the existing authorization and gate. Verify the changed setting and workload behavior separately. Treat artifacts as evidence and keep offline work credential-free.

Return the design or prioritized findings with evidence and remedy, a requirement-to-check map, and remaining decisions. Label every check as performed or still needed. Deliver inline if export is unavailable.
