# Azure workload decision checks

Official sources reviewed **2 December 2026**. These are decision prompts for a workload design, not copied Microsoft checklists or a certification assessment. Recheck service-specific facts when applying them; the source review does not verify a customer's deployment.

## Requirements and framework fit

Apply the Azure Well-Architected perspectives to the workload's actual priorities: reliability, security, cost, operations and performance. Record consequential tensions rather than claiming to maximize all of them. A workload architecture should consume the organization's agreed platform boundaries; a missing enterprise landing zone is a separate decision, not an invitation to roll one out.

Source: [Azure Well-Architected Framework](https://learn.microsoft.com/en-us/azure/well-architected/).

## Identity and authorization

For each caller and dependency, distinguish authentication, resource permissions and network reachability. Managed identities can remove application-managed credentials for supported Entra-authenticated dependencies; check both ends of the integration. Decide whether identity lifetime and reuse fit a system-assigned or user-assigned identity. Keep human administration separate from runtime identity.

Prefer the narrow role and scope that satisfy the operation. Azure resource RBAC and Entra directory roles govern different surfaces; neither justifies granting the other. Record data-plane versus management-plane access and any service-specific authorization mechanism. Avoid shared workload identities with unnecessary cross-workload permissions.

Sources: [Managed identities overview](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/overview), [Azure RBAC best practices](https://learn.microsoft.com/en-us/azure/role-based-access-control/best-practices), [Azure and Entra role boundaries](https://learn.microsoft.com/en-us/azure/role-based-access-control/rbac-and-directory-admin-roles).

For a container-scoped Blob identity, match the actual data actions to the contract. Storage Blob Data Contributor includes read and delete, so a write-only requirement needs narrower rights or an explicit approved exception. For Terraform, verify container management attributes and the exact ARM scope with the selected AzureRM schema before pinning the version. Keep authorized read/write and intentionally denied data-plane probes separate from static role declarations. [Azure Storage built-in roles](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/storage).

For private Blob storage, identify how Terraform creates the container:
ARM control-plane resource versus Blob data-plane operation. A data-plane
runner needs the same private DNS/routing and authorized Entra access after
public access/shared keys are disabled. Do not silently allow public access
or use account keys to bootstrap it. Confirm the exact module or provider
implementation and separate platform creation permissions from writer rights.

Apply the same checks to a private Queue, not only Blob. With provider
releases that create queues over the data plane, either use a reviewed ARM
resource path or establish private DNS, network and the deployment identity's
Queue permissions before Terraform first calls that API; never assume
resource-parent creation makes the endpoint ready. For a role assignment,
use the queue's exported ARM `resource_manager_id` where the selected
AzureRM release exports it, not a queue URL in `id`. Check the exact
[AzureRM queue release interface](https://github.com/hashicorp/terraform-provider-azurerm/blob/v4.9.0/website/docs/r/storage_queue.html.markdown#attributes-reference)
and how it obtains authorization. Keep the runtime's message roles separate
from Terraform queue provisioning. For a network-integrated app environment,
verify its required infrastructure subnet and delegation independently from
the private endpoint subnet; pass a real workspace ID where a workspace is
required, not a DNS zone ID.

For a **create-only** block-blob writer, verify the exact client operations at
the chosen upload size and settings. For single-request Put Blob, Microsoft
lists `Microsoft.Storage/storageAccounts/blobServices/containers/blobs/add/action`
for creating a new block blob; `.../blobs/write` grants create **or overwrite**.
Do not add `write` for a client choosing staged or multipart operations without
an approved design change. An application precondition is useful but not a
replacement for the authorization boundary. Check inherited data roles and
test new key success, repeat-key denial and list/read/delete denial from the
writer network using the actual identity. [Put Blob authorization](https://learn.microsoft.com/en-us/rest/api/storageservices/put-blob#authorization).


## Network and data boundaries

Map client, administrator and service-to-service paths, including name resolution and outbound traffic. A private endpoint supplies private connectivity to a supported resource; it does not prove that public access is disabled, that the client resolves the intended endpoint, or that application authorization is correct. Check the service's public-access settings, DNS integration, connection approval and permitted subresources when that design is needed. Validate from an allowed client and an intentionally disallowed path.

Source: [Azure private endpoints](https://learn.microsoft.com/en-us/azure/private-link/private-endpoint-overview).

## Private managed inference

Verify the exact Azure resource kind and inference client. Foundry and Azure
OpenAI resource kinds can use different private DNS zones; resolve the
ordinary service name from the real workload path and confirm that it reaches
the approved endpoint. Check the identity selected by the runtime and the
role required by the inference operation, not an account key or a portal
administrator role. When a suitable data role is only enforceable at account
scope, explicitly isolate the workload in a dedicated account or HOLD the
broader grant. Verify deployment type, processing geography, model version,
quota and safeguards separately; local stubs do not establish any of them.
[Foundry private networking](https://learn.microsoft.com/en-us/azure/foundry/how-to/configure-private-link),
[Foundry Tools virtual network guidance](https://learn.microsoft.com/en-us/azure/ai-services/cognitive-services-virtual-networks).

## Region, availability and recovery

Check the selected Azure cloud, exact service/tier, region and zone support together. Regions differ in resiliency options; do not infer replication, automatic failover, capacity or data-location compliance from a region pairing or service name. For data-location requirements, account for failover, backups, logs and service-specific data handling rather than selecting a primary region alone.

Source: [Azure regions overview](https://learn.microsoft.com/en-us/azure/reliability/regions-overview).

Express SLOs through user-facing indicators and a measurement window. RTO bounds acceptable outage; RPO bounds acceptable lost data measured in time. Provider SLAs describe contractual service terms, not demonstrated end-to-end workload performance. Obtain targets from business requirements and flag disagreements.

Source: [Define reliability targets](https://learn.microsoft.com/en-us/azure/well-architected/reliability/metrics).

For each critical dependency, specify the outage or data-loss scenario, activation decision, recovery sequence, required access, data reconciliation and failback. Replication alone does not establish recovery from accidental deletion or corruption. Require timed restore evidence and recovered-data checks against the agreed targets; distinguish a planned drill from a completed one. Include people, runbooks and external dependencies in the recovery path.

Source: [Disaster recovery strategy](https://learn.microsoft.com/en-us/azure/well-architected/reliability/disaster-recovery).

## Cost and operability

Make costs traceable to quantities such as compute duration, storage growth, requests, logging, backup retention and cross-region/outbound data. Account for the cost and maintenance of resilience controls. Do not invent a quote, discount or savings percentage; list the missing usage and commercial inputs, and the dated pricing calculation needed. State how load, failure, restore and rollback checks demonstrate the chosen design meets its requirements.

Framework context: [Azure Well-Architected Framework](https://learn.microsoft.com/en-us/azure/well-architected/).

## Deployment preview

For a change to an existing resource, edit its owning declaration. Incremental ARM deployments reapply the declared resource properties. Omitting a non-default property can reset it. Recover the full desired declaration before treating an excerpt as deployable. A Bicep `existing` declaration only references a resource. [Deployment modes](https://learn.microsoft.com/en-us/azure/azure-resource-manager/templates/deployment-modes)

Compile Bicep locally when supported. For authorized ARM what-if, use the intended artifact, scope, mode, and parameters. Inspect short-circuited evaluation and material `Ignore` or `Unsupported` entries. Compare noisy changes with the current property and evaluated inputs. After deployment, check the setting and the affected client path. [ARM what-if](https://learn.microsoft.com/en-us/azure/azure-resource-manager/templates/deploy-what-if)

## Azure Container Apps private ACR image pulls

Test three independent gates: Container Apps must select the intended attached identity in its registry configuration; ACR must authorize that identity in its configured role-assignment mode; the Container Apps environment must resolve and reach the private endpoints. An existing role assignment does not prove the other two.

- For legacy permissions, scope `AcrPull` to the registry for the pull identity; for repository ABAC, use the repository reader role and verify any condition covers the image. Check ARM audience token support. Keep publish and runtime identities separate; don't add push permission to solve a pull.
- Private Link requires Premium ACR. Check from the Container Apps environment's VNet path, not just the portal: registry and data-endpoint DNS answers, private endpoint state, routing and firewall requirements. Hub peering or a hub zone link alone proves neither resolution nor connectivity. An environment on the default Azure network cannot reach a resource exposed only by a private endpoint; plan the required VNet integration.
- Separate the pipeline path. Microsoft-hosted Azure DevOps agents aren't supported for a private ACR endpoint; use a self-hosted agent with the required network path or another verified publish design. A trusted-services bypass is not evidence that the hosted agent can publish or that the runtime path works.

**Worked diagnosis.** A workload-profile environment in a spoke needs an image from a Premium ACR in a peered hub with public access disabled. A user-assigned identity already has `AcrPull`, but the app also has a system-assigned identity and no evidence shows which identity registry configuration selects. The spoke forwards DNS via on-premises servers. Hold for the exact configured identity and ARM token settings, then from the environment validate private answers for registry and data endpoints and the permitted route. Confirm that the exact revision provisions and starts. Test the publishing agent's path separately. Nothing in this brief establishes a successful pull.

## Azure DNS Private Resolver design and retirement

Inbound endpoints receive DNS queries into Azure; check upstream conditional forwarders using the address. Outbound endpoints send forwarded Azure DNS queries to custom servers via a ruleset. Check ruleset VNet links and private DNS zone links separately. A ruleset-linked VNet doesn't need peering with the resolver VNet for the ruleset itself. Avoid a ruleset loop: don't link a rule pointing at the hub inbound endpoint back to the same hub VNet.

**Worked retirement.** An on-premises resolver forwards Azure private names to the inbound endpoint; a spoke is linked to the outbound ruleset for corporate names. Before deletion, build the consumer inventory and establish replacement DNS with observable tests from both client locations. Migrate the affected consumers and verify their answers. Inventory every ruleset link and endpoint association. A ruleset can serve several VNets and two outbound endpoints on the same resolver. If any consumer still depends on it, preserve it and stop retirement until the DNS owner confirms a tested migration. For a fully retired ruleset, remove its VNet links and the ruleset before deleting the outbound endpoint. Delete the inbound endpoint after its forwarders have moved; delete the resolver only once endpoint children are gone. Don't remove peering speculatively. If a deletion remains active or fails, verify exact resource IDs, operation status and remaining ruleset dependencies; don't stack retries on an in-progress operation. Escalate a stuck operation with its evidence.

Microsoft sources: [managed-identity pulls](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull), [Container Apps networking](https://learn.microsoft.com/en-us/azure/container-apps/networking), [ACR private endpoints](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-private-endpoints), [ACR ABAC roles](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-rbac-abac-repository-permissions), [resolver endpoints and rulesets](https://learn.microsoft.com/en-us/azure/dns/private-resolver-endpoints-rulesets), and [resolver lifecycle](https://learn.microsoft.com/en-us/azure/dns/dns-private-resolver-get-started-powershell). Verify current service and region constraints before relying on the design.

## Azure Functions private network and host storage

For a Functions workload, model separate directions and dependencies rather than drawing one generic private boundary:

- **Inbound to the app:** establish whether callers use a function-app private endpoint or another access restriction. A private endpoint addresses inbound access to that app; it does not create the app's outbound route to a private dependency.
- **Outbound from the app:** identify the exact hosting model and verify that it supports the required virtual-network integration or managed environment path. Route and DNS evidence must be taken from that app path. Do not generalize the networking behavior from another Functions hosting plan.
- **Functions host and content storage:** inventory the configured host storage (for example the `AzureWebJobsStorage` setting), trigger/extension storage, deployment package or container image, any separately mounted Azure Files share, and application data stores. Azure Functions host storage has service requirements; verify the selected account type and the exact Blob, Queue, Table, or Azure Files paths actually used by the runtime and hosting model. A Blob private endpoint alone does not prove that queue triggers, host coordination, file mounts, or deployment paths can reach their dependencies. For Flex Consumption code-package deployments, the package is stored in Blob storage; do not mistake a separately mounted Azure Files share for the deployment content store. If Azure Files is intended as a runtime mount, check its current plan-specific support, mount method, authentication, and file endpoint path.
- **Private route evidence:** for every required subresource, check that the app's actual outbound route and DNS resolve to the intended private endpoint, the endpoint is approved, the storage network policy permits the path, and the chosen credential has the needed data-plane role. If access uses managed identity, verify the extension/host support and each required storage role; don't assume app identity configuration replaces host-storage settings.

A concrete design check: an HTTP-triggered app has an inbound private endpoint and its storage account blocks public access, but the design omits outbound VNet integration and only lists a Blob endpoint. Hold the claim that the app is operational. Ask which plan-specific outbound path is configured and map host, trigger, content/deployment, and data dependencies to their actual endpoints, DNS, and identity. Validate intended and denied paths from the deployed app's network context only when authorized; don't infer reachability from a portal diagram.

Microsoft documents the distinction between inbound private endpoints and outbound VNet integration, that hosting-plan support differs, and the host storage account's Blob, Queue, and Table requirements. Flex Consumption's current guidance distinguishes Blob package deployment from separately mounted Azure Files shares. Recheck the exact hosting model, OS, trigger, storage configuration, and networking support before recommending a concrete deployment: [Functions networking options](https://learn.microsoft.com/en-us/azure/azure-functions/functions-networking-options), [Functions storage considerations](https://learn.microsoft.com/en-us/azure/azure-functions/storage-considerations), [secured storage for Functions](https://learn.microsoft.com/en-us/azure/azure-functions/configure-networking-how-to), and [Flex Consumption hosting](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan).
