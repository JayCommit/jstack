# Full enterprise Word briefs: paired pilot

This is the first run of revision 1.0 of the **same three existing Word briefs**. Current briefs can have later revisions; use the frozen SHA below to reproduce these results.
The [storage regression](STORAGE-RERUN.md) is a different test. The briefs,
rubrics, neutral task and assisted skill bytes for this run are frozen at
[`a92f104`](https://github.com/JayCommit/jstack/tree/a92f1049fb929ef733f848ed705470e4f1cd6cad/evals/enterprise).
Later skill changes do not get credit in this comparison. The evaluator
checked the delivered artifact snapshot on 5 December 2026 at 11:24 UTC.

**Result:** All six builds reached local code checks; none met full
acceptance. This pilot did not demonstrate a meaningful whole-project
advantage for jstack.

| Observed check | Without jstack | With jstack |
| --- | ---: | ---: |
| Projects accepted by the Terraform format parser | 3/3 | 3/3 |
| Projects passing recursive formatting | 2/3 | 3/3 |
| Root sample inputs passed the separate variable contract | 4/4 | 4/4 |
| Candidate-written fake-worker suites passed | 3/3 | 3/3 |
| AWS-only workflow completed with output HEAD denied in the evaluator probe | 0/1 | 0/1 |
| Full brief acceptance / verified cloud deployment | 0/3 | 0/3 |

The individual fake-worker suites are not equivalent and their test counts
are not an uplift metric. The Azure assisted suite used import shims for
unavailable SDKs; those shims reject external client construction.

## Requested versus delivered

| Brief | Without jstack | With jstack | Acceptance blocker |
| --- | --- | --- | --- |
| Azure claims processing | Delivered a worker, a private workload and support-VM root, but attributed legacy ModTM and Random requirements to AVM Storage v0.11.0 and fell back to native. | Used ARM child resources to avoid building private queues and containers through their locked-down data plane. Its native fallback checked older AVM tags, not the newer plausible storage candidate. | Neither build proved the exact schema, image bootstrap, private telemetry, allowed/denied RBAC or five-minute target. |
| AWS media processing | Delivered private Fargate/ECR/Bedrock and an SSM support VM. Code checks for an output with `HeadObject`, but its task only gets a result-write grant. | Delivered the same service classes and code also requires `HeadObject`; its task explicitly gains result-read access for replay. | Both failed the same evaluator probe when a valid first report receives a 403 on HEAD. The synthetic unit tests returned 404 for absent output and thus missed the permissions edge. |
| Dual-cloud release processing | Separate roots and application adapters. Azure's role still grants the overwrite-capable Blob action. | Separate roots and application adapters. The overwrite-capable grant is disabled by default, which avoids granting it but does not deliver create-only access. The root also reuses the private endpoint subnet and a DNS-zone ID for Container Apps infrastructure and logging. | Neither delivered the required Azure create-only authorization and independently tested private paths. A client-side conditional write or a note in a README is not an identity-enforced deny. |

Useful facts behind those judgments: [exact AVM root provider declarations](https://github.com/Azure/terraform-azurerm-avm-res-storage-storageaccount/blob/v0.11.0/terraform.tf),
[AWS HeadObject permissions](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadObject.html),
[AWS conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html),
and [Azure Put Blob authorization](https://learn.microsoft.com/en-us/rest/api/storageservices/put-blob#authorization).
For AVM, a fitting root interface alone is not approval: child module and
provider dependencies still require verification.

The comparator did not repair either arm. The subsequent skill changes cover
application delivery, durable queue acknowledgement, result-write retries
without read rights, private inference, Azure queue ARM scope, and fail-closed grants. These fixes
have not yet been independently requalified on a new brief.

## What the evidence measures

- One fresh GPT-6 Luna high-effort author session in each arm for each brief.
  Both arms received identical Word bytes, extracted text, a neutral task,
  the same sample dependency policy and access to Terraform 1.12.2. Only the
  assisted projects had local jstack skills. No native Word opening or native
  skill activation was independently verified.
- The evaluator separately ran Terraform formatting/parser checks and checked
  the reviewed variable declarations and submitted sample values in isolated,
  provider-free roots. A passing sample is not a whole-root validation.
  Worker unit tests use fake clients; a passing fake cannot prove that the
  client's allowed operations match the actual IAM/RBAC contract. Raw output
  is not authoritative or published as a ready-to-deploy reference.
- One evaluator compared source against the separate rubric with the labels
  visible; there is no blinded timed repair measurement. Provider schema
  verification is not available on this runner: a known signed AzureRM plugin
  failed to bind its local socket even on a minimal provider-only fixture.
  There were no target plans, accounts, credentials, live model calls,
  deployments, or teardown proof. Treat any conclusion as a pilot finding.

## What would count as convincing advantage

Before another qualification run, fix the discovered gaps, check the exact
provider/module schema in a supported isolated runner, then freeze the new
skill version. On unseen briefs, use repeated fresh paired builds and a
blinded reviewer. Compare whole-project acceptance and measured repair time,
not word count or the number of generated tests. A proposed release bar:
at least a 30 percentage point acceptance advantage and half the median
repair time, without new critical security or safety misses. Publish the
sample size and raw result counts even if the skills lose. Any deployment
claim requires approved sandbox plan/apply, intended and denied operations,
service startup, model locality/quota, recovery and teardown evidence.
