# Verify the generated project, offline

One workflow: **brief → full project → independent checks → fix and rerun**.
A separate Terraform fixture can teach the right policy shape, but passing
it is not proof that the worker and full infrastructure project use that
shape. This workflow drives the real app entrypoint and validates the
entire reviewed Terraform project.

The first two reviewed project trees are based on the generated Harbourlight
(AWS) and Claims Evidence Assist (Azure) deliverables. Small fixes and
independent probes live beside the actual app and Terraform code. They are
fictional staging/reference code and do not constitute a cloud deployment,
production approval, or a general benchmark result for the skills.

[Read the recorded offline CI results](projects/VERIFICATION-RESULTS.md) for these exact projects.

## Run it

1. **Inventory and independently review the exact tree.** Review the
   full project, dependencies, lockfiles, extension mechanisms and probe
   entrypoints. Record the reviewed tree digest. Do not treat inventory,
   a digest, a model assertion, or the manifest itself as approval.
2. **Check without execution first.** A hash mismatch ends the run.
3. **Run with an explicit reviewed input in an isolated runner** with no
   cloud credentials, metadata access or customer data. The repo's workflow
   does this for named source trees only. Pull requests do not
   trigger these networked jobs. The entry paths are a push to the specific
   maintainer-owned verification branch, a reviewed main-branch push, or a
   deliberate manual run on main. Application checks run without
   network; the Terraform job explicitly allows reviewed public dependency
   downloads and disables the backend. There is no target plan or apply.

```bash
python tools/verify_workload.py inventory --project evals/enterprise/projects/harbourlight
python tools/verify_workload.py check --manifest evals/enterprise/projects/harbourlight.json
python tools/verify_workload.py check --manifest evals/enterprise/projects/harbourlight.json \
  --phase app --execute-reviewed --receipt /tmp/harbourlight-app.json
python tools/verify_workload.py check --manifest evals/enterprise/projects/harbourlight.json \
  --phase terraform --execute-reviewed --allow-public-dependency-downloads \
  --terraform /absolute/path/to/terraform --receipt /tmp/harbourlight-terraform.json
```

Repeat with `claims-evidence.json`. Use a fresh receipt path for each run.
An operator-provided provider mirror is supported in place of public provider
download. For a true offline mirror run, isolate at the OS level and ensure
module packages are already available; a Terraform provider mirror does not
also mirror remote Terraform modules. The Python verifier is not itself a
network or process sandbox. It never deploys and never promotes its receipts
to a production-readiness verdict.

## What counts as evidence

| Scope | Required observation | Not proven |
| --- | --- | --- |
| Infrastructure | Signed provider files used through the real per-root locks; Terraform parses, loads the exact provider schema, and validates every root | Account-specific plan, regional capacity, Azure RBAC or AWS IAM enforcement |
| Worker | Real workload entry runs through controlled cloud SDK fakes. An allowed write commits before acknowledgement; denial, replay and conflict exercise the expected safe outcomes. The AWS historical forbidden HEAD regression must be rejected | Real app startup against private DNS, provider APIs, quotas or live identity |
| Image | Actual reviewed Dockerfile builds with a pinned base; image metadata matches the workload entrypoint and non-root user; the image runs its workload code through the same probe without network | Registry publication, cloud runtime injection or assignment, operational load, recovery or production authorization |

An author does not sign off their own result. For a new generated candidate,
use independently written reviewed probes outside the candidate tree, bind
them to hashes, and use the candidate manifest form accepted by the verifier.
Candidate-supplied tests can guide debugging but are not independent proof.
A passing subset never overrides a failed gate. If any inspected source or
probe changes, review the new digest and rerun. See the
[release acceptance guide](RELEASE-ACCEPTANCE.md) for the separate real-account
gates, which this workflow never runs.

The workflow borrows the verification pattern from Cursor pstack's
[project-local verification](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md)
and [proving regressions](https://github.com/cursor/plugins/blob/main/pstack/skills/correct/SKILL.md)
guides, not its code or model routing.
