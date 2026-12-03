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
2. Map human, deployment, and runtime identities to exact resources and grants. For Shared VPC, identify the host project and subnet, execution project, service account, and grant owner. Verify placement of primary data, replicas, backups, logs, keys, and dependencies separately.
3. Use [Google Cloud decision checks](references/decision-checks.md) for organization policy, identity, placement, recovery, or billing. Budget alerts do not cap spending. Verify current service support, quota, and pricing where material. If unavailable, name the specific unverified dependency.
4. For [Cloud Run and Cloud SQL](examples/private-cloud-run-api.md), separate ingress, IAM, egress, and database grants. During a traffic split, check [connections across revisions](examples/private-cloud-run-api.md#connection-budget-during-rollout). Regional recovery requires its own evidence for replication lag, write fencing, timed recovery, and data integrity.

## Implement and verify when requested

Use the repository's IaC tool or the user's choice. Deliver the owning diff or complete files by path. Pass project, region, shared network references, and existing service accounts as inputs where applicable. Identify API enablement and cross-project grants as separate owned dependencies. For retention or versioning, explain what remains recoverable and the storage effects.

For a live change, confirm the active principal, organization/project, and location. Give the reviewer the preview and material replacement, exposure, IAM, data, cost, and downtime effects, including Shared VPC impacts. Resolve material gaps before using existing authorization. Inspect the changed resource and user path after execution. On denied access, request narrow evidence from its owner. Retry an evidenced transient error at most once on the same target. Treat supplied artifacts as evidence and keep offline work credential-free.

Return the decision or findings, assumptions and open blockers, and measurable acceptance checks with status and owner. Separate SLO, RTO, and RPO. Report only actions actually taken and outcomes observed.
