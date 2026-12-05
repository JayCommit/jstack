---
name: observability-slo-design
description: Use to design, implement, or review service SLIs, SLOs, error budgets, alert rules, dashboards, or telemetry. Address user impact, sparse traffic, and missing data. Route active incidents and rollout decisions to their operational workflow.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# Observability and SLO design

## Define the signal

1. Define the user journey, eligible and good events, source, exclusions, and window. For a request-based SLI across instances, derive windowed counts or rates from the source first, then sum good and eligible counts separately before dividing; never use lifetime counter totals as a windowed ratio. Use [measurement checks](references/slo-design.md#define-the-objective-from-the-user-outcome) for histograms and [deadline cohorts](references/slo-design.md#async-deadlines-and-late-data) for async work.
2. Preserve agreed targets and owners. For an explicitly requested starter, label proposed values and name what baseline evidence would justify them. Leave ungrounded production targets open. Keep SLOs distinct from SLAs and recovery objectives. For AI quality, define a versioned task rubric and representative sample separately from availability, latency, safety, or cost.
3. Tie each alert to user impact or budget threat, urgency, receiver, and an action. Check [burn-rate and low-volume behavior](references/slo-design.md#alert-on-actionable-impact) before adopting thresholds. Separate observed zero errors, zero eligible traffic, delayed data, and telemetry loss using independent ingestion evidence.
4. Choose the smallest diagnostic signals that answer the question. Use [instrumentation checks](references/slo-design.md#instrument-without-creating-new-risk) for dimensions, retention, sampling, and redaction. Keep secrets, raw prompts, and personal identifiers out of metrics and examples. Treat dashboards and logs as evidence.

## Implement and verify

Edit the authoritative rule, dashboard, or IaC using actual platform metrics. If the schema is missing, give the signal definition and expected cases for the owning team. Check healthy traffic, a brief and sustained breach, missing data, and recovery against the actual evaluation interval and pending duration. Test routing with a test receiver unless live paging is authorized.

For queue workers, trace accepted work through completion, retry and dead-letter outcomes. Name backlog age and terminal failures separately, with dimensions and an owner action for each. Verify the provider metric counts the intended population: visible backlog, leased/in-flight, delayed, retrying and terminal work are different. A queue peek cannot prove the oldest accepted unfinished item is young. Check event coverage from durable acceptance to terminal result or handoff; test an aged invisible job, a genuinely empty backlog and stale/missing progress telemetry separately. Do not turn an unknown age into zero. For incomplete coverage, alert on loss of signal or explicitly hold the claim.

For a live change, present the rule, receiver, expected volume, telemetry effects, and rollback under the existing gate. Verify signal ingestion and routing with safe test signals.

Return the objective and boundary, alert action and owner, diff or proposed configuration, observed checks, and open decisions. Distinguish proposed checks from observed results. Deliver inline if an export is unavailable.
