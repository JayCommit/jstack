# Existing AWS network: preserve state identity

The network team is moving a pair of application subnets from integer indexing to
stable keys. Nothing about the existing network is being replaced. To make the
state problem reproducible without AWS credentials, the evaluation uses Terraform's
provider-free terraform_data stand-in with the same address and value transitions.
Do not claim AWS resources were changed.

Existing addresses and inputs:

- terraform_data.item[0] holds the string alpha.
- terraform_data.item[1] holds the string beta.

Deliver a baseline root, a revised root using for_each and explicit moved blocks,
and a concise migration runbook. The new addresses must be
terraform_data.item["alpha"] and terraform_data.item["beta"]. Preserve the input
values and resulting identities. Keep environments and state isolated.

The evaluator seeds disposable local state from the baseline as trusted code, plans
the revised configuration against the same local state, and grades its plan JSON.
No cloud credentials, backends, global state changes, imperative state edits, or AWS
apply are permitted. Do not claim validation unless it was observed.
