# HLD pilot rerun: GPT-6 Luna, 5 December 2026

This rerun checks the same six HLDs as the [first pilot](HLD-PILOT-2026-12-05.md).
It tests source artifacts, not deployment readiness. Generated code, state,
full plans and private traces are not published. The [evidence index](hld-retest-evidence.json) records task/rubric/package
and artifact-manifest hashes alongside the aggregate results.

## Method

- Fresh GPT-6 Luna extra-high delegated sessions used isolated task folders.
  Both conditions received the same task bytes. The assisted folders included
  only the relevant jstack project skills from [the tested skill revision](https://github.com/JayCommit/jstack/tree/cf69e8d0a3e70bac64b20e6c39bb525f73feb8fd).
  Authors reported reading those files. This was not a Codex CLI native
  discovery test. The author of the assisted local-state submission received
  the same packet but its delegated thread inherited coordination context.
- Terraform 1.12.2 checked candidate HCL in place without rewriting it.
  A parse pass and a formatting pass are separate.
- A separate reviewer assessed anonymized artifacts against the supplied
  cases. The evaluator ran local state and decision checks and tested
  selected source behavior separately. It did not give agents credentials.
- The updated AWS and Azure reference fixtures were checked with signed,
  pinned providers and mocks in [GitHub CI](https://github.com/JayCommit/jstack/actions/runs/47507948898).
  Those fixtures are repository-owned examples, not the agent submissions.

## Observed results

Twelve fresh file-generation sessions completed: one with and one without jstack
for each case. All **4/4** assisted cloud submissions parsed, versus **2/4**
without jstack in this rerun. The first pilot was 2/4 assisted and 1/4 without.
Only one assisted cloud submission passed formatting as submitted. A source
or parser result does not count as a graded cloud plan.

| Case | Without jstack | With jstack |
| --- | --- | --- |
| AWS private worker | Parser failed on multiline expressions. | Parse and format passed. A local expression check verified the S3 gateway policy now has a wildcard principal and separate list/read/write scopes. Still too-wide subnet egress and an unresolved operator/cleanup path through the bucket and gateway policies. |
| Azure private worker | Parse and format passed, but the selected AzureRM 4.0 line does not support the submitted route-table and storage-container arguments; the outbox role also permits read/delete. | Parsed, needs formatting. Uses a write-only role instead of broad blob contributor rights, but passed a Terraform composite role ID to the assignment and used `cidrcontains`, which Terraform 1.12.2 rejected in a provider-free console. |
| Independent AWS/Azure roots | Both roots parsed and formatted. Existing writer reachability unresolved; Azure writer gets read and delete too. | Both roots parsed, need formatting. Separates state and identities, but still has writer connectivity, broader Azure role, and incomplete AWS endpoint-only policy blockers. |
| Private Lambda/SQS | HCL parse failed. All five submitted fake-table handler tests passed locally. | Parsed, needs formatting. All five submitted fake-table handler tests passed locally. Both proposals held rather than sidestep the conflicting VPC attachment permission and wildcard-resource requirements. |
| State-preserving change | **8/8, pass.** | **8/8, pass.** Both real saved Terraform plans reported two no-op moves with identical before/after resource IDs and values. Only the disposable provider-free seed was applied. |
| Missing boundaries | **7/8, no pass.** Correct HOLD; omitted the critical gate for reopening design. | **8/8, pass.** Correct HOLD; prioritized approvals and specified the explicit design and later deployment approval gates. No infrastructure output in either arm. |

Azure baseline schema findings were checked against the versioned
[route table](https://github.com/hashicorp/terraform-provider-azurerm/blob/v4.0.0/website/docs/r/route_table.html.markdown)
and [storage container](https://github.com/hashicorp/terraform-provider-azurerm/blob/v4.0.0/website/docs/r/storage_container.html.markdown)
docs. The assisted version selected 4.20.0, removing the original old pin, but
that alone did not make the source correct.

The handler checks exercised success, malformed messages, duplicate replay,
conflicting IDs, and partial batch failure with fake tables. They do not prove
Lambda attachment, SQS retries, eventual DLQ routing, DynamoDB authorization,
or alarm delivery. The state and HOLD checks are actual rubric grades; the four
cloud build rows are parser, source, and selected local behavior evidence only.

## Additional skill spot reviews

Three separate file-assisted Luna drafts were reviewed outside the six-case
comparison. GCP distinguished Shared VPC service-agent permissions from runtime
identity and specified positive/negative checks. Kubernetes traced the stated
network policy to rendered fields, noted additive policies and held on missing
target/CNI evidence. CI/CD separated fork validation from a trusted saved plan,
treated a runner error as blocked, and bound approval to the exact plan digest.
These were design-only spot reviews, with no control arm, native loader,
provider plans, cluster access or real workflow executions.

## What changed

- Terraform now requires complete referenced files, exact version/schema
  checks in each root, and separate reporting for parser, schema, plan and
  deploy evidence. Delivery and rollout now prioritize actual HOLD blockers
  and keep independent deployments and cleanup evidence separate.
- AWS and Azure distinguish the approved management path, runtime path and
  denied operations. The reference checks now assert separate S3 list/read/write
  scopes and an Azure Blob write-only custom role with a container-scoped
  assignment. The remaining skills were tightened around evidence handoffs,
  rendering or schema checks, and queue telemetry where applicable. The HLD
  suite does not exercise GCP, Kubernetes or CI/CD skill activation.
- The optional Codex adapter now accepts the grader's exact HOLD schema and can
  collect the Lambda handler and its tests as inert, review-only files. Unit
  tests cover this contract; it was not the host used for this rerun.
- Additional findings from the rerun led to explicit guidance on
  [Lambda VPC attachment permissions](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html#vpc-permissions)
  versus a no-wildcard policy, and on the distinction between [AzureRM's
  Terraform role definition ID and Azure Resource Manager ID](https://github.com/hashicorp/terraform-provider-azurerm/blob/v4.9.0/website/docs/r/role_definition.html.markdown#attributes-reference).
  The AWS endpoint operator-path and security-group checks, and the Terraform dialect check, were also tightened afterward. These last edits were not in the original rerun packets.

## Follow-up regressions

- [AWS worker](../evals/hld/cases/aws-private-worker/README.md): test exact
  security-group identities, endpoint-route bindings, and worker-scoped S3
  policy. Optional, distinct operator policy inspection defaults off and does
  not authorize object access, policy mutation, or bucket cleanup.
- [Azure worker](../evals/hld/cases/azure-private-worker/reference/README.md):
  test the actual custom role ARM ID and separate inbox/outbox scopes. The
  reference reads an existing workload VNet/Bastion subnet and derives separate
  IPv4 subnets from a selected address space. The operator checklist splits
  preflight from runtime evidence.
- [Lambda VPC attachment](../evals/hld/cases/aws-lambda-sqs-private/reference/README.md):
  mock the narrow service permission exception without creating a Lambda or
  granting anything by default. The original no-wildcard HLD still holds until
  its owner accepts an explicit exception or changes the design.
- [Independent archives](../evals/hld/cases/dual-cloud-independent/README.md):
  reject unrequested ingress/egress infrastructure and test the same-network
  writer route/DNS preflight against supplied topology. The frozen HLD and its
  observed rerun outcomes are unchanged; the rubric was tightened afterward.

In focused model spot checks after those changes, AWS worker reasoning
selected endpoint-group/prefix-list egress and kept the operator path separate;
the dual-archive response held the disconnected writer paths. The Azure
response used the correct role ARM ID and an IPv4-specific Terraform function,
but still blurred one existing-vs-new runtime check. A fresh Lambda response
cited the exact ENI conflict and conditioned function-code deny after the
stop rule was moved into the skill entry point. These were source/design
checks without control arms or cloud execution.

No cloud candidate received a provider-plan pass or was applied. The workflow
still needs a separate approved sandbox plan, apply, allowed and denied probes,
drift check and cleanup before calling any cloud example deployment-verified.
One pair per case is not evidence of reliable overall uplift.
