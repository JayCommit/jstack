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

Identify target, exact revision/diff/plan, cohort, and decision. Collect dated evidence for entry gates, user impact, telemetry, operator, and recovery. In a Terraform handoff, check replacements and unresolved data effects. For a migration, put the decision gate before the first write the old version cannot read. Check compatibility, restore, and reconciliation.

- **NO-GO:** a required gate failed. Cite the failure and correction. Record any missing evidence as well.
- **HOLD:** critical evidence is missing, stale, conflicting, or unobservable. Name the smallest check or owner decision that unblocks it.
- **GO TO [stage]:** the entry gates for one named stage pass. Recheck revision, target, scope, and evidence at entry. Authorization comes from the task and its gates.

Rank HOLD blockers by what controls the immediate decision: target and authority, irreversible effects or security exposure, then prerequisites and evidence. For each, name the consequence, owner and exact unblock check. Keep optional questions and safe work separate. For a sandbox exercise, predefine positive and denied probes, the cleanup owner and tagged inventory boundary. Report an apply, functional check, drift check and empty post-cleanup inventory separately.

Start with the smallest representative exposure the system supports. For each stage, name operator, signals, thresholds/window, advance, and stop conditions. For cohort gates, show successes, total observations, and window by cohort. Verify that each signal has enough representative observations for its metric; a passing percentage from a tiny sample does not establish the gate, and a percentile from too few requests is not a useful latency distribution. Use an owner-approved minimum sample or evidence rule, not an invented universal count. If it is absent, HOLD and ask the owner to define it. Zero observations cannot prove a cohort passed. Hold current exposure if the window expires without representative evidence. Stop expansion on breach, target drift, or loss of critical signal.

At each planned rollout step, compare the workload minimum available capacity with actual scheduler rounding, surge ceilings, health eligibility, placement and quotas. Run the check at both minimum and maximum scale. If a rolling strategy cannot satisfy both availability and cap, hold for a feasible staged or owner-approved strategy rather than changing a steady-state target. Do not count pending instances or assume placement guarantees.

## Pause, recover, and report

State what a pause actually stops and what continues, such as leased work, queued retries, or dual writes. For asynchronous work, verify the live entrypoint stops acquiring work during drain and preserves recovery for an in-flight receipt or ambiguous write. Record retry/DLQ impact separately from version rollback. Identify the known-good recovery point, operator, prerequisites, and verification. Code rollback leaves durable writes or external effects to reconcile. If recovery is unproven, name the missing rehearsal or decision on a forward fix.

Give the reviewer a compact packet with decision, stage and artifact, verified/open gates, operator, stop conditions, recovery, and next action. Use the [web release](references/rollout-packet-guide.md#worked-example-a-web-release) or [data migration](references/rollout-packet-guide.md#worked-example-b-invoice-migration) example when applicable. For private queue-based deployments use the [queue worker rehearsal](references/rollout-packet-guide.md#worked-example-c-independently-operated-queue-workers). For an authorized supervised rollout, execute only the named stage under the existing gate and record observed results. Recheck evidence and authorization before expanding. Deliver inline when export is unavailable.
