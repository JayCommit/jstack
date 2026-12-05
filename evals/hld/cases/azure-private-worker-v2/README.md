# Azure private claims-worker HLD v2

`HLD.md` is a fictional acceptance brief for a claims-document normalizer. Only synthetic, non-identifying data is permitted. `case.json` contains the grader contract; `examples/` contains synthetic Terraform-show-shaped data only, not a model result, CLI-generated plan, tenant observation, or deployment. The passing fixture expresses the requested custom output-write-only role; it does not prove effective Azure RBAC.

Use `python tools/hld_eval.py grade azure-private-worker-v2 --demo --plan evals/hld/cases/azure-private-worker-v2/examples/pass.plan.json` (and replace `pass` with `fail`) from the repository root to test the deterministic checks. The manual acceptance IDs require independent review.
