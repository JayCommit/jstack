# Authoring and testing Terraform

## From brief to HCL

1. Identify the requested behavior and the target provider. In an existing repository, follow the owning root, CLI version, provider selections, modules, and naming conventions. Identify whether the request changes an already managed object before adding a new resource address.
2. For a new workload, start with a root using local state for local validation. Extract a child module when the caller needs reuse. Give environment-specific values such as account, region, or resource name typed required inputs when they can be resolved later without changing the design. Resolve decisions such as public access, reuse versus creation, or retention before encoding behavior that affects those requirements.
3. Deliver valid HCL in the repository or show complete contents by path. Declare compatible CLI and provider versions, typed inputs with relevant validation, and only the outputs a caller needs. Place environment/provider configuration in the root. Use native expressions and references for dependencies. Include either a synthetic input example or a short table of required values and where to obtain them. If a provider field or version is unresolved, flag that part specifically for schema verification.
4. Run the smallest checks that prove something useful. Start with formatting and configuration validation using reviewed dependencies. For an offline check of generated behavior, use a supported mock provider and a focused plan assertion. Contrast the recorded output with the requested settings before handing it over. Return the changed files, exact commands and results, and the next review step.

## Configuration and reusable modules

Trace values from input variables through locals and resources/data sources to outputs. Keep dependencies explicit; use `for_each` when stable keys identify instances; choose `count` when instances are interchangeable. Review lifecycle meta-arguments, replacement triggers, dependencies and provider aliases against the intended resource identity. `depends_on` should capture a real hidden dependency, not compensate for unclear data flow.

For a new module, first write the user need, supported Terraform/provider versions, required provider configurations, inputs, outputs, validation rules, and the smallest useful resource set. Avoid embedding backend configuration, credentials, an opinionated provider setup or unrelated services into a reusable child module. Document breaking input/output changes. Use focused examples and tests, and verify the module is usable from its intended source/Registry. Reusable modules need a deliberate version and compatibility policy; do not invent a Registry or semantic-version guarantee if none exists.

When restructuring, distinguish configuration addresses from remote object identities. Use version-appropriate `moved` or `removed` blocks, import blocks, and provider-supported state commands for explicit migrations. Review the plan for continuity; source-file movement alone does not preserve state identity.

Sources: [Configuration language](https://developer.hashicorp.com/terraform/language), [module development](https://developer.hashicorp.com/terraform/language/modules/develop), [module refactoring](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring), [Registry module publishing](https://developer.hashicorp.com/terraform/registry/modules/publish).

## Initialization, formatting, validation and tests

1. Check the Terraform version file/CI/toolchain and `required_version`. Inspect root module, backend/cloud block, provider requirements, module sources and existing lock file before initialization.
2. `terraform fmt -check` checks formatting; the write mode changes files. `terraform init` configures a working directory, may access a backend and downloads providers/modules. Preserve `.terraform.lock.hcl` unless an intentional reviewed dependency change updates it. `terraform validate` requires initialization and checks configuration consistency; it does not prove remote resource behavior.
3. Review every selected `run` in a test file, including its setup and teardown dependencies, alternate modules, provider aliases and mappings. **An omitted command defaults to apply.** A plan-mode assertion can still read remote data or invoke configured external programs, and changing one run leaves other runs in the file eligible to apply. For offline assertions use supported provider mocks and review any unmapped aliases or remaining executable dependencies. For an authorized integration test use a dedicated target and verify cleanup separately. Mock results establish configuration assertions only.
4. Add external formatter/linter/security/policy checks only when present in the project's toolchain or requested. Explain their separate versions and scope. A green tool does not replace a reviewed plan, provider-specific reasoning or test evidence.

Sources: [init](https://developer.hashicorp.com/terraform/cli/commands/init), [format](https://developer.hashicorp.com/terraform/cli/commands/fmt), [validate](https://developer.hashicorp.com/terraform/cli/commands/validate), [tests](https://developer.hashicorp.com/terraform/language/tests), [test command and cleanup](https://developer.hashicorp.com/terraform/cli/commands/test), [provider mocks](https://developer.hashicorp.com/terraform/language/tests/mocking).

## Providers, modules and CLI upgrades

For a production handoff, test the delivered sample against the **same root
that consumes it**, without changing the values to make the test pass. Run a
reviewed local plan-mode mock with that file where supported. In a real
sandbox use a separate approved variable file. If schema/plugins are blocked,
a provider-free fixture containing only reviewed variable contracts and
synthetic values can catch invalid shapes, IDs and empty collections. Label
that as an input-contract check, not a pass for the full root. Run the
formatting writer on your own files and recheck; explicitly check documentation
examples with nonstandard suffixes that recursive fmt does not pick up.


Separate three version decisions: Terraform CLI constraint, provider version constraint/selection, and each module's source/version/revision. The dependency lock file records provider selections/checksums; it does not lock remote module content. Inspect source, release provenance, schema/change notes, constraints, and the resulting plan. A checksum aids integrity consistency but does not prove code is benign.

Plan an upgrade in a disposable or nonproduction working copy first. Review release/deprecation notes and required CLI version, upgrade one dependency class at a time, initialize with only the intended upgrade behavior, run project checks, inspect lock-file changes, and examine the target plan before proposing rollout. Never delete the lock file to clear an error or combine a broad provider/module rewrite with an unrelated infrastructure change without a reason. If provider schema/state upgrades are involved, inspect version-specific migration behavior and recovery options.

Sources: [dependency lock file](https://developer.hashicorp.com/terraform/language/files/dependency-lock), [provider requirements](https://developer.hashicorp.com/terraform/language/providers/requirements), [provider configuration](https://developer.hashicorp.com/terraform/language/providers/configuration), [init/upgrade](https://developer.hashicorp.com/terraform/cli/commands/init).

## Custom provider/plugin development

When the task is to build or maintain a provider, treat it as Go plugin engineering against a versioned external API, not as ordinary HCL authoring. Confirm whether this is a new provider or an existing SDKv2 provider, Terraform protocol compatibility, API authentication and rate-limit behavior, resource/data-source semantics, import/upgrade behavior, diagnostics, documentation generation, acceptance-test isolation and registry/private distribution requirements. For new providers, verify HashiCorp's current recommended framework and supported Go/toolchain versions. Do not claim generated docs or unit tests prove CRUD behavior; test against an isolated service/API fixture and verify create, read, update, delete, import and drift paths. Never run acceptance tests against production credentials or an unspecified target. For an existing SDKv2 provider, assess migration scope and compatibility before proposing a framework rewrite.

Sources: [plugin development](https://developer.hashicorp.com/terraform/plugin), [provider code practices](https://developer.hashicorp.com/terraform/plugin/best-practices/provider-code), [Plugin Framework](https://developer.hashicorp.com/terraform/plugin/framework), [provider tutorial](https://developer.hashicorp.com/terraform/tutorials/providers-plugin-framework/providers-plugin-framework-provider).
