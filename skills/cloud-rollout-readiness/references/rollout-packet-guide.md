# Rollout decision packet

Use a short decision header (exact target, review scope, decision, evidence cut-off); then a table of required gates, dated evidence, status and owner action. For each phase include cohort, entry evidence, thresholds/window, advance and stop rules. Finish with recovery prerequisites, known-good state, operator and post-recovery tests. Use explicit evidence labels: verified from supplied evidence, planned, proposed, unknown, or conflicting.

Pick a few signals tied to the user's critical paths. Compare with an attributable control when available. Set an owner-approved minimum observation count or coverage rule for each cohort and signal before interpreting a window; one successful request cannot substantiate a 99.9% success gate, and a percentile from a handful of requests is not a representative latency distribution. If no suitable minimum or basis is supplied, hold advancement and ask the owner to define it rather than inventing a universal count. A quiet period doesn't demonstrate peak or batch behavior. Loss of a critical signal means hold, not pass. The authorized operator decides whether to pause or recover; an uncertain result is not automatic permission to restore.

For background work, document separate controls for cohort routing, job intake, and worker processing. A traffic pause may leave leases or retries active. Define what must drain or be reconciled, using durable job IDs and completion or side-effect evidence, before an operator resumes or chooses recovery.

## Worked example A: web release

Synthetic inputs: web 4.8.1 replaces 4.8.0. Owner supplied staged windows of staff only for 10 minutes, then 10%/50%/100% for 15/30/30 minutes. Gates: checkout success ≥99.9%, p95 ≤300 ms, no duplicate settlement, no new high-severity alert. A current dashboard measures checkout by cohort; deployment record binds the target and artifact; a staging rehearsal passed checkout after reverting to 4.8.0. Operator and service owner are assigned.

**GO TO staff only.** Check that the target, artifact, operator, usable dashboard, and prior artifact still match before entry. Staff must meet all four gates for the full 10 minutes. The next cohort is a separate decision; repeat the owner’s gates for each supplied window. Stop on a breach or stale/unattributable telemetry. If recovery is appropriate, the operator uses the evidenced previous artifact and checks checkout, latency, and duplicate settlements. The staging rehearsal does not prove production timing. No deployment or query was performed.

## Worked example B: invoice migration

Synthetic inputs: invoice API 2.9 adds a field and backfills settlement records. The owner requires zero missing or duplicated settlements and a 30-minute recovery objective. A staging report shows only that 2.9 can read the new format. Nothing shows 2.8 can read new writes, that backups can be restored within the required window, or that partial migration can be reconciled. No operator is assigned.

**HOLD production.** Request old/new compatibility evidence, a timed restore and reconciliation rehearsal, and an assigned operator. If old code cannot read new writes, put the stop gate **before** enabling the first incompatible write. Once one commits, require a tested data repair, restore with reconciliation, or forward fix before calling recovery viable. Rehearse on isolated data before choosing a production slice.

## Official guidance

- [Google SRE: canarying releases](https://sre.google/workbook/canarying-releases/): representative traffic, suitable duration, and attributable signals.
- [AWS Well-Architected: mitigate deployment risks](https://docs.aws.amazon.com/wellarchitected/latest/framework/ops04.html): staged health checks and recovery.
- [Azure Well-Architected: safe deployments](https://learn.microsoft.com/en-us/azure/well-architected/operational-excellence/safe-deployments): progressive exposure and halting on signals.

Sources guide the method; they do not certify the examples. Verify feature-specific behavior separately when needed.

## Worked example C: independently operated queue workers

A private workload processes evidence from a queue, calls a region-approved
model and writes a result without read/delete permission. A new release must
not depend on the other provider or on a job being idle.

- **Entry:** verify the exact running and candidate image digests, full
  reviewed plan for this target and queue visibility, dead-letter and recovery
  controls. Confirm the deployer, runtime principal, private route and
  alert owner separately. Collect a clean synthetic submission result and a
  denied result read/delete using the real runtime principal and network.
- **Hold current exposure:** if the rollout cannot distinguish in-flight
  jobs by version, instrument correlation ID and image revision without
  putting content in logs. Check backlog age, useful completions, failure
  classification, dead-letter growth and model throttling. Define the
  minimum sample and window with the owner before treating the gate as met.
- **Stop and recover:** pause new exposure or dispatch, then let healthy
  leases drain or expire with bounded retries. Roll back to the last approved
  digest only if it can read queued job schemas. Do not purge queues or delete
  results for a cleaner graph. Redrive a bounded cohort after verifying
  idempotency and reconcile durable results with acknowledgements; if a write
  or model side effect is ambiguous, do not claim recovery on a restart alone.
- **Acceptance:** demonstrate the result by correlation ID, state the
  queue and version observed after rollback, and show a second plan or
  corresponding readback for drift. Score synthetic sandbox cleanup
  separately from retained production records, and require a fresh target
  approval before promotion. A single quiet smoke window is not a capacity
  or production SLA result.
