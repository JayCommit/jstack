# SLO and telemetry design guide

Reviewed **3 December 2026**. These sources provide methods and product documentation, not universal target values. Verify current tool behavior before implementation.

## Define the objective from the user outcome

An SLI needs an unambiguous measurement, population, and time window. For request-based objectives, record the event boundary and the numerator/denominator; document which requests count and why. When the source is a monotonic counter, compute a windowed increase or rate per series before aggregation, so counter resets can be handled, then sum good and eligible values separately. A current counter snapshot alone cannot establish a time-window SLI. In Prometheus, use `rate(counter[window])` for rates or `increase(counter[window])` for readable interval counts, applied before `sum()`; see [PromQL rate](https://prometheus.io/docs/prometheus/latest/querying/functions/#rate). A load balancer success ratio may miss failures before requests reach it. Do not call a provider SLA or an infrastructure-health metric the service's user-facing SLO. Keep each objective's error budget and the owner-approved policy explicit. Google's [SLO document example](https://sre.google/workbook/slo-document/) shows why the measurement source, rounding, and caveats belong beside the target.

Use a baseline and stakeholder agreement to set targets. Do not copy example targets or policies as universal standards. Google's [error budget policy example](https://sre.google/workbook/error-budget-policy/) is a worked organizational example, not an automatic release freeze rule.

For a latency percentile objective, define the population and window and preserve the underlying distribution at the measurement boundary. In Prometheus, calculate classic-histogram quantiles from windowed bucket rates aggregated across the service population while retaining the `le` label; apply `rate()` before aggregation. Native histograms can be aggregated as histogram samples when their schemas are compatible. Do not average precomputed per-instance summary quantiles. Check bucket/schema compatibility and resolution around the target; if instrumentation details are missing, mark precision unverified rather than claiming the percentile is accurate. See [Prometheus histograms and summaries](https://prometheus.io/docs/practices/histograms/) and [PromQL `histogram_quantile`](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile).

## Async deadlines and late data

Form the cohort by acceptance time and join one terminal outcome per logical request. Count an item only after its deadline and the measured telemetry lag have elapsed, or after a reliable watermark confirms coverage through the deadline. State the effective end of the measured window. Use the event timestamp for the deadline and separate duplicates, agreed cancellations, and pipeline lag. Once coverage is confirmed, an eligible item without on-time completion counts as bad. Without coverage, mark the result incomplete and surface the telemetry gap.

## Alert on actionable impact

For a request-based objective, multiply eligible events by the allowed failure fraction to find the period budget in requests. Divide observed bad events by this budget to calculate the fraction consumed. At zero eligible events the ratio is undefined. Distinguish a measured quiet interval from missing telemetry.

For a burn-rate rule, compare the observed failure fraction in each alert window with the allowed failure fraction from the objective. A rule for a 100% objective needs a separate policy because its allowed failure fraction is zero. Preserve the same eligible population and grouping across the numerator and denominator.

Google's [SLO alerting guide](https://sre.google/workbook/alerting-on-slos/) explains error-budget burn-rate alerting and why one long `for` duration can miss intermittent failures. Multi-window burn-rate examples are starting points to adapt, not safe defaults for every service. Low traffic makes one failed event disproportionately noisy; evaluate the event rate and user impact before paging, then state a suitable fallback such as a longer window, synthetic checks, or an owner-reviewed policy.

For Prometheus, [alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) distinguish labels used to identify alert instances from annotations that carry summaries and runbook links. Test actual routing and recovery behavior in the chosen environment before claiming it works. Prometheus rule syntax and capabilities may change; use the current documentation for the deployed version.

## Instrument without creating new risk

Use OpenTelemetry's [signals concepts](https://opentelemetry.io/docs/concepts/signals/) to choose metrics, logs, traces, or another signal based on the question the team needs to answer. Follow [attribute cardinality guidance](https://opentelemetry.io/docs/concepts/signals/metrics/#cardinality-limits): unbounded values such as user IDs and raw URLs can expand metric series and SDK memory. Prefer bounded dimensions that preserve useful aggregation; keep identifiers in appropriately protected logs/traces only when justified.

For AI services, availability, latency, task completion/quality, policy outcomes, and cost are different signals. Define a representative, versioned evaluation or user outcome before treating model quality as an SLI. Minimize prompt/response capture; if payload inspection is genuinely needed, require an explicit data purpose, access control, redaction, retention, and location decision. Metric labels should not contain prompts, user identifiers, or secrets.

## Acceptance checks

Use synthetic fixtures or an isolated environment where possible. Define expected behavior for known-success and known-failure events, boundary cases, no traffic, delayed telemetry, and telemetry backend loss. Verify alert evaluation, notification routing, deduplication, resolution, dashboard interpretation, and redaction with the service owner. Record check dates and evidence. A design or static rule review does not prove the signal is present in production or that an on-call process is effective.
