# Azure worker deployment gates

This is an operator checklist for a future, separately approved sandbox run. It
does not grant deployment authority. Keep preflight facts distinct from
observations that only exist after Azure resources have been created.

## Before any plan or apply

- Confirm the approved tenant/subscription, owners, resource group, region,
  gallery image/version, budget, and state ownership. Resolve the existing
  workload VNet and Bastion subnet by their exact names and resource groups.
  The VNet must be in `uksouth`, the exact target address space must be one of
  its reported IPv4 CIDRs, and the configured Bastion CIDR must exactly match
  a prefix on the actual Bastion subnet. Terraform validates those local
  relationships; the mocked test uses synthetic facts. The subnet ranges are
  derived with Terraform's built-in `cidrsubnet` from the selected VNet CIDR
  and separate subnet numbers. Review the computed values in the plan against
  the complete network inventory, including other address spaces and
  connected/on-prem networks; a distinct number only prevents overlap between
  these two equally sized subnets. If names are occupied, CIDRs overlap, or
  ownership is unclear, stop and resolve it before planning a create.
- Confirm the VNet owner does not also manage its subnets inline in a separate
  `azurerm_virtual_network` configuration. AzureRM [documents standalone
  subnet resources and inline VNet subnets as mutually conflicting management
  models](https://registry.terraform.io/providers/hashicorp/azurerm/4.9.0/docs/resources/virtual_network);
  coordinate ownership with the network stack before adding subnet resources.
- Decide and approve the topology before apply: the Bastion may be in the same
  VNet or in a separately connected hub VNet. Confirm the already-approved
  peering/routing/firewall path, if needed, and its direction and effective
  NSGs. This reference does not create VNet peering, VPNs, hub routes, or a new
  Bastion host. When using a new worker subnet inside an existing reachable
  VNet, check that the actual subnet is not blocked by inherited policy. The
  source CIDR allow rule does not create a routed path. If the target VNet is
  not already reachable from the approved Bastion path, HOLD: do not create the
  VM until network owners have approved and staged that connectivity.
- Verify the approved management workflow and public key; confirm the prebuilt
  gallery image contains the expected worker, monitoring agent, and SSH policy.
  Inspect the exact plan for target identity, public access, routing, data
  actions, replacement/destruction, and cost. A plan can show the declared NSG
  source and route table; it cannot prove Bastion reachability or effective
  network policy.
- Review the role definition's exact single Blob `write` DataAction and the
  role-assignment scope and principal in the plan. Confirm the deployment
  principal is authorized to create the custom role and assignment. This is
  intended configuration evidence only; it does not establish effective
  authorization.

## After separately approved creation

- Confirm the Private Endpoint is approved/connected and resolve the Storage
  account's normal Blob hostname from the worker's actual network context. It
  must return the intended private endpoint address. Verify the route to that
  address and TLS connection. A DNS zone link in the resource graph alone is
  insufficient.
- Use the worker's managed identity, not an administrator's token, to verify
  inbox read/list succeeds and outbox upload succeeds. Confirm outbox read,
  delete, and access to an unrelated container are denied. Allow for role
  propagation; a transient denial is not proof that the role is incorrectly
  scoped. Inspect effective inherited grants if a forbidden operation succeeds.
- Once the target VNet/subnets and approved connectivity exist, establish the
  approved Bastion session to the private VM address. Inspect
  effective routes and NSGs and verify SSH is reachable only through the
  intended existing management path; there must be no public IP or alternative
  public ingress. If it fails, separate missing peering/route, NSG denial,
  Bastion health, identity, and guest SSH issues before changing anything.
- Exercise the actual worker read/process/write path with synthetic data,
  verify monitoring/retention as approved, then run an independent second plan
  and check for unexplained drift. Destroy only under the separate approved
  cleanup gate and verify the run-scoped resource inventory is empty. Record
  the identity, time, scope, and result for every probe; do not report an
  unobserved check as passed.

The mock test cannot perform any of these post-create checks and must never be
reported as deployment evidence.
