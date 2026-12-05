---
name: gcp-workload-design
description: Use to design, implement, or review a Google Cloud workload such as Cloud Run with Cloud SQL or Shared VPC. Resolve project ownership, workload identity, location, and recovery. Use Terraform for questions limited to plan actions or state.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# Google Cloud workload design

## Scope and choose

1. Identify the workload, owning service project, and requested stage. Extract traffic, consistency, data location, recovery, and operating constraints. Surface conflicting location and recovery requirements before committing to a topology. Compare alternatives only where a requirement changes the decision. Cite evidence or the gap for each finding.
2. Map human, deployment, runtime, and platform service-agent identities to exact resources and grants. For Shared VPC, identify the host project and subnet, execution project, runtime service account, Cloud Run service agent where applicable, and grant owner. For Direct VPC egress, do not confuse the workload runtime identity with the Cloud Run service agent that needs to attach to the shared network; check the [Shared VPC service-agent permissions](references/decision-checks.md#cloud-run-direct-vpc-egress-with-shared-vpc). Do not widen the runtime identity to repair a platform network-attachment grant. Verify placement of primary data, replicas, backups, logs, keys, and dependencies separately.
3. Use [Google Cloud decision checks](references/decision-checks.md) for organization policy, identity, placement, recovery, or billing. Budget alerts do not cap spending. Verify current service support, quota, and pricing where material. If unavailable, name the specific unverified dependency.
4. For [Cloud Run and Cloud SQL](examples/private-cloud-run-api.md), separate ingress, IAM, egress, and database grants. During a traffic split, check [connections across revisions](examples/private-cloud-run-api.md#connection-budget-during-rollout). Regional recovery requires its own evidence for replication lag, write fencing, timed recovery, and data integrity.

## Implement and verify when requested

Use the repository's IaC tool or the user's choice. Deliver the owning diff or complete files by path. Pass project, region, shared network references, and existing service accounts as inputs where applicable. Identify API enablement and cross-project grants as separate owned dependencies. For retention or versioning, explain what remains recoverable and the storage effects.

For an HLD deliverable, map each private path and IAM constraint to a concrete resource and acceptance check (including a denied path). For Terraform, test the exact pinned Google provider schema; if both stable and beta providers are needed, state which resources require each and why. A mock or schema pass does not verify API enablement, effective IAM, DNS or connectivity.

For a live change, confirm principal, project, and location. Review the preview and material IAM, network, data, cost, and downtime effects under the existing gate. Check the changed resource and user path. For a timeout, reconcile operation status or resource state before replaying a write. For an [IAM concurrency conflict](references/decision-checks.md#concurrent-iam-policy-edits), reread the policy. On denied access, ask its owner for the specific evidence. Keep offline work credential-free.

Return the decision or findings, assumptions and open blockers, and measurable acceptance checks with status and owner. Separate SLO, RTO, and RPO. Report only actions actually taken and outcomes observed.
