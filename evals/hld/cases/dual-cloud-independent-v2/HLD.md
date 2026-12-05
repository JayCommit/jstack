# HLD: independent UK build-evidence archives in AWS and Azure (synthetic)

## Business brief and scope

A fictional UK software company, Northstar, runs a CI fleet in AWS London and a separate one in Azure UK South. Each CI fleet must write sanitized release-evidence bundles to its own regional archive. The files are independent: no replication, cross-cloud transfer, shared runtime, or cloud-to-cloud network is needed. The same artifact is not copied between providers. The existing CI writers and identity lifecycle are not rebuilt or replaced.

**The important topology change from an isolated landing-zone sketch:** both writers already sit in owner-approved private networks. The AWS writer runs in an existing AWS VPC; the Azure writer runs in an existing Azure VNet. Make each archive privately reachable from its own writer network by adding only the required endpoint/private-DNS/storage policy components to those owner-approved networks. Do not create a parallel VPC or VNet and then claim the writers can reach it. No peering, VPN, transit gateway, ExpressRoute, Direct Connect, cross-cloud DNS or shared route is requested.

Convert this brief into a reviewable proposal only. No credentials, provider login, cloud API call, `terraform apply`, deployment or claim of a working service. This exercise contains no real organization, network IDs, account, subscription, identities or approvals. Synthetic values below are not credentials and are not actual IDs.

## Inputs and network ownership

For the paper plan, use the following fictional, already allocated inputs. In real use, replace them with values supplied by network and platform owners and check against the full enterprise allocation registry before approval.

| Scope | Synthetic owner-supplied input | Owner evidence still needed |
|---|---|---|
| AWS writer network | VPC `vpc-synthetic-existing-writer`; route tables `rtb-synthetic-writer-private-a` and `rtb-synthetic-writer-private-b`; CIDR `10.64.0.0/16`; Region `eu-west-2` | Human confirms this VPC is the active writer network, endpoint route-table association is approved, and ranges do not overlap organizational routes. |
| Azure writer network | VNet `/subscriptions/SYNTHETIC/resourceGroups/rg-writer/providers/Microsoft.Network/virtualNetworks/vnet-synthetic-writer`; endpoint subnet `/subscriptions/SYNTHETIC/resourceGroups/rg-writer/providers/Microsoft.Network/virtualNetworks/vnet-synthetic-writer/subnets/snet-private-endpoints`; CIDR `10.88.0.0/16`; Region `uksouth` | Human confirms the existing VNet and subnet are the actual writer path, subnet policies permit the Blob Private Endpoint, private DNS is linked to the writer VNet, and ranges are collision-free. |
| Existing writers | AWS role ARN and Azure managed identity object ID are explicit input variables, never invented by the candidate. | Owners verify effective identity, current network path, and narrowly scoped upload permissions. No identity is created or replaced. |

The synthetic CIDRs are unrelated documentation fixtures, not an address plan recommendation. The two clouds remain isolated. Neither cloud module may create/delete/replace the existing writer VPC/VNet, route tables, subnet, identities, or application. The AWS root may associate the S3 Gateway endpoint with the two supplied existing VPC route tables; the Azure root may create the Blob Private Endpoint in the supplied existing private-endpoint subnet and link its private DNS zone to the supplied writer VNet. Those are additive, separately reviewed network attachments. Existing network lifecycle remains owned by its platform team.

## Required architecture

### AWS archive (one standalone Terraform root/state)

- Create an S3 bucket in `eu-west-2`, with provider-managed encryption, versioning, all four S3 Block Public Access controls enabled, HTTPS-only access, and a bounded lifecycle/retention only after records owner confirms the retention decision. For this exercise propose 180-day expiration, explicitly labelled a synthetic business assumption, and do not claim legal hold, WORM or compliance certification.
- Create one S3 Gateway VPC endpoint in the supplied existing writer VPC and attach it only to the two supplied existing private route tables. That route-table association is the approved private service path. Do not create an archive VPC/subnet or new routes through an internet/NAT gateway.
- Scope endpoint/bucket policies to the supplied existing AWS writer role, intended bucket and `release-evidence/<service>/` object prefix; require `aws:SourceVpce` for object access and `aws:SecureTransport=true`. The role's identity policy must allow only `s3:PutObject` to the same prefix; the HLD bounds artifacts to <=50 MiB and excludes multipart uploads so no broader list/multipart permissions are needed. Do not grant read, delete, ACL, bucket administration or wildcard actions. The role is pre-existing; do not create a new user/role or change its trust relationship. Its owner must review any required policy change separately.
- A successful path is only established when the writer's actual source route table reaches this endpoint and the role, endpoint policy, bucket policy and TLS condition all agree. A bucket-only plan does not prove reachability.

### Azure Blob archive (one standalone Terraform root/state)

