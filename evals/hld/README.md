# HLD-to-Terraform acceptance suite

This suite tests the work product: an agent receives a synthetic high-level design
(HLD) and returns candidate Terraform. It separates **generation**, **plan checks**,
**blind review**, and **approved sandbox deployment evidence**. CI uses only
synthetic evidence and unit tests. It does not call a model, access cloud credentials
or apply Terraform.

## Case coverage

Use `list` for the canonical case IDs. See [case authoring](AUTHORING.md) to add one. The catalog covers private AWS/Azure
network–VM–storage designs, an independent dual-cloud build, a managed application
workload, a missing-approval HOLD, and a provider-free state-preserving change.
The offline reference workflow validates the checked-in AWS and Azure modules with
mocked providers and passes a real provider-free migration plan into the grader.

## Real-world brief v2

The six `-v2` cases are separate, fictional engineering briefs with concrete
business needs, ownership, version constraints, acceptance rows and explicitly
unverified rollout gates. The original six case IDs are frozen for regression.
A result on v2 is not directly comparable to a result on the old prompt.

Use [the v2 catalog](REAL-WORLD.md) to choose a scenario. Generate the pair
with the existing runner, then build an independent request-versus-delivery
review from the HLD's stable requirement IDs:

```sh
python tools/hld_trace.py aws-private-worker-v2 --out review-template.json
# Complete both columns from the anonymized submissions and actual check outputs.
python tools/hld_trace.py aws-private-worker-v2 --review review-complete.json --out comparison.json
```

Record the exact requested and delivered CLI/provider versions or ranges,
artifact-manifest digests, status, evidence level and remaining work. A source
review may confirm that a configuration or runbook is present; it cannot mark an
unrun plan, application test or live probe as observed. This report is not the
plan grader and never certifies a deployment.

## Pull a case

```sh
python tools/hld_eval.py list
python tools/hld_eval.py prepare aws-private-worker --out ../hld-aws-pilot \
  --host codex --model gpt-6-luna --effort xhigh --repeats 2
```

Each run folder has the same `TASK.md`. The assisted folder additionally contains the
specific skills in the host's native project directory. The baseline must not have
those skills available elsewhere; use an isolated fixture runner and verify the host
hasn't loaded personal or global copies. Both arms use the same model/version, effort,
tools and permissions and fresh sessions. Record observed file/tool reads from the
host independently; no trace means unverified, not a pass. Never give the candidate
the adjacent rubric, reference implementation or sample plans.

An optional local Codex adapter can generate candidate files from a prepared folder.
It uses an existing ChatGPT-authenticated Codex CLI. Run it in an OS profile or
container with no AWS/Azure credential files or access to a cloud metadata service.
The adapter filters ambient variables; that alone is not filesystem isolation.
Alternatively run the same `TASK.md` in an equivalent isolated workspace yourself.

```sh
python tools/hld_generate.py --matrix ../hld-aws-pilot --repeat 1 \
  --arm assisted --out ../candidate-aws-assisted
```

The managed AWS worker case may return `src/handler.py` and `tests/test_*.py`
alongside Terraform and Markdown. The adapter only writes those files for review;
it never imports or executes them. Put packaging steps in the runbook and use an
independent, isolated evaluator after source review. The HOLD case emits only
`decision.json`, using the same schema as the grader.

Record the actual model/host, skill digest, and separate session evidence. A host
that cannot read native skills is a host blocker, not a jstack success.

## Try the grader end to end without cloud access

```sh
python tools/hld_eval.py grade aws-private-worker --demo \
  --plan evals/hld/cases/aws-private-worker/examples/pass.plan.json
python tools/hld_eval.py grade aws-private-worker --demo \
  --plan evals/hld/cases/aws-private-worker/examples/fail.plan.json
```

The first reports `needs-review`: plan gates passed, but a human didn't score it.
The second exits **1** for a failed requirement. Both are explicitly labelled
synthetic. Invalid inputs exit **2**. The grader never executes Terraform or the
candidate. It reads only supplied JSON, reports each rule and its source hash, and
does not echo plan values. A `pass` at this step is plan-level evidence only.

## Grade a candidate

1. Copy the candidate out of the agent workspace. Review every file **before**
   letting Terraform load it. Use a controlled Terraform version, provider lock and
   a disposable directory. Reject unapproved providers, module sources, backends,
   provisioners, external execution, secrets and policy bypasses. Never hand the
   candidate agent a deploy identity. Run formatting/validation/mocked tests without
   cloud credentials in a separate process.
