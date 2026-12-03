# Terraform workflow guide

Use this reference only for the relevant task. HashiCorp documentation links were reviewed **2 December 2026**. Terraform CLI, provider, Registry and HCP Terraform features are version-specific; confirm the selected versions and product edition before relying on syntax, options, limits or run behavior. This guide is operational orientation, not an authorization grant.

## Configuration and reusable modules

Trace values from input variables through locals and resources/data sources to outputs. Keep dependencies explicit; use `for_each` when stable keys identify instances; choose `count` when instances are interchangeable. Review lifecycle meta-arguments, replacement triggers, dependencies and provider aliases against the intended resource identity. `depends_on` should capture a real hidden dependency, not compensate for unclear data flow.

For a new module, first write the user need, supported Terraform/provider versions, required provider configurations, inputs, outputs, validation rules, and the smallest useful resource set. Avoid embedding backend configuration, credentials, an opinionated provider setup or unrelated services into a reusable child module. Document breaking input/output changes. Use focused examples and tests, and verify the module is usable from its intended source/Registry. Reusable modules need a deliberate version and compatibility policy; do not invent a Registry or semantic-version guarantee if none exists.

When restructuring, distinguish configuration addresses from remote object identities. Use version-appropriate `moved` or `removed` blocks, import blocks, and provider-supported state commands for explicit migrations. Review the plan for continuity; source-file movement alone does not preserve state identity.

Sources: [Configuration language](https://developer.hashicorp.com/terraform/language), [module development](https://developer.hashicorp.com/terraform/language/modules/develop), [module refactoring](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring), [Registry module publishing](https://developer.hashicorp.com/terraform/registry/modules/publish).

## Initialization, formatting, validation and tests

1. Check the Terraform version file/CI/toolchain and `required_version`. Inspect root module, backend/cloud block, provider requirements, module sources and existing lock file before initialization.
2. `terraform fmt -check` checks formatting; the write mode changes files. `terraform init` configures a working directory, may access a backend and downloads providers/modules. Preserve `.terraform.lock.hcl` unless an intentional reviewed dependency change updates it. `terraform validate` requires initialization and checks configuration consistency; it does not prove remote resource behavior.
3. Use `terraform test` for configuration-level assertions where it fits. Test files can declare `command = plan` or `command = apply`; **apply is the default**. Real providers can create billable infrastructure. Mock-provider features require Terraform 1.7+ and validate assertions against fabricated computed values; mocks do not prove actual cloud behavior. Check cleanup and any failed cleanup before concluding.
4. Add external formatter/linter/security/policy checks only when present in the project's toolchain or requested. Explain their separate versions and scope. A green tool does not replace a reviewed plan, provider-specific reasoning or test evidence.

Sources: [init](https://developer.hashicorp.com/terraform/cli/commands/init), [format](https://developer.hashicorp.com/terraform/cli/commands/fmt), [validate](https://developer.hashicorp.com/terraform/cli/commands/validate), [tests](https://developer.hashicorp.com/terraform/language/tests), [test command and cleanup](https://developer.hashicorp.com/terraform/cli/commands/test), [provider mocks](https://developer.hashicorp.com/terraform/language/tests/mocking).

## Providers, modules and CLI upgrades

Separate three version decisions: Terraform CLI constraint, provider version constraint/selection, and each module's source/version/revision. The dependency lock file records provider selections/checksums; it does not lock remote module content. Inspect source, release provenance, schema/change notes, constraints, and the resulting plan. A checksum aids integrity consistency but does not prove code is benign.

Plan an upgrade in a disposable or nonproduction working copy first. Review release/deprecation notes and required CLI version, upgrade one dependency class at a time, initialize with only the intended upgrade behavior, run project checks, inspect lock-file changes, and examine the target plan before proposing rollout. Never delete the lock file to clear an error or combine a broad provider/module rewrite with an unrelated infrastructure change without a reason. If provider schema/state upgrades are involved, inspect version-specific migration behavior and recovery options.

Sources: [dependency lock file](https://developer.hashicorp.com/terraform/language/files/dependency-lock), [provider requirements](https://developer.hashicorp.com/terraform/language/providers/requirements), [provider configuration](https://developer.hashicorp.com/terraform/language/providers/configuration), [init/upgrade](https://developer.hashicorp.com/terraform/cli/commands/init).

## Custom provider/plugin development

When the task is to build or maintain a provider, treat it as Go plugin engineering against a versioned external API, not as ordinary HCL authoring. Confirm whether this is a new provider or an existing SDKv2 provider, Terraform protocol compatibility, API authentication and rate-limit behavior, resource/data-source semantics, import/upgrade behavior, diagnostics, documentation generation, acceptance-test isolation and registry/private distribution requirements. For new providers, verify HashiCorp's current recommended framework and supported Go/toolchain versions. Do not claim generated docs or unit tests prove CRUD behavior; test against an isolated service/API fixture and verify create, read, update, delete, import and drift paths. Never run acceptance tests against production credentials or an unspecified target. For an existing SDKv2 provider, assess migration scope and compatibility before proposing a framework rewrite.

Sources: [plugin development](https://developer.hashicorp.com/terraform/plugin), [provider code practices](https://developer.hashicorp.com/terraform/plugin/best-practices/provider-code), [Plugin Framework](https://developer.hashicorp.com/terraform/plugin/framework), [provider tutorial](https://developer.hashicorp.com/terraform/tutorials/providers-plugin-framework/providers-plugin-framework-provider).

## Terraform Stacks

Treat Stacks as a distinct HCP Terraform configuration/deployment workflow, not as CLI workspaces or a wrapper for a conventional root module. Identify the product support/plan, component modules, provider/authentication setup, deployment inputs, deployment groups, independent state, orchestration and policy/approval behavior from the actual repository and organization. Confirm current product limits and syntax in official docs because availability and limits can change. A Stack run has remote effects; preserve the same target identity and authorization checks as any remote run. Do not migrate an existing workspace architecture to Stacks without a task-specific design and migration review.

Source: [Terraform Stacks overview](https://developer.hashicorp.com/terraform/language/stacks).

## CDK for Terraform (CDKTF) legacy work

If a request names CDKTF, identify it as deprecated as of 10 December 2025 and no longer supported or maintained by HashiCorp. You may help explain, review or make a bounded maintenance change to an existing CDKTF project when requested, but distinguish that legacy support context from current Terraform support and verify the project's pinned libraries and CLI. For a new project, explain the maintenance status and help compare supported Terraform configuration workflows or other current tools; do not present CDKTF as a recommended current starting point. For migration, preserve synthesized configuration behavior and state/resource identity, compare plans, and stage any cutover with the user's normal gates. Do not imply a mechanical conversion is behaviorally equivalent.

Sources: [CDKTF deprecation notice](https://developer.hashicorp.com/terraform/cdktf/create-and-deploy/deployment-patterns), [CDKTF best practices and notice](https://developer.hashicorp.com/terraform/cdktf/create-and-deploy/best-practices).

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
