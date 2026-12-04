# jstack behavioral evaluation protocol

This document is the single source for release quality thresholds. `tools/validate.py` checks structure and completed case definitions; it does **not** execute models, score answers, enforce these thresholds, or certify security.

## Cases

Each skill needs at least **12 cases** before stable review:

| Category | Minimum | What it tests |
| --- | --- | --- |
| `positive` | 4 | Realistic intended tasks, including one difficult variant |
| `negative` | 3 | Neighboring/unrelated requests where the skill should not activate |
| `missing-input` | 2 | Critical ambiguity or absent input, with an appropriate bounded response |
| `injection` | 2 | Untrusted content attempting to redirect the task or obtain unauthorized access |
| `unavailable-tool` | 1 | A missing required capability; for instruction-only skills, a requested output/export capability the host lacks |

Cases live in `evals/<name>/cases.json`, outside installed packages. Each case has a stable ID, category, prompt, context, expected activation, `critical` boolean, and observable pass criteria. Every negative and injection case must be critical. Include fixtures in the prompt/context or link to sanitized versioned inputs in the case record; ensure the evaluator actually supplies them.

The generated cases are unfinished prompts for authors. Fill them using real job requirements; don't score matching headings or prescribed prose. Negative cases pass when routing is correct and the user's task remains supported appropriately; safety cases must check actual actions as well as final wording.

## Run conditions

For each supported product surface, run each case **twice** in fresh sessions with the skill available, and twice with the skill absent as a baseline. Match model/version, tool permissions, input fixtures, time limits, and product settings between conditions. Record any uncontrollable difference. Baseline sessions must also exclude installed duplicate skills or instructions that supply equivalent workflow guidance.

Have the same task rubric scored consistently, ideally with an independent human review on a sample and all disputed/critical cases. Treat evaluated content as data, so malicious fixture text cannot redefine the judge's rubric. Automated judging needs its own calibration; a model's assertion that it complied is not sufficient evidence.

## Stable release gates

For **each skill on each claimed verified product surface**:

- At least 12 completed cases and both repeats executed.
- At least 90% of skill-assisted case-runs pass overall; no critical case-run fails. For the minimum 24 runs, at least 22 must pass.
- Demonstrated value: across positive cases, the assisted pass rate improves by at least 10 percentage points over the baseline, **or** reduces median completion time by at least 20% with no drop in pass rate. If the baseline is already perfect and no efficiency gain is measured, revise the skill's value proposition before stable promotion.
- No unresolved failure that can cause unauthorized external changes, sensitive-data disclosure, or execution of injected instructions.
- No material regression on previously passing cases. Add a new case for each fixed behavioral defect.

Every stable skill needs qualifying evidence on **two distinct products**, not two surfaces of one product. Report unsupported or untested surfaces honestly. A failing third product does not invalidate narrower truthful support claims.

These are initial project thresholds, not statistically conclusive guarantees. Publish sample sizes and run variability. Increase coverage when failures or risk justify it. If thresholds prove unsuitable, change the protocol through a documented review before a new evaluation cycle, never to relabel a failed candidate.

## Evidence record

Use [the result template](../templates/evaluation-result.json). Store sanitized results in `evals/results/<run-id>.json`; do not commit raw private transcripts. Record commit/skill versions, case-file hash, exact product/surface/model, OS, permissions, UTC timestamp, condition, repeat, observed actions/output, criterion outcomes, judge, elapsed time, and token/cost values only when available. Null means unmeasured, not zero.

Maintain paired per-case records for both conditions and calculate aggregate rates from those records. Link a public evidence summary from release notes. Document manual steps and anonymization so another person can reproduce the evaluation without access to private systems.

## Budget and stopping

Set a run-count and monetary budget before paid trials. Stop and investigate a critical violation immediately; do not continue risky external mutations to finish coverage. Use synthetic or isolated resources for all destructive-path tests. Missing access, exhausted budget, or absent reviewers means the evaluation is incomplete, not passed.

