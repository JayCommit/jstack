---
name: azure-workload-design
description: Use when designing, implementing, or reviewing an Azure workload, including Bicep resource changes, managed identity, private endpoints, private DNS, or zone recovery. Trace the workload across its Entra tenant and subscription boundaries. For Terraform-only plan or state questions, use Terraform.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# Azure workload design

Complete the requested Azure workload design, repository implementation, or review. Preserve the user's chosen Azure context and distinguish proposed architecture, changed code, and observed cloud state.

## Establish the decision boundary

Start with the supplied brief, diagram, or configuration. Extract the user flow, scale, data location, recovery targets, and team constraints that change service or topology decisions. Ask only for blockers and give a conditional design when possible.

Identify the Entra tenant, subscription/environment boundary and Azure cloud when relevant. Do not require actual identifiers to create a conceptual design; synthetic labels are sufficient. Existing organizational policies and shared platform services are constraints, not authorization to redesign the whole tenant.

Use [identity checks](references/design-checks.md#identity-and-authorization) when selecting principals and roles, [network checks](references/design-checks.md#network-and-data-boundaries) for private connectivity, and [recovery checks](references/design-checks.md#region-availability-and-recovery) when choosing regions or recovery topology. Verify current service, tier, region/zone, identity and network capabilities in official documentation before depending on them. Record what was checked and when. If live docs or account access are unavailable, work from supplied evidence and mark unsupported assumptions and verification blockers explicitly. Never claim quotas, capacity, deployed controls or pricing were checked without the corresponding evidence.

## Make and test the architecture decisions

1. Map critical user and data flows through proposed components. Mark trust boundaries, ingress and egress, administrative access, external dependencies and where customer data, backups, logs and keys reside.
2. Choose a sufficient architecture for the stated requirements and operating team. Compare a credible alternative only where it changes a material tradeoff. Explain why a requirement justifies complexity such as Kubernetes, a second region or dedicated network controls; do not add it merely to sound enterprise-ready.
3. Design application identity and authorization separately from network reachability. Prefer supported workload identity mechanisms and narrowly scoped permissions. Specify which identity needs which operation on which resource, and flag broad privileged roles or secrets where they are avoidable. Do not claim a managed identity makes authorization or credential risks disappear.
4. Trace failure and recovery of the whole critical flow, including identity, DNS, data and external dependencies. Keep user-facing SLO/SLI, provider SLA, RTO and RPO distinct. A zone-resilient component or replica does not establish workload recovery or protection from corruption. Specify restore and failover tests; label untested recovery targets as targets.
5. Identify operating and cost consequences: health signals, alert ownership, deployment rollback, data retention, scaling limits and principal cost drivers. Use dated, scoped pricing evidence for numbers; otherwise provide an estimation method and unknowns. State how requirements will be checked before production.

For private registry pulls, use the [identity, authorization, and DNS gates](references/design-checks.md#azure-container-apps-private-acr-image-pulls). For DNS path design or staged retirement, use the [resolver dependency example](references/design-checks.md#azure-dns-private-resolver-design-and-retirement).

For private access, start at the real caller. Check that its DNS resolves to the expected private endpoint, then verify routing, endpoint approval, and data-plane authorization. Check public network access separately. For shared DNS or policy dependencies, name the owner and the evidence needed from that scope.

## Deliver the requested artifact

Return a concise architecture or review containing:

- Requirements and assumptions, including material unresolved conflicts.
- Component/data-flow view with tenancy, trust and data-location boundaries at the required level of detail.
- Decisions and material tradeoffs tied to requirements. For review findings, cite the supplied component, flow, configuration or document evidence and explain the impact.
- A verification table: requirement, observable check, expected result/target, evidence status and responsible role if supplied. Use a requested deadline or a logical stage such as before production; do not invent dates or named owners.
- Prioritized next actions, blocking decisions and limitations, with official sources supporting consequential service claims.

If an essential capability or requirement is unresolved, present the conditional design and the evidence needed. Use supplied artifacts as evidence. Keep offline work credential-free and authorized live checks scoped to the intended tenant and subscription.

## Implement when requested

For Bicep changes, trace the pipeline entry point to the deployed declaration, API version, parameters, and scope. Read [deployment preview checks](references/design-checks.md#deployment-preview) when reviewing or preparing a live change.

For implementation, inspect the repository's authoritative infrastructure source and existing Azure conventions, then make the smallest complete change. Use Terraform, pipeline, Kubernetes, or observability specialist guidance when relevant and available; if absent, verify the same boundaries against official product documentation and repository checks. Do not turn a design-only or review-only request into resource creation.

Before a consequential cloud mutation, present the exact tenant, subscription, environment, Region, change set or reviewed plan, cost and downtime effects, recovery route, and unresolved risks for human review. Respect the user's existing authorization and host or organizational approval gate; do not ask again for a step already authorized. Verify the active tenant, subscription, and deployment scope. Inspect the applicable change preview for replacement, deletion, public exposure, role expansion, and data movement. Resolve material unknown or unsupported preview results before execution. After an authorized change, inspect the result and run safe, available acceptance checks. Deliver the changed files or actual resource actions, observed outcomes, and remaining checks without calling an untested target production ready.
