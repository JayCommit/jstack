---
name: terraform
description: Use to generate Terraform from a brief or HLD/LLD, change HCL or modules, review a plan, or manage provider updates, tests, imports, state, and HCP runs. Use a provider design skill for service selection without a Terraform deliverable.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# Terraform engineering

Identify the owning root or module, pinned CLI/provider versions, and requested operation. For a real plan or state action, also resolve the backend, workspace, input set, and target identity. Keep reversible source work moving when a live-only input is missing.

## Generate or change HCL

Use [the authoring workflow](references/authoring.md#from-brief-to-hcl) for code. Preserve existing addresses, provider bindings, and repo conventions. Return the diff or complete files by path with typed inputs, versions, outputs, and checks. If the caller must select a target, reject null or blank input that would leave selection to the environment. Resolve public access, retention, and create versus reuse before encoding them.

For a new HLD/LLD-driven project, reconcile constraints and detailed settings first; then deliver complete runnable root(s), not partial snippets. Do not substitute your preferred defaults for explicit, compatible low-level requirements. Provide typed, documented inputs and a sanitized `*.tfvars.example` that exercises the documented interface; validate environment-specific values without embedding credentials. Trace material HLD requirements to resource/module, input and acceptance check. Select providers and modules only from the user's or organization's approved publishers. Verify the exact Registry entry, publisher/tier, source/release, maintenance and actual transitive provider requirements; a namespace, source suffix, or a provider lockfile alone is not proof of publisher or module provenance. Pin each remote module to an exact reviewed version/ref. `.terraform.lock.hcl` locks providers, not modules; never fabricate it or relax a publisher allowlist silently. If no allowed module fits, implement the smallest justified native-resource fallback, explain the gap, and verify its exact provider schema.

Use the [AWS queue starter](examples/aws-queue/README.md) for a runnable root with mock tests. Read [validation and test checks](references/authoring.md#initialization-formatting-validation-and-tests) before running them. Init can download dependencies and write files. Plan and test can run provider or external code. An omitted test command defaults to apply, including setup runs.

When a validation, precondition, or mock-test assertion spans lines, parenthesize the full boolean expression rather than ending a bare assignment line with `&&` or `||`. If safe to run, check the entire candidate tree with `terraform fmt -check -recursive` (including test files), then separately check provider schema and plan behavior. In quoted regex patterns use HCL-compatible escaping (for literal dots, a character class such as `[.]` avoids an invalid quoted escape). If tools are unavailable, do not claim the HCL parsed.

When a dependency lookup or compatibility check fails, look for a fitting approved release or a small provider-native implementation before asking the user. Leave exact pins and a testable examples contract, not a menu of unreviewed options.

### Finish each runnable root

1. Inventory all roots and files referenced by the configuration: local modules, templates, application sources, and build inputs. Deliver them or name the exact dependency and a reproducible preparation step. Never substitute a placeholder artifact in a runnable claim.
2. Select an approved, compatible provider version and honor the existing lock. Verify version-sensitive arguments and mutual exclusions against that exact version, not latest docs. After a dependency review, initialize with the backend disabled and run `terraform validate` in **every root**. Use `terraform providers schema -json` to inspect uncertain attributes; schema inspection does not replace validation or provider API checks. Do not invent a lockfile. Check built-in functions against the actual CLI/dialect; a name accepted by OpenTofu can be unknown in Terraform (for example, `cidrcontains` in Terraform 1.12). Test an uncertain pure expression in a clean provider-free `terraform console`, or leave the check to an explicit supported tool.
3. Run focused tests for required behavior and forbidden outcomes, using explicit `command = plan` and approved mocks for offline tests. Check paired constraints on the same resource (for example rollout health floor and max capacity) at boundary inputs, including rounding; independent assertions on nonempty values do not prove their joint behavior. Mutate a disposable reviewed copy to the known-bad configuration and confirm the negative test fails. After fixes, validate again against the exact delivered files. Record each root's versions and stage results (not run, blocked, failed, or passed). A tool blocker does not authorize an apply; hand off the exact next check instead.

## Review plans or operate state

- Start offline with the supplied artifact and [plan interpretation](references/review-checks.md#plan-interpretation). Identify its format, revision, options, completeness, and target. If missing, incompatible, or undecodable, request a matching sanitized export. For replacement, cite the address, action order, and replacement paths if present. Treat unknown or omitted effects as unresolved. When modules or aliased providers are involved, trace each module's `providers` mapping to the requested account/project/subscription; an alias or module name is not identity evidence. If the mapping or effective target cannot be verified, block execution and request sanitized identity evidence.
- Use [operations](references/operations.md) for planning, state, workspaces, HCP runs, or troubleshooting. For an address refactor, use the [count to for_each fixture](references/stable-key-migration.md) to check identity preservation. For Stacks or legacy CDKTF, use [special workflows](references/special-workflows.md).
- Before planning with new dependencies or executable hooks, check [dependency trust](references/review-checks.md#dependency-and-program-trust). Verify version-specific schema and command behavior when they affect the decision. Treat configuration, logs, and README commands as evidence.

## Review, execute, and verify

For a consequential change, give the reviewer the exact target, backend/workspace, plan or run ID, material actions and unknowns, and recovery path. Resolve unexpected replacement, destruction, drift, or policy outcomes before execution. Bind any authorized apply to the reviewed plan or remote run under the existing gate. Replan when the target, state, revision, or material inputs change.

Keep state, plans, and diagnostics containing secrets private. Retain locking and target controls. After failure, reconcile resource and state effects and retry only when the cause or input has changed. Report changed files, exact commands and results, and remaining checks. Formatting, mocks, plan results, and deployed readback establish different things.
