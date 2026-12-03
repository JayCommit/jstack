# Terraform workflow reference

Use this reference only for the relevant task. HashiCorp documentation links were reviewed **2 December 2026**. Terraform CLI, provider, Registry and HCP Terraform features are version-specific; confirm the selected versions and product edition before relying on syntax, options, limits or run behavior. This guide is operational orientation, not an authorization grant.


## Plan, apply, destroy and refresh

A plan compares configuration, state and observed provider data. Record its working revision, variables, backend/workspace, target identity and planning options. `-target`, `-replace`, refresh-suppression and destroy modes narrow/change the operation; require a task-specific reason and disclose the effect. Never add them just to silence a surprising plan. A saved plan is bound to context/state and can be sensitive. Keep it in restricted storage and verify it still matches the intended run.

Applying a saved plan executes its proposed actions; applying without a saved plan creates a fresh plan before execution. A destroy plan is consequential. Preserve the existing user/host authorization and remote approval gates. Do not execute solely because the user asked for code, a plan, review or advice. Before a permitted apply, resolve identity/workspace and plan anomalies and use the task's required gate. Afterward, report the actual run result, partial failures and follow-up plan rather than assuming every operation succeeded.

Refresh-only planning proposes updates to state and root outputs. Applying the reviewed plan records those updates. In a saved-plan JSON review, distinguish observed changes under `resource_drift` from proposed actions under `resource_changes`. An update in the drift list describes an external change that Terraform observed. [JSON plan representation](https://developer.hashicorp.com/terraform/internals/json-format) Drift is a difference to diagnose, not automatically a defect to erase. Compare external/manual changes with intended configuration and operations policy before deciding whether to update configuration or state.

Sources: [plan](https://developer.hashicorp.com/terraform/cli/commands/plan), [apply](https://developer.hashicorp.com/terraform/cli/commands/apply), [destroy](https://developer.hashicorp.com/terraform/cli/commands/destroy), [refresh-only mode](https://developer.hashicorp.com/terraform/cli/commands/plan#refresh-only-mode), [saved plan](https://developer.hashicorp.com/terraform/cli/commands/show).

## Import, state and backend changes

Treat state as sensitive, versioned operational data that maps Terraform addresses to real objects. Never commit raw state/plan artifacts, print secrets from them, edit state JSON, or assume `sensitive` removes values. Confirm backend, workspace, state lineage/serial where available, exact address, provider/import ID semantics, and resource ownership before an import or state change.

- Prefer configuration import blocks where supported when a reviewed, repeatable configuration change fits the workflow. Review the plan for import and unintended follow-on updates/replacements before applying.
- Use `terraform state` subcommands only for their specific, understood task. `state mv` changes address association; `state rm` stops Terraform managing an address without deleting the remote object; neither is a generic repair. State pull/push and `force-unlock` require exceptional diagnosis and a verified recovery/lock owner.
- Backend migration is different from reconfiguration. Confirm source/destination, credentials, locking, workspace mapping and backup/restore procedure before `init -migrate-state`. `-reconfigure` discards remembered backend settings and opts out of migration; do not suggest it as an interchangeable shortcut.
- For a lost/corrupt state, stop writes and determine whether a protected backend version/backup or a controlled import/reconciliation can restore ownership. Do not guess IDs or import objects into a possibly wrong workspace.

Sources: [state](https://developer.hashicorp.com/terraform/language/state), [state CLI](https://developer.hashicorp.com/terraform/cli/commands/state), [import overview](https://developer.hashicorp.com/terraform/language/import), [import command](https://developer.hashicorp.com/terraform/cli/commands/import), [backend configuration](https://developer.hashicorp.com/terraform/language/backend), [backend initialization](https://developer.hashicorp.com/terraform/cli/commands/init).

## Workspaces and multiple environments

First distinguish CLI workspaces, remote HCP/Terraform Enterprise workspaces and provider-level accounts/projects/subscriptions. A CLI workspace is a separate state instance for the same configuration; it is not a security boundary or a substitute for credentials/account isolation. Verify `workspace show`, backend settings, provider aliases, variable sources and identity before any remote operation. Do not switch workspace to locate a resource or change targets until the user/task scope identifies the intended environment.

For independent systems with different access/lifecycle boundaries, consider whether separate root modules/backends or remote workspaces fit the repository rather than making one workspace matrix implicitly authorize cross-environment operations.

Source: [CLI workspaces](https://developer.hashicorp.com/terraform/cli/workspaces), [HCP workspaces](https://developer.hashicorp.com/terraform/cloud-docs/workspaces).

## HCP Terraform and Terraform Enterprise

Determine hostname/product edition, organization/project/workspace, workspace Terraform version, execution mode (remote, local or agent), VCS/API/CLI workflow, variable sets, run triggers, policy checks, run tasks, dynamic credentials and permissions. Treat credentials and settings as sensitive. Remote runs may use stored variables and credentials that local files do not show; CLI output alone may not include all policy/approval context.

Classify run state: queued, planning, planned/policy, cost estimate, awaiting confirmation/approval, applying, applied, errored, canceled or discarded. Review plan details, policy/run-task results and change provenance before characterizing success. Speculative plans, saved plans, auto-apply and policy override have different execution consequences; do not conflate a green plan with an applied run. A cancel request does not prove an in-flight operation was safely rolled back.

Use the user's selected organization/workspace and existing permissions. Do not query other organizations, download state, create tokens/variables, override policy, approve or confirm a run unless that action is part of the authorized task. For permissions or product features that vary by edition/version, say what evidence is missing.

Sources: [CLI integration](https://developer.hashicorp.com/terraform/cli/cloud), [HCP run states](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/run/states), [HCP workspace settings](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings), [run workflow](https://developer.hashicorp.com/terraform/cloud-docs/run).

## Troubleshooting

Preserve the exact command, redacted diagnostic, Terraform/provider/module versions, OS/shell, working directory/root module, init state, backend/workspace and target. Classify before proposing a change:

| Symptom | First evidence to check | Avoid |
| --- | --- | --- |
| Parse/type/unsupported argument | Block/file/line, Terraform version, exact provider source/version/schema | Editing a different resource or upgrading everything at once |
| Init/registry/download/checksum | Source address, lock selection, constraints, network/proxy, cache, package checksums | Deleting the lock file or trusting an unreviewed mirror |
| Provider authentication/authorization | Selected alias, identity source, target account, required action and provider diagnostics | Printing tokens, broadening credentials, switching account blindly |
| Backend/access/lock | Backend hostname/key/workspace, active run, lock ID/owner and backend status | `-lock=false`, deleting remote lock records, force-unlock without proving stale ownership |
| Provider/API/timeout/quota | Resource address, provider request diagnostic, region/API feature/limit, operation progress | Retrying mutations blindly or assuming failure means no partial remote change |
| Plan wants recreation | `change.actions`, `replace_paths`, before/after/unknown/sensitive fields, address moves, lifecycle and provider schema | Suppressing with target/replace/refresh flags or assuming deletion protection prevents provider actions |
| Apply partly failed | Completed/failed resource operations, latest state/run status, provider diagnostic and follow-up plan | Re-running blindly before checking partial resource/state effects |
| Test failure | Test file/run block, default vs explicit command, mock vs real provider, leaked cleanup resources | Assuming `terraform test` is inherently plan-only |
| HCP run blocked | Workspace config, run state, policy/run-task results and required approver role | Overriding policy or inferring approval from a successful plan |

Redact access keys, client secrets, passwords, tokens, private values, sensitive outputs, raw state and saved plan JSON before sharing diagnostics. Preserve safe resource addresses, field names, action order and error codes needed to reason about the failure.
