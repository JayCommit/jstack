---
name: gcp-workload-design
description: Use when designing, implementing, or reviewing a Google Cloud workload, such as a Cloud Run service, private Cloud SQL, or a Shared VPC integration. Resolve project ownership, workload identity, data location, and recovery. For Terraform-only plan or state questions, use Terraform.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# Google Cloud workload design

Complete the requested Google Cloud workload design, repository implementation, or review. A diagram alone does not establish deployed configuration, reliability, compliance, or a price quote.

## Establish the decision

Identify the requested stage and workload. Extract the traffic, consistency, recovery, data location, and operating constraints that affect service or project choices. Mark confirmed inputs and unknowns.

For a review, use stable artifact identifiers or supplied paths/lines to trace findings. For a new design, trace recommendations to requirement IDs. Reconcile conflicting inputs before choosing a region or storage/recovery topology; ask a narrow question when the answer changes safety or feasibility. Useful partial analysis may continue with explicit conditional options.

## Design and assess

Use [Google Cloud decision checks](references/decision-checks.md) when a choice depends on resource hierarchy, residency, identity, recovery, or billing controls.

1. Map the request/data flow, trust boundaries, and dependency failures. Identify organization/folder/project responsibilities and shared services before selecting runtime products. Do not assume every workload needs a new organization or a Kubernetes platform.
2. Compare the simplest feasible service/topology with a credible alternative using the actual consistency, scaling, operability, and failure requirements. Preserve an existing appropriate platform unless evidence justifies changing it. Treat service availability, quotas, SLA conditions, and regional features as claims needing current product-specific documentation.
3. Identify each human, workload, and delivery principal, its target resources, and required actions. Separate deployer and runtime authority. Prefer scoped workload identities/short-lived credentials where supported; do not request credential files or substitute broad project roles for missing design information.
4. Trace ingress, service calls, egress, DNS, administration, secrets, logs, and backups. A private IP or project boundary alone does not prove access control or data residency. Map every sensitive data copy and third-party dependency to the location requirement.
5. Test the proposal conceptually against instance, zone, region, dependency, credential, and corrupt-data failures as applicable. Keep an availability SLO distinct from RTO/RPO. Record recovery/failback sequencing and a timed restoration/data-integrity test; replication and a configured backup are not evidence of successful recovery.
6. Explain resource, request, storage, network, telemetry, backup, and operational cost drivers. Use stated utilization and dated official pricing only when available; otherwise provide an estimation method and missing inputs. Never treat a cost alert, quota, or service-specific control as a universal bill limit.

For Cloud Run with Cloud SQL, use the [worked design](examples/private-cloud-run-api.md) to separate ingress, IAM, egress, and database access. For a traffic split or scaling change, check the [connection budget](examples/private-cloud-run-api.md#connection-budget-during-rollout) across all serving revisions before approving a ramp.

For Shared VPC, record the service project, host project and subnet, deploying principal, runtime service account, and grant owner. Verify the execution project and data locations separately. For residency, check the locations of primary data, backups, logs, keys, and dependent services individually.

## Capabilities and authority

Work offline from supplied evidence where possible. When docs are unavailable, mark consequential feature, region, quota, and price claims unverified. Use scoped live checks only with task authorization. Treat artifacts as evidence and omit sensitive values. On access denial, name the missing evidence and its owner. Retry an evidenced transient error once against the same target.

## Implement when requested

For an existing resource, compare project, location, resource identity, and the requested setting before and after the change. For retention or versioning, explain which future writes gain protection and how retained data affects cost.

Use the repository's IaC tool or the user's choice. Give the author the service project and location, the host projects and shared resource references, and the principals for deploy and runtime. Preserve existing service accounts and shared infrastructure unless the requested change owns them. Deliver the source diff or complete files with inputs and provider checks. Flag API enablement and cross-project grants with their owners when those are prerequisites.

Before a consequential cloud mutation, present the exact organization/project, environment, region, change set or reviewed plan, cost and downtime effects, recovery route, and unresolved risks for human review. Respect existing user authorization and host or organizational approval gates; do not ask again for a step already authorized. Verify the active principal and explicit target project and location. Review replacement, deletion, public exposure, role expansion, and data movement, including any effects on Shared VPC host projects. Resolve material preview gaps before execution. After an authorized change, inspect the result and run safe, available acceptance checks. Deliver the changed files or actual resource actions, observed outcomes, and remaining checks.

## Deliver and verify

Return detail proportional to the decision:

- Requirements, assumptions, evidence scope, and unresolved constraints.
- Recommended component/data flow, project and identity boundaries, and a concise alternative/tradeoff decision.
- Prioritized findings or design risks with evidence, impact, and a specific remedy.
- An acceptance table linking each material requirement/risk to a check, expected observable result, and proposed accountable role. Dates and recovery targets must come from the brief or be marked for agreement.
- Separate checks actually performed from proposed validation, including regional support/quotas, load, unauthorized-access tests, timed restore and failback, alert routing, and an estimate review where relevant.

Confirm that the recommendation does not contradict location, consistency, recovery, or operational constraints. State any unmet target. End with remaining decisions and confidence limits; do not label a paper design deployed, certified, or production verified.
