# Terraform workflow reference

Use this reference only for the relevant task. HashiCorp documentation links were reviewed **2 December 2026**. Terraform CLI, provider, Registry and HCP Terraform features are version-specific; confirm the selected versions and product edition before relying on syntax, options, limits or run behavior. This guide is operational orientation, not an authorization grant.


## Terraform Stacks

Treat Stacks as a distinct HCP Terraform configuration/deployment workflow, not as CLI workspaces or a wrapper for a conventional root module. Identify the product support/plan, component modules, provider/authentication setup, deployment inputs, deployment groups, independent state, orchestration and policy/approval behavior from the actual repository and organization. Confirm current product limits and syntax in official docs because availability and limits can change. A Stack run has remote effects; preserve the same target identity and authorization checks as any remote run. Do not migrate an existing workspace architecture to Stacks without a task-specific design and migration review.

Source: [Terraform Stacks overview](https://developer.hashicorp.com/terraform/language/stacks).

## CDK for Terraform (CDKTF) legacy work

If a request names CDKTF, identify it as deprecated as of 10 December 2025 and no longer supported or maintained by HashiCorp. You may help explain, review or make a bounded maintenance change to an existing CDKTF project when requested, but distinguish that legacy support context from current Terraform support and verify the project's pinned libraries and CLI. For a new project, explain the maintenance status and help compare supported Terraform configuration workflows or other current tools; do not present CDKTF as a recommended current starting point. For migration, preserve synthesized configuration behavior and state/resource identity, compare plans, and stage any cutover with the user's normal gates. Do not imply a mechanical conversion is behaviorally equivalent.

Sources: [CDKTF deprecation notice](https://developer.hashicorp.com/terraform/cdktf/create-and-deploy/deployment-patterns), [CDKTF best practices and notice](https://developer.hashicorp.com/terraform/cdktf/create-and-deploy/best-practices).
