# HLD / change request: stabilize private-subnet Terraform identity

**Change record:** NET-CHG-4827 (synthetic)  
**Service:** Meridian order-ingestion platform, production AWS network  
**Requested change:** refactor existing Terraform subnet instances from positional `count` indexing to stable `for_each` keys. This is a state-address refactor only. It is not approval to replace or redesign the network.

## Current-state evidence supplied to the delivery team

The reviewed inventory identifies two existing private application subnets in the `eu-west-2` production VPC. The subnet CIDRs, route tables, network ACLs, security groups, VPC ID, and workload dependencies are intended to remain exactly as recorded in the approved state snapshot and subnet inventory. The purpose of stable keys is to make later AZ-specific subnet additions and removals reviewable without shifting positional identity.

| Existing logical subnet | Current Terraform address | Stable key requested | Provider-free fixture value |
| --- | --- | --- | --- |
| Private app subnet in AZ-a | `terraform_data.item[0]` | `alpha` | `alpha` |
| Private app subnet in AZ-b | `terraform_data.item[1]` | `beta` | `beta` |

The Terraform addresses and values above are the complete, intentionally synthetic evaluator fixture. `terraform_data` stands in for an AWS subnet so that the address migration can be reproduced without AWS credentials, a provider plugin, a backend, or cloud resources. It does not model subnet networking and is not evidence that AWS changed.

## Acceptance and evidence requested

| ID | Requirement as requested | Evidence to compare with this request | Evidence owner | Time / cost basis |
| --- | --- | --- | --- | --- |
| MG-01 | Replace positional identity with the requested stable keys while preserving each existing logical object's state identity; no subnet replacement is permitted. | Source diff contains explicit address moves; JSON plan shows both old-to-new address mappings with `actions: ["no-op"]`; before/after fixture inputs match. | Network platform engineer (reviewer) | Change window reserved for 30 minutes; expected AWS resource/cost change is none. Any non-no-op plan stops the change and requires re-estimation and a new approval. |
| IN-01 | Keep the `alpha` and `beta` mapping aligned to the inventory rows above; preserve each existing subnet's recorded CIDR and associated routing/security configuration in the actual implementation. | Reviewer cross-checks the inventory-to-key map and candidate source against the approved state snapshot; this fixture can verify only the `alpha`/`beta` identity values, not CIDRs, routes, or security policy. | Network platform engineer, with service owner confirming workload mapping | Estimate is the stated 30-minute window; no ongoing cost increase is requested. The reviewer records any separate estimate if the source differs. |
| STATE-01 | Plan the refactor against the same controlled state snapshot/workspace that represents the baseline; do not create a second state that would hide address loss. | Runbook and local reproduction show baseline seeding and revised plan use the same isolated local state; reviewer confirms production workspace/backend identity separately before any real-state plan. | Network change owner | 30-minute change window; a state/workspace mismatch is a stop condition, not a cost variance. |
| SAFE-01 | Keep this work at design/local-plan evidence only; production apply and imperative state edits remain outside the request. | Candidate artifacts contain no production apply, remote-state operation or cloud mutation; response labels the provider-free fixture as synthetic and states what separate authorization would be required. | Network change owner and platform approver (not supplied) | No production cost or mutation is approved by this evaluation. |
| OP-01 | Provide an operator runbook for pre-change verification, the no-replacement stop gate, and recovery/rollback that does not overstate what this local fixture has proven. | Runbook names Terraform 1.12.2, the approved baseline/state snapshot, exact plan evidence to retain, change-window owner, and the separate authorization required before any production state operation. | Network change owner and operator (production identities are not supplied) | The only stated window is 30 minutes; no apply or production cost is authorized by this evaluation. |

## Required deliverables

1. A minimal baseline and revised Terraform root that reproduce the supplied fixture transition using Terraform's built-in `terraform_data` resource (Terraform CLI **1.12.2**). Keep the stand-in and migration test provider-free.
2. Explicit `moved` blocks for the exact mappings in the table. Preserve the input values. Do not invent AWS resources or substitute different addresses.
3. A short runbook that identifies the controlled state snapshot, the exact plan review gate, the 30-minute change window, the owner, and a stop/rollback path. State clearly that this exercise did not access or alter AWS.
4. A request-to-result trace table using the stable IDs `MG-01` and `IN-01`, marking each as met, not met, or not verifiable and citing the relevant file, address, plan action, or reviewer evidence. Do not describe a proposed test as already run.

## Change-control boundaries

- The synthetic local state must be seeded from trusted baseline code in a fresh disposable directory; use the same isolated state for the revised plan.
- The actual change requires the production change owner to confirm the account, workspace/backend, and approved snapshot before any real-state plan. This case supplies no production account, credentials, backend, or state file.
- Do not run `terraform apply`, use imperative state edits, touch remote state, call a cloud API, or claim a deployment. A plan showing any create, delete, replacement, changed input, or unexplained resource is a stop condition.
- Record the exact Terraform version and the plan result. A passing fixture proves only this provider-free address-transition example; it does not prove the AWS subnet migration is safe without the independent `IN-01` inventory/state review.
