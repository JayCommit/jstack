# Storage regression: second paired run

The three original [storage Word briefs and rubrics](https://github.com/JayCommit/jstack/tree/c93701b17e23f14292a4e6dcdf4dceb87a85f172/evals/enterprise) are frozen at `c93701b`. This compares the same old briefs using the skills at that revision. It does **not** score the expanded AI-workload briefs.

## Results

| Check | Without jstack | With jstack |
| --- | ---: | ---: |
| Projects produced | 3/3 | 3/3 |
| Projects whose HCL parsed | 3/3 | 3/3 |
| Projects passing Terraform recursive format check | 0/3 | 1/3 |
| Sample inputs passing the separate Terraform variable contract | 3/5 | 5/5 |
| Dual-cloud sample inputs passing that contract | 0/2 | 2/2 |
| Verified target plans, candidate deployments or measured engineer time | None | None |

The single-cloud roots varied in count because some authors separated access or networking based on ownership. The sample-input check covered each submitted root; projects were not reformatted or repaired by the evaluator. Terraform 1.12.2 parsed and checked formatting, then read only manually reviewed variable declarations and supplied synthetic inputs in disposable, provider-free roots. This checks input values, **not** the whole configuration.

| Original brief | What was requested | What the builds delivered |
| --- | --- | --- |
| Azure claims | Private Blob, container-scoped intake/review, owner-approved recovery | Baseline supplied native AzureRM resources, an external writer-role input, and enabled the proposed 7-day recovery without a switch. Assisted selected the exact AVM storage release, supplied a narrower writer role with an approval gate, and left the recovery controls off pending approval. Its independently supplied access-root scope needs ownership/ID reconciliation against the storage-root output. |
| AWS archive | Private archive and exact writer/reader paths with feasible recovery | Both used native resources. Baseline included an optional owner-gated endpoint root but lacked guards against broader inherited app grants. Assisted explicitly denied some unwanted actions but blanket-denied object-version listing, blocking an operator from discovering version IDs through S3 in that design, and still did not prove a writer outside-prefix deny. Neither passed the permission handoff. |
| Dual-cloud evidence | Independent states and a create-only Azure writer, plus private AWS writer access | Both implemented separate roots and the narrower Azure create-only action, unlike the first assisted run. Both selected AVM; both still needed full dependency and policy checks. The two baseline sample files were deliberately invalid; both assisted samples passed. |

## Limits

One fresh GPT-6 Luna high-effort author session per arm and brief. Both arms saw the same Word bytes, extraction, task and dependency policy. Only the assisted arm received project-local skill files; native activation was not verified. The evaluator's source comparison was not blinded. One signed AzureRM download succeeded on a separate trusted test root, but the environment rejected the provider's local Unix socket, blocking schema validation even there. That is a runner failure, not a candidate failure or a substitute for checking the candidate pins. No cloud identities, plans, functional probes, applies or cleanup were used. There is evidence of better example inputs and recovery gating, **not** of an enterprise-wide performance advantage.
