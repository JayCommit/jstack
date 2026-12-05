---
name: azure-workload-design
description: Use to design, implement, or review an Azure workload, including Bicep changes, managed identity, private endpoints and DNS, or zone recovery. Use Terraform for questions limited to plan actions or state.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# Azure workload design

## Scope and choose

1. Identify the workload, critical flow, tenant, subscription, and Azure cloud. Extract scale, data location, recovery, and team constraints. Give a conditional design if a missing fact blocks the final choice. Offline review can use synthetic identifiers.
2. Trace each caller through ingress, service, data, and administration paths. Reuse the established platform where it fits. Separate managed identity selection and effective data-plane grants from network reachability.
3. For private access, start at the actual caller. Check its DNS answer, route, endpoint approval, data-plane access, and the service's public network setting separately. Do not confuse an inbound private endpoint with outbound VNet routing. For Functions, use [Functions network paths and host storage](references/design-checks.md#azure-functions-private-network-and-host-storage) to map the hosting plan, inbound path, VNet egress, and storage dependencies. Use [ACR pull checks](references/design-checks.md#azure-container-apps-private-acr-image-pulls) for private registry bootstrap and the [DNS resolver example](references/design-checks.md#azure-dns-private-resolver-design-and-retirement) for shared forwarding or retirement.
4. Use [Azure decision checks](references/design-checks.md) for identity, service tier, zone support, recovery, or cost. Trace recovery through DNS, identity, data, and dependencies. Require timed restore and application checks for recovery claims. Identify dated pricing and usage evidence or the inputs missing from an estimate.

When a promising AVM release is blocked by an unapproved transitive provider or missing input, check another compatible, maintained release before falling back. Keep the original target and security controls fixed; document the exact blocker and do not ask the user to select the version. Read the selected tag’s provider declarations and transitive module sources directly; search summaries and default-branch docs can describe a different release.

## Implement and verify when requested

Trace Bicep or Terraform to the exact scope, version, and parameters. Map shared resources to existing IDs and owners. Preserve non-default settings when redeploying an existing ARM resource. Deliver a diff against its owning declaration or complete files by path for a new workload.

For a new Terraform project from an HLD, look for a suitable current Azure Verified Module (AVM) before writing service resources. Check the official AVM catalog/docs and exact Terraform Registry release; use an AVM only when its interface and supported behavior meet the stated requirements and its actual provider dependencies are allowed. When policy requires verified providers, confirm each exact dependency's current Registry publisher status and organizational allowlist approval. A source suffix such as `/azurerm` or an Azure-looking namespace does not establish which providers the module uses. Pin the reviewed release, inspect its inputs/outputs and transitive providers, and trace each AVM input to a typed root variable. If no suitable AVM exists or it cannot meet a material requirement, use the smallest native AzureRM/AzAPI resources that can, state the specific missing capability and rationale, and verify against the exact selected provider schema. Do not create or claim a new AVM.

Keep configuration reviewable and environment-driven: expose deployment choices as typed, described variables with relevant validation, use safe defaults only, and provide a nonsecret `*.tfvars.example` plus a documented per-environment `.tfvars` workflow. Make the root's input contract stable and understandable, mapping it into whichever suitable AVM or justified native implementation is selected, so environment files do not need module-internal or resource-specific rewrites. Do not put credentials in tfvars or commit real environment values. Deliver a complete root and trace HLD requirements to its files/resources, inputs and expected checks; distinguish what was locally validated from what needs an Azure plan or deployed readback. Use official [AVM Terraform guidance](https://azure.github.io/Azure-Verified-Modules/usage/quickstart/terraform/) and [AVM Terraform specifications](https://azure.github.io/Azure-Verified-Modules/specs/tf/) as discovery sources, then verify the selected module's exact published release and provider declarations.

For Terraform, verify resource arguments against the exact selected AzureRM schema; formatting is not that check. When assigning an AzureRM custom role, pass the Azure Resource Manager `role_definition_resource_id`, not the Terraform state `id` that can contain a scope suffix. Use the [AzureRM 4.9.0 schema docs](https://github.com/hashicorp/terraform-provider-azurerm/blob/v4.9.0/website/docs/r/role_definition.html.markdown#attributes-reference) as an example and verify your selected version. For a VM with private storage, verify the approved management hop separately from the workload path. From the VM, check private Blob DNS, endpoint routing, the selected managed identity, and exact container-scoped data actions. Check allowed and denied operations; do not assume a named role has write-only permissions or mistake a DNS error for an authorization denial. When write-only is required, use an approved narrower custom role or hold the assignment for the owner; do not substitute Blob Data Contributor. An ARM preview or role assignment does not prove either live path.
For create-only Blob storage or private container bootstrap, use the [Azure identity and authorization checks](references/design-checks.md#identity-and-authorization) before granting operations.

Split the evidence gates: **before creation**, verify existing Bastion/DNS topology and review planned routes, scopes and operations. **After approved creation**, check the new endpoint approval, effective routes, private DNS answers and role propagation. Do not ask an operator to prove a new VM or endpoint works before it exists.

For a live change, confirm tenant, subscription, region, and principal. Use [ARM what-if checks](references/design-checks.md#deployment-preview) for Bicep or the matching saved plan for Terraform. Review replacement, deletion, public access, IAM, and data movement. Resolve ignored or unsupported material changes before acting under existing authorization. Record cost, downtime, recovery, and known gaps for the reviewer. Afterward check the resource and actual client path. Keep offline work credential-free and treat artifacts as evidence.

Return decisions or prioritized findings with sources, an observable check for each material requirement, and open gaps. Distinguish local validation, preview, and observations. Deliver inline if export is unavailable.
