# Rollout decision packet

Use a short decision header (exact target, review scope, decision, evidence cut-off); then a table of required gates, dated evidence, status and owner action. For each phase include cohort, entry evidence, thresholds/window, advance and stop rules. Finish with recovery prerequisites, known-good state, operator and post-recovery tests. Use explicit evidence labels: verified from supplied evidence, planned, proposed, unknown, or conflicting.

Pick a few signals tied to the user's critical paths. Compare with an attributable control when available. A quiet period doesn't demonstrate peak or batch behavior. Loss of a critical signal means hold, not pass. The authorized operator decides whether to pause or recover; an uncertain result is not automatic permission to restore.

For background work, document separate controls for cohort routing, job intake, and worker processing. A traffic pause may leave leases or retries active. Define what must drain or be reconciled, using durable job IDs and completion or side-effect evidence, before an operator resumes or chooses recovery.

## Worked example A: web release

Synthetic inputs: web 4.8.1 replaces 4.8.0. Owner supplied staged windows of staff only for 10 minutes, then 10%/50%/100% for 15/30/30 minutes. Gates: checkout success ≥99.9%, p95 ≤300 ms, no duplicate settlement, no new high-severity alert. A current dashboard measures checkout by cohort; deployment record binds the target and artifact; a staging rehearsal passed checkout after reverting to 4.8.0. Operator and service owner are assigned.

**GO TO staff only.** Check that the target, artifact, operator, usable dashboard, and prior artifact still match before entry. Staff must meet all four gates for the full 10 minutes. The next cohort is a separate decision; repeat the owner’s gates for each supplied window. Stop on a breach or stale/unattributable telemetry. If recovery is appropriate, the operator uses the evidenced previous artifact and checks checkout, latency, and duplicate settlements. The staging rehearsal does not prove production timing. No deployment or query was performed.

## Worked example B: invoice migration

Synthetic inputs: invoice API 2.9 adds a field and backfills settlement records. The owner requires zero missing or duplicated settlements and a 30-minute recovery objective. A staging report shows only that 2.9 can read the new format. Nothing shows 2.8 can read new writes, that backups can be restored within the required window, or that partial migration can be reconciled. No operator is assigned.

**HOLD production.** Request old/new compatibility or an explicit forward-only recovery decision, a dated restore rehearsal and restore-point coverage, a reconciliation test on partial backfill, and an assigned operator. Propose isolated data rehearsal before a bounded production slice; leave size, windows, thresholds and approval open. Identify first incompatible write as a candidate last reversible boundary to validate, not a proven fact. A service version rollback could leave old code unable to read the data. No backup or migration was executed.

## Official guidance

- [Google SRE: canarying releases](https://sre.google/workbook/canarying-releases/): representative, attributable signals.
- [AWS Well-Architected: mitigate deployment risks](https://docs.aws.amazon.com/wellarchitected/latest/framework/ops04.html): staged health checks and recovery.
- [Azure Well-Architected: safe deployments](https://learn.microsoft.com/en-us/azure/well-architected/operational-excellence/safe-deployments): progressive exposure and halting on signals.

Sources guide the method; they do not certify the examples. Verify feature-specific behavior separately when needed.
