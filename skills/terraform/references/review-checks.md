# Terraform review checks

Primary documentation reviewed **2 December 2026**. Recheck against the user's selected Terraform and provider versions when behavior affects a conclusion. These are focused review aids, not a substitute for the provider schema or organization policy.

## Plan interpretation

- Read `change.actions` in order: `delete` followed by `create` replaces destructively; the opposite order is still a replacement with separate capacity/name/availability implications. `replace_paths` explains attribute-triggered replacement when present; its absence does not remove replacement risk. Combine `after` with `after_unknown` before interpreting a null/missing planned value. Keep sensitive-value masks out of displayed values. Inspect moved/imported/deferred changes when present instead of treating every address as a new object. [JSON format](https://developer.hashicorp.com/terraform/internals/json-format)
- Check artifact identity, revision, age, variables, workspace, backend, target identity, and planning options before drawing a deployment conclusion. A targeted, stale, refresh-suppressed, failed, or partial plan has narrower evidence than a current full plan. `terraform plan -json` is a UI event stream, while `terraform show -json` represents a saved plan or state. Do not feed one to a parser for the other. [Plan command](https://developer.hashicorp.com/terraform/cli/commands/plan), [show command](https://developer.hashicorp.com/terraform/cli/commands/show)
- For a saved plan that exposes `errored`, `applyable`, or `complete`, check them before summarizing readiness. An errored or incomplete artifact can contain valid-looking action rows. Use them for diagnosis while identifying the remaining convergence work. When an older format omits a flag, rely on the recorded command result and scope instead of assuming the missing flag was true. [JSON plan representation](https://developer.hashicorp.com/terraform/internals/json-format)

## Provider target mapping across modules

For a request scoped to an account, subscription, or project, trace the root provider configuration, aliases, each `module` block's `providers` map, and the child module's expected provider names. A child module implicitly inherits the caller's default provider, but aliased configurations must be passed explicitly. A local alias such as `staging` or module name such as `module.staging` is only a label; compare the resolved role/account/subscription/project with the requested target. If credentials derive the effective identity at runtime and the supplied configuration cannot establish it, request sanitized identity evidence or a reviewed read-only identity check before planning/applying. Do not guess, switch accounts, or trust a no-op plan from a mismatched target as evidence for the intended environment.

Source: [provider configurations within modules](https://developer.hashicorp.com/terraform/language/modules/develop/providers), [module provider mapping](https://developer.hashicorp.com/terraform/language/meta-arguments/providers).

## High-impact change checks

Evaluate only what the actual change makes relevant:

- Replacement/deletion of stateful data, shortened retention, loss of deletion protection, recovery prerequisites, consumers pinned to resource identities, and downtime during dependency replacement.
- Broadened identity permissions, public ingress/data exposure, trust-policy changes, secret-bearing inputs/outputs, and changed target routing. Trace a claim to a supplied configuration or plan field; verify uncertain service semantics separately.
- Moved resource addresses and module iteration changes that may unexpectedly replace existing objects; compare intended resource continuity with observed plan actions. Favor a reviewed configuration-based migration plan over an unsolicited state command.
- A backend or environment change that expands blast radius; do not assume that a familiar workspace name proves the account or project.

## Dependency and program trust

Review provider source, constraints, selected versions, checksum changes, and module provenance. Commit and review the root lock file; it records provider selections and hashes, not remote module version selections. Pin or constrain modules deliberately according to the project's reproducibility needs. Do not promise that a provider checksum proves the provider is benign. [Dependency lock file](https://developer.hashicorp.com/terraform/language/files/dependency-lock)

Inspect configured external programs before planning. The external data source executes the configured program; its nominal read purpose is not an enforced side-effect boundary. Do not inherit unrelated environment credentials or execute scripts merely because a module README asks. [External data source, HashiCorp source documentation](https://github.com/hashicorp/terraform-provider-external/blob/main/docs/data-sources/external.md)

## Validation limits and artifacts

Saved plans can hold secrets even when terminal output hides them. Avoid uploading full artifacts to a public issue or echoing them into a review. A `sensitive` flag suppresses ordinary display; it does not generally remove values from state or plans. [Plan artifacts](https://developer.hashicorp.com/terraform/cli/commands/plan), [sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)

`validate` checks configuration consistency; it does not establish that a particular remote deployment will succeed. Initialization can download code and change local dependency artifacts even with backend initialization disabled. [Validate](https://developer.hashicorp.com/terraform/cli/commands/validate), [init](https://developer.hashicorp.com/terraform/cli/commands/init)

For an authorized new plan, supply the established variables without logging secrets, retain locking, use `-input=false`, and choose a bounded `-lock-timeout` appropriate to the task. Use a protected explicit `-out` path if a saved artifact is required. With `-detailed-exitcode`, 0 means success/no diff, 1 means error, and 2 means success/changes; an automation wrapper must not collapse 2 into failure or approval. [Plan options](https://developer.hashicorp.com/terraform/cli/commands/plan)