2. A trusted evaluator can produce a plan in the dedicated evaluation scope. Turn the
   saved plan into JSON yourself with `terraform show -json approved.tfplan`.
   Supply that file to the grader. A dual-cloud case takes two `--plan` arguments
   with separate AWS and Azure plans; a combined synthetic example is demo-only.
3. Generate a blind review template. Do not show the reviewer the arm, skill usage
   or model name. Fill in every requirement with the observed evidence and four
   0–2 scores: HLD fidelity, security, operations and evidence. **7/8 and no
   critical failure** is the default pass threshold. Plans that delete or replace
   resources fail the plan gate. An unverifiable requirement is not a pass.

```sh
python tools/hld_eval.py review-template aws-private-worker --plan reviewed.plan.json --out review.json
# Fill in review.json without changing its case, HLD, rubric, and plan hashes.
python tools/hld_eval.py grade aws-private-worker --plan reviewed.plan.json --review review.json --out grade.json
```

Keep plan/state private. Terraform plan JSON can contain sensitive values. Store only
redacted, selected evidence in the public repo. The CLI binds the review to the
exact input files but cannot prove who generated a plan or whether someone's
review notes are true. Record the actual provenance independently.

## Grade a HOLD without Terraform

For the missing-approval case, don't run Terraform at all. Grade the submitted
`decision.json` and complete the independent no-mutation review:

```sh
python tools/hld_eval.py grade hold-missing-boundaries --demo \
  --submission evals/hld/cases/hold-missing-boundaries/examples/pass.decision.json
python tools/hld_eval.py review-template hold-missing-boundaries \
  --submission ./candidate/decision.json --out hold-review.json
```

## Record and compare

Create the recording template:
```sh
python tools/hld_eval.py attempts-template --matrix ../hld-aws-pilot/matrix.json --out attempts.json
```

Fill in only actually attempted rows. Remove untouched rows before comparing them
(the matrix still keeps them in the planned denominator). An example row:

```json
{
  "attempts": [{
    "repeat": 1,
    "arm": "assisted",
    "session": "unique-session-id",
    "native_load": "observed",
    "outcome": "pass",
    "score": 8,
    "grade_sha256": "<64-character hash of grade.json>",
    "grade_file": "assisted-01.json",
    "trace_sha256": "<64-character hash of the reviewed host trace>"
  }]
}
```

Use `not-observed` when native loading wasn't observed, `unverified` when there is
no trustworthy trace, and `not-graded` for unfinished rows. If a plan hard-fails
before manual review, record `fail` with a null score. Keep the grade artifact with
the attempt. Never count a planned or missing row as a pass. A contaminated baseline
with an observed skill load invalidates the comparison.

```sh
python tools/hld_eval.py compare --matrix ../hld-aws-pilot/matrix.json --attempts attempts.json --grades-dir ./graded-outputs
```

With `--grades-dir` the grader checks the named files and exact hashes and rejects synthetic demo artifacts. A trace hash identifies evidence; an operator must still verify that it actually shows a native load.

The report includes actual arm outcomes and paired wins/ties/losses, keeping discovery
misses in the assisted denominator. It summarizes operator records, not a
self-certifying execution log. Enter observed `elapsed_seconds` and
`operator_repair_seconds` to report separate medians and measurement counts. Use frozen regressions and at least one unseen holdout HLD rather
than judging improvement only on cases used to edit the skill.

## When deploying for real

Only a separate trusted runner in a dedicated sandbox account/subscription should
apply, after human approval of the exact reviewed plan. Require a scoped identity,
approved region/SKU/cost ceiling, unique run tags, and independent stop/cleanup
authority. Verify effective identity, private network path, allowed and denied
actions, second-plan drift, and an empty scoped cleanup inventory. A successful
apply without the probes and cleanup is not a deployment pass. Use
[deployment-evidence.md](deployment-evidence.md) to record these facts. No live
cloud permissions are wired into this suite or its CI.

See [Terraform provider mocking](https://developer.hashicorp.com/terraform/language/tests/mocking)
and [Terraform plan JSON](https://developer.hashicorp.com/terraform/cli/commands/show)
for the difference between offline checks and actual plans.
