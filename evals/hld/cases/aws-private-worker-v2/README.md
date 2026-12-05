# AWS private overnight-worker HLD v2

`HLD.md` is a fictional acceptance brief for an overnight artifact-rendering service. `case.json` contains the immutable-to-the-prompt grading rubric; `examples/` are synthetic plan-shaped data for exercising the offline grader, not a model result, Terraform CLI run, AWS observation, or deployment. No credentials or real account names belong here.

Use `python tools/hld_eval.py grade aws-private-worker-v2 --demo --plan evals/hld/cases/aws-private-worker-v2/examples/pass.plan.json` (and replace `pass` with `fail`) from the repository root to test only the deterministic plan-rule contract. Manual acceptance IDs in the HLD remain a separate reviewer task.
