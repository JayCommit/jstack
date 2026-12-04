# Sequential AWS queue-worker project

Run **Sequential OpenRouter project build** on the default branch. Only intentional
changes to the launch marker on main also trigger it automatically. Other changes
do not spend project-pilot quota. Keep the repo Actions secret `OPENROUTER_API_KEY`
for OpenRouter. The runner no longer requires a full-run quota reservation. It
tries the live free endpoint and stops at the first provider failure, without retrying
or changing models. The maximum is nine stages × three model steps; the provider
may count additional requests or throttle. The model-price check, pinned free model,
no paid fallback, per-stage timeout and trace cost checks remain mandatory. No cloud logins, OIDC token, shell
tool, repo write token, or real infrastructure actions are exposed to OpenCode.

One fresh session at a time loads exactly one native package and creates a stage
work product. The next stage receives the earlier accepted work products as data.
No fake handoffs get inserted after a failure. Missing loads, malformed output,
unsafe decisions and failed local checks stop the run.

| Stage | Work product |
| --- | --- |
| Cloud workload delivery | Route a synthetic workload to AWS and bound the release scope |
| AWS workload design | SQS + Lambda design; timeouts, visibility, batch, retry and concurrency settings |
| Azure workload design | Azure portability assessment, including identity and poison messages |
| Google Cloud workload design | Google Cloud portability assessment, including caller/runtime identity |
| Kubernetes workload operations | Pull-worker operational review, resource and drain recommendations |
| Terraform | London region, generated Terraform variable inputs, and mocked verification strategy |
| CI/CD engineering | PR validation, OIDC and exact-revision human deployment gate |
| Observability & SLOs | SLO and backlog/DLQ alarm settings |
| Cloud rollout readiness | Evidence-based HOLD, owner, stop and recovery criteria |

The trusted renderer builds real Terraform and a ZIP-packaged synthetic worker
using model-selected, validated settings. It never executes model-authored code,
HCL, workflow files, or commands. The checks install a lock-verified provider
and run `terraform validate` plus two mocked plans; the preflight also tests the
handler's partial-batch behavior locally. Evidence from these checks is passed to
the rollout stage. AWS is the only implementation target; the other clouds and
Kubernetes are design reviews, not builds or deployments.

The run summary and the **jstack-sequential-project-results-attempt-N** artifact report
stage acceptance, native skill loads and the offline checks. A complete run
also attaches `aws-project.zip` with the module, worker bundle, generated settings
and structured handoff. A partial run attaches the accepted handoffs but does not publish a project bundle. The notes are model-generated and require review. The
machine gates check schema and selected invariants, not all prose claims. No
baseline, account deployment, measured SLO, or enterprise qualification is implied.

For details: [AWS SQS configuration](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html),
[AWS partial batch failure handling](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html),
and [HashiCorp provider mocking](https://developer.hashicorp.com/terraform/language/tests/mocking).