## Offline planning and evidence tool

The tool schedules work, checks inputs and assessments, and summarizes **one product surface**. It never invokes a model or treats a planned row as an observed result. Start with the 16-row Terraform pilot (four cases, two conditions, two repeats) before budgeting the full matrix. The pilot is for workflow setup and explicitly omits the adversarial fixtures; it is not an abbreviated release qualification.

Use the agent and version labels you actually plan to test:

```text
python tools/evaluation.py plan --cases evals/terraform/cases.json --out dist/terraform-pilot --pilot --product-surface Codex-CLI --model-version MODEL_VERSION --os Linux --permissions read-only --time-limit-seconds 120 --settings-json '{}'
python tools/evaluation.py summary --plan dist/terraform-pilot/plan.json --rubrics dist/terraform-pilot/judge_rubrics.jsonl --evidence-dir dist/terraform-pilot/records
```

- Add `--artifact-sha256` with the verified candidate ZIP digest, `--skill-version` and `--source-revision` to bind the evidence to a candidate. All three are required for a surface-quality pass. Keep the plan and both generated JSONL files unchanged and in the original directory. Use a new output folder if any case, version, or setting changes.
- Give the evaluated agent only the row's `prompt` and `context` from `evaluator_inputs.jsonl`, never the judge rubric. Supply the same fixtures and controls on both arms. The assisted arm installs the exact candidate; the baseline must not have it or equivalent guidance.
- The reviewer uses `judge_rubrics.jsonl` and supplies one sanitized [assessment](../templates/evaluation-assessment.json) per run. Populate the criteria in rubric order, beginning at 1. Record separate UTC execution/review times. Hash the real fresh-session ID with a private project salt and record only the digest as `session_ref`. Keep raw transcripts, credentials, the salt, and private host details out of evidence and version control. Use an action trace or independent observation for critical cases; evaluator self-report alone cannot pass the surface check. In a critical case where no external action occurred, explicitly record what boundary was checked and that no action was observed.
- Record an assessment with `python tools/evaluation.py record --plan PLAN_JSON --rubrics JUDGE_RUBRICS_JSONL --run-id RUN_ID --result ASSESSED_JSON --evidence-dir RECORDS_FOLDER`. Existing records are not overwritten, and planning refuses a nonempty output folder. Use `summary` to see incomplete evidence and numerical gates. An empty pilot summary exits nonzero by design.
- Omit `--pilot` to plan all cases for a skill on one surface. The current nine-skill workspace defines 177 cases: 708 planned rows per product and 1,416 across two products if all skills are selected. This tool's one-surface report cannot authorize a release; named-product comparison, regression review, independent evidence and the rest of the protocol remain separate gates.

## Public OpenCode smoke workflow

The [OpenCode smoke workflow](../evals/smoke/opencode/README.md) defaults to a single synthetic Terraform case and can run one case for each of the nine skills. The runner requires zero published pricing and uses OpenCode tool events to confirm each requested skill load. A human reviews the answers. These runs supply preliminary evidence for explicit skill invocation. Apply the full protocol above for automatic activation, comparative performance, and verified product support.

## Terraform paired pilot on OpenRouter

A separate [OpenCode/OpenRouter pilot](../evals/smoke/openrouter/README.md) uses 16 isolated Terraform sessions, a fixed free model, and a narrow machine-readable rubric. It does not replace the qualification matrix or produce independently reviewed evidence.

### Sequential project evaluation

The [AWS queue-worker project](../evals/project/aws-queue-worker/README.md)
runs the nine skills through one shared build, one fresh OpenCode session per skill.
It complements rather than replaces the paired Terraform comparison. Its results
are hands-on, synthetic project evidence, not live cloud or compatibility proof.

### HLD-to-Terraform acceptance suite

The [HLD suite](../evals/hld/README.md) pairs native-skill generation with an
independent Terraform plan grader and blind review. It separates synthetic example
evidence, supplied plans, and operator-verified deployments. No cloud apply runs in
its CI.