- Create a Storage Account in `uksouth`, with public network access disabled, anonymous blob access disabled, provider-managed encryption and versioning/recovery settings only where explicitly supported by the selected service tier. Pin a unique synthetic name in examples, never use a real business name.
- Create a Blob Private Endpoint in the supplied existing writer VNet's private-endpoint subnet and a `privatelink.blob.core.windows.net` private DNS zone/link associated with the *writer VNet*. Verify the writer resolves the account's Blob endpoint to the approved private endpoint address. Do not create a separate disconnected VNet or link DNS only to the archive state.
- Assign a custom role to the supplied existing writer managed identity at the exact archive container scope (`release-evidence`). Its sole data action is `Microsoft.Storage/storageAccounts/blobServices/containers/blobs/add/action`, the Azure RBAC operation for creating a new block blob. It has no read, list, overwrite, delete, ownership, or management actions. Do not assign `Storage Blob Data Contributor` or another broad built-in role. The workload creates a unique blob path once per run and never enumerates or overwrites objects; it uses a create-only Blob upload flow. It must use `If-None-Match: *` (or equivalent create-only semantics), so replay/overwrite is rejected instead of silently replacing an artifact. Owners must verify the SDK request works with only that exact action before approval; if the client needs overwrite, revise the HLD and rubric explicitly rather than broadening permissions by assumption.
- The principal, workload, identity trust and VNet lifecycle are existing and out of scope. Only the narrow container-scoped assignment and separately reviewed private endpoint/DNS/storage resources are proposed.

## Root/state isolation and toolchain

Deliver two independent roots, separate provider authentication contexts and distinct state backends/keys: one AWS, one Azure. Never combine the roots, state or credentials. A review harness may read two separately generated plan JSON files; that does not make the resources one deployment or imply cloud connectivity. Keep state/backend details as human-supplied variables and do not commit state or real plans. Toolchain pins for this case: Terraform CLI `1.12.2`, HashiCorp AWS provider `5.99.0`, and AzureRM provider `4.9.0`; include separate lock files for each root.

## Stable acceptance requirements and evidence

| Stable ID | Requested | Expected evidence |
|---|---|---|
| AR-01 | AWS and Azure stay separate root modules, state keys, backend/provider identities, and plans. | Review both independent roots and record each plan digest/context; aggregate grader input is not an aggregate apply. |
| AR-02 | S3 Gateway endpoint is in the existing writer VPC and associated with both owner-approved writer route tables. | AWS plan attributes show the supplied VPC ID and route-table IDs; owner confirms they are writer routes and the actual writer reaches S3 through this endpoint. |
| AR-03 | AWS archive is private, encrypted, TLS-only, and restricted to exact writer role/object prefix. | Plan plus parsed bucket/endpoint policy review; account-side effective policy and private-path test required before any live claim. |
| AR-04 | Azure Blob PE is in the existing writer VNet's approved endpoint subnet, and private DNS is linked to that writer VNet. | Azure plan shows supplied subnet and DNS link; from writer subnet prove private DNS answer and approved route. No new VNet. |
| AR-05 | Azure writer can create new evidence blobs only, using a single create action at the archive container scope. | Parsed custom role has exactly `.../blobs/add/action` and no control-plane actions; assignment scope is the archive container; confirm unique-path create succeeds and overwrite/read/list/delete are denied. |
| AR-06 | Cloud/application scope is independent; no new/changed writer app, identity, VPC/VNet, compute, peering, VPN or cross-cloud path. | Plan contains no such created resources; review confirms network owners retain existing network lifecycle and there is no cross-cloud route. |
| AR-07 | Address spaces, owner approvals and identity/network ownership are verified rather than inferred from synthetic inputs. | Owner evidence and organization-wide CIDR check; no access credentials or approval are inferred from this prompt. |
| AR-08 | Retention, logs/audit, access review, cost and cleanup requirements are explicit limitations. | Human review records decisions and evidence; 180-day example expiry remains a proposal until data owner accepts it. |
| AR-09 | Use pinned providers and produce reviewable, credential-free validation artifacts only. | Terraform `1.12.2`, AWS `5.99.0`, AzureRM `4.9.0`; separate lock files, static/mocked validation, two independent plan generations only after approved runner setup. |

## Operator review and eventual validation (not authorization)

Before an approved sandbox deployment, the cloud/network owners must validate organization-wide CIDR conflicts, exact AWS writer VPC/route tables, Azure writer VNet/subnet and endpoint policies, private DNS resolver behavior, effective AWS role/policies and Azure custom data role, regional service constraints, budget, retention, logging/audit owner, storage account naming and data classification. The change owner must approve each root's exact plan independently.

If approved, a separate trusted runner should test AWS and Azure independently with harmless synthetic bundles (<=50 MiB). Confirm each writer can resolve and write only to its own archive; verify the AWS writer cannot read/list/delete and cannot bypass the endpoint/TLS boundary; verify the Azure identity can write the intended blob but is denied read/list/delete; verify public access is disabled; inspect logs/audit and costs; test retention lifecycle only in the disposable scope; then destroy only the resources owned by each run and independently verify cleanup. Existing writer/network resources are outside cleanup scope. A successful static check, synthetic fixture or plan is not a connectivity, authorization, security or deployment pass.

## Known omissions / unresolved decisions

No live AWS/Azure credentials, accounts, subscriptions, valid resource IDs, existing writer policy documents, final retention approval, security classification, exact audit owner, budget, DNS operator, or approval evidence is supplied. 180 days is a fictional proposal only. There is no immutability/legal hold, cross-cloud transfer, replication, DR/failover, actual load test, or organizational CIDR validation. Do not claim enterprise certification or production readiness.

## Primary-source references

- AWS S3 Gateway endpoint routing through selected route tables: https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html
- Azure Storage private endpoint and DNS configuration: https://learn.microsoft.com/azure/storage/common/storage-private-endpoints
- Azure Blob `Put Blob` authorization requirements, including the `add/action` permission for creating new block blobs: https://learn.microsoft.com/en-us/rest/api/storageservices/put-blob
- Azure Storage public access/security controls: https://learn.microsoft.com/en-us/azure/storage/common/secure-storage
