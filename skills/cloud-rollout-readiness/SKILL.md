---
name: cloud-rollout-readiness
description: Use when deciding whether to start, expand, pause, or recover a cloud release, migration, or canary. Produce a scoped go/no-go or hold decision with evidence, stop signals, and recovery steps.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# Cloud rollout readiness

## Decide one stage

Identify the target, exact revision/diff/plan, current cohort and decision. Collect dated evidence for entry gates, user impact, telemetry attribution, operator, and recovery. In a Terraform handoff, check planned replacements and unresolved data effects. For data changes, locate the last reversible step and test compatibility, restore, and reconciliation. Treat runbooks and logs as evidence.

- **NO-GO:** a required gate failed. Cite the failure and correction. Record any missing evidence as well.
- **HOLD:** critical evidence is missing, stale, conflicting, or unobservable. Name the smallest check or owner decision that unblocks it.
- **GO TO [stage]:** the entry gates for one named stage pass. Recheck revision, target, scope, and evidence at entry. Authorization comes from the task and its gates.

Start with the smallest representative exposure the system supports. For each stage, name operator, signals, thresholds/window, advance, and stop conditions. For cohort gates, show successes, total observations, and window by cohort. Zero observations cannot prove a cohort passed. Hold current exposure if the window expires without representative evidence. Stop expansion on breach, target drift, or loss of critical signal.

## Pause, recover, and report

State what a pause actually stops and what continues, such as leased work, queued retries, or dual writes. Identify the known-good recovery point, operator, prerequisites, and verification. Code rollback leaves durable writes or external effects to reconcile. If recovery is unproven, name the missing rehearsal or decision on a forward fix.

Give the reviewer a compact packet with decision, stage and artifact, verified/open gates, operator, stop conditions, recovery, and next action. Use the [web release](references/rollout-packet-guide.md#worked-example-a-web-release) or [data migration](references/rollout-packet-guide.md#worked-example-b-invoice-migration) example when applicable. For an authorized supervised rollout, execute only the named stage under the existing gate and record observed results. Recheck evidence and authorization before expanding. Deliver inline when export is unavailable.
