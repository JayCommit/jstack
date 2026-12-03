# jstack roadmap

**Status date: 3 December 2026.** The public `JayCommit/jstack` repository is at experimental prerelease `v0.0.1`, with eight draft skill packages and 132 case definitions. The v0.0.2 candidate contains nine draft skills and 161 case definitions. Formal product behavior trials are pending. This roadmap records gates and evidence; it does not promise delivery dates or authorize future publication.

## Qualification path

| Stage | Status | Deliverable | Exit evidence |
| --- | --- | --- | --- |
| Public repository foundation | Complete | Public repository, v0.0.1 prerelease, package artifacts, active documentation, maintainer/support routes, security settings, and hosted quality workflow | Public URL and release assets verified; workflow passes; private vulnerability reporting and repository security controls enabled |
| Platform distribution | Documented locally | One canonical Agent Skills source, product-specific install routes, OpenAI UI metadata, and ChatGPT ZIP workflow | Each named product surface has a recorded discovery, invocation, unrelated-task, and removal trial |
| Qualification brief | Pending maintainer decisions | Pick one skill, intended users, product surfaces, model/settings, owner, reviewer, budget, and target dates | Written scope, exact run budget, reviewer and timeline approved before paid or external trials |
| Isolated product setup | Pending | Install the exact selected package in disposable projects; prepare matched baseline and assisted sessions | Discovery, intended activation, unrelated-task boundary, removal, and artifact identity recorded for each named surface |
| Paired behavior trial | Pending | Run cases under the [evaluation protocol](docs/EVALUATION.md) with matched inputs and controls | Every case has two fresh assisted and two fresh baseline sessions per product; critical actions have independent evidence |
| Qualification report | Pending | Compare completion quality, time, regressions, safety, and product compatibility | Per-product denominators, results, critical failures, limitations, and release-gate decision published |
| Release decision | Pending | Select an experimental or stable release scope | [Release procedure](docs/RELEASING.md) passes for exact artifacts; support contact, security reporting, compatibility claims, and rollback path are verified |

Dates and budgets are unset because the maintainer has not specified capacity, product access, or spending limits. Set them in the qualification brief; do not invent deadlines or reduce case coverage silently.

## Public distribution prerequisites

The public repository is [github.com/JayCommit/jstack](https://github.com/JayCommit/jstack). Installation commands use that slug. General support uses GitHub Issues; security reports use the private vulnerability-reporting route in [SECURITY.md](SECURITY.md). There is no response-time commitment. Keep compatibility status documented until exact product trials pass.

## Evaluation capacity

For one skill with `N` cases, the formal protocol requires `4 × N` runs per product: two fresh assisted runs and two fresh baseline runs for each case. A 14-case skill requires 56 runs per product and 112 across two products. The full 161-case candidate requires 644 runs per product and 1,288 across two products. Use the evaluation planner before scheduling a campaign and budget reviewer time as well as model runs.

## Scope control

Keep each package focused. Add or expand a skill only when a distinct user job, measurable outcome, responsible maintainer, and testable evidence plan exist. Treat new cloud products, provider integrations, executable helpers, and external actions as separate scope decisions with their own security and compatibility review.
