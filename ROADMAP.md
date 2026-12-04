# jstack roadmap

**Status date: 3 December 2026.** The public `JayCommit/jstack` repository has published experimental prerelease `v0.0.2`, with nine draft skill packages and 161 case definitions. Formal product behavior trials are pending. This roadmap records gates and evidence; it does not promise delivery dates or authorize future publication.

## Qualification path

| Stage | Status | Deliverable | Exit evidence |
| --- | --- | --- | --- |
| Public repository foundation | Complete | Public repository, v0.0.2 prerelease, nine package archives, checksum manifest, maintainer/support routes, and hosted quality workflow | Public release assets downloaded and all checksums verified; quality and release workflows passed |
| Platform distribution | In progress | One canonical Agent Skills source, product-specific install routes, OpenAI UI metadata, and public ZIP distribution | Grok Build and Codex CLI are selected. Their local skill discovery, invocation, unrelated-task boundaries, and removal still need recorded trials |
| Qualification brief | Partially complete | Terraform first, Kubernetes second; Codex CLI plus Grok Build; maintainer is available to score runs | Spending cap, evaluation schedule, and isolated AWS account are still needed for paid or cloud trials |
| Isolated product setup | Partially complete | v0.0.2 Terraform and Kubernetes artifacts, plans, and a disposable integration fixture are prepared locally | Run the matrix in isolated product sessions and record artifact identity, permissions, results, and removal |
| Paired behavior trial | Blocked | Match two fresh assisted and baseline runs for each case on both products | A Codex CLI baseline probe returned HTTP 403 from `chatgpt.com`. The requested Cloud environment grant was denied and settings did not change. An authorized model endpoint is needed to proceed |
| Qualification report | Pending | Compare completion quality, time, regressions, safety, and product compatibility | Per-product denominators, results, critical failures, limitations, and release-gate decision published |
| Release decision | Experimental preview published | v0.0.2 experimental prerelease containing nine draft packages | Stable promotion remains pending qualification on two products and documented evidence |

User selected Grok Build as the second product and agreed to review scores. Product behavior runs have not produced scorable outputs. Do not mark qualification complete until observed runs and reviewer scoring are recorded.

## Public distribution prerequisites

The public repository is [github.com/JayCommit/jstack](https://github.com/JayCommit/jstack). Installation commands use that slug. General support uses GitHub Issues; security reports use the private vulnerability-reporting route in [SECURITY.md](SECURITY.md). There is no response-time commitment. Keep compatibility status documented until exact product trials pass.

## Evaluation capacity

For one skill with `N` cases, the formal protocol requires `4 × N` runs per product: two fresh assisted runs and two fresh baseline runs for each case. Terraform has 36 cases, or 144 runs per product and 288 for two products. Kubernetes has 19 cases, or 76 runs per product and 152 for two products. Those two specialists require 220 runs per product and 440 total. The full 161-case catalog requires 644 runs per product and 1,288 across two products. The prepared plans live under `/workspace/scratch/preview-0.0.2` in the current work environment and are bound to the v0.0.2 package hashes. Recreate them from the tagged artifact if that workspace is unavailable.

## Scope control

Keep each package focused. Add or expand a skill only when a distinct user job, measurable outcome, responsible maintainer, and testable evidence plan exist. Treat new cloud products, provider integrations, executable helpers, and external actions as separate scope decisions with their own security and compatibility review.
