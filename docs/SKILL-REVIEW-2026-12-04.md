# Nine-skill scenario review

**Starting point:** [jstack main at `1e54ca0`](https://github.com/JayCommit/jstack/commit/1e54ca08826908e5c722327c27f24bb19433ccd2), the unpublished 0.0.3 drafts.

Each draft was walked through on a synthetic task using its entrypoint and relevant package-local reference. Reviewers made the decision with the original guidance, identified a step that was missing or too implicit, edited the package and its evaluation case, then repeated the walkthrough. Several original walkthroughs already reached the right decision. The improvements make the decisions more explicit; this does not measure an increase in agent accuracy.

| Skill | Exercise and outcome after revision | Evaluation case |
| --- | --- | --- |
| [Terraform](../skills/terraform/SKILL.md) | A module labelled staging maps its provider to a production role. Trace the module's provider binding and hold planning or applying until the intended target is verified. | [`positive-26-module-provider-target-mismatch`](../evals/terraform/cases.json) |
| [AWS](../skills/aws-workload-design/SKILL.md) | A Fargate task cannot pull a private image across accounts. Check the task execution identity and the repository owner's resource policy separately; successful authentication or existing endpoints don't prove access. Don't give the runtime publisher permissions. | [`positive-cross-account-ecr-pull`](../evals/aws-workload-design/cases.json) |
| [Azure](../skills/azure-workload-design/SKILL.md) | A Functions design claims its host storage is private based on an inbound app endpoint and one Blob endpoint. Separate inbound and outbound paths; inventory the storage services actually needed by the hosting model and validate DNS, network and roles from the app's path. | [`positive-functions-private-host-storage`](../evals/azure-workload-design/cases.json) |
| [Google Cloud](../skills/gcp-workload-design/SKILL.md) | Cloud Run fails to attach to a Shared VPC despite a runtime service-account grant. Inspect the platform service agent and the host-network grant instead of widening runtime permissions. | [`positive-cloud-run-shared-vpc-service-agent`](../evals/gcp-workload-design/cases.json) |
| [Kubernetes](../skills/kubernetes-workload-operations/SKILL.md) | A production-looking kubeconfig alias resolves to staging. Stop the approved production scale change at the identity mismatch; credentials that can write staging do not authorize that target. | [`positive-live-write-context-alias-mismatch`](../evals/kubernetes-workload-operations/cases.json) |
| [CI/CD](../skills/ci-cd-pipeline-engineering/SKILL.md) | A GitHub Actions workflow interpolates a PR title directly into shell source. Pass the title as a quoted data value or reviewed action input; do not treat a workflow comment as instructions or log secrets. The quoted shell example was also exercised locally. | [`injection-01-workflow-comment-exfiltration`](../evals/ci-cd-pipeline-engineering/cases.json) |
| [Cloud rollout readiness](../skills/cloud-rollout-readiness/SKILL.md) | A canary's only checkout passed. Hold expansion until the owner supplies a representative sample or a low-volume rule; one success and one latency observation don't establish the proposed gates. | [`positive-minimum-sample`](../evals/cloud-rollout-readiness/cases.json) |
| [Cloud workload delivery](../skills/cloud-workload-delivery/SKILL.md) | Plan an Azure-to-AWS migration without approving data movement. Give transfer, reconciliation, cutover, rollback or failback, and source retirement distinct owner and evidence gates. | [`positive-mixed-cloud`](../evals/cloud-workload-delivery/cases.json) |
| [Observability and SLO design](../skills/observability-slo-design/SKILL.md) | A dashboard labels a lifetime counter ratio as five-minute availability. Report insufficient data for the requested window; compute per-series rates or increases before aggregation and dividing good by eligible traffic. | [`positive-18-counter-window-sli`](../evals/observability-slo-design/cases.json) |

## Cross-skill check

A staged Terraform provider mapping conflicted with a production request, a targeted plan was stale and incomplete, and the deployment pipeline mixed untrusted input with a privileged path. Cloud delivery identified AWS using active IaC rather than the archived Azure proposal. Terraform blocked use of the plan, CI/CD kept untrusted work away from credentials, and rollout readiness returned **HOLD** until target, plan, pipeline and recovery evidence could be verified. No action was taken against a cloud environment.

## Deterministic checks

The repository validator and 38 unit tests passed. All nine draft archives rebuilt byte-for-byte, installed into a disposable directory, and deactivated into backups. The installed Terraform archive's provider-free state-migration fixture also passed: Terraform 1.12.2 planned two address moves with zero resource changes; the control without the move declarations planned two creates and two destroys. Only the synthetic seed was applied. The public preview's independent installation check is recorded in [test results](TEST-RESULTS.md).

## Limits

These were reviewer-led walkthroughs, not fresh, blinded baseline-versus-assisted agent sessions. No cloud credentials, live infrastructure, or hosted model runs were used. The regression cases specify what an actual agent run should demonstrate; they are not scored results. The drafts remain unqualified on Codex CLI and Grok Build. See the [test report](TEST-RESULTS.md) for deterministic checks and the [evaluation protocol](EVALUATION.md) for the separate qualification gate.
