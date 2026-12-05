# Whole-project offline verification results

Verified 5 December 2026 at commit [`b01aed5`](https://github.com/JayCommit/jstack/commit/b01aed5643d44e651d22095fda37415ce4db4c5b).
All four [whole-project CI jobs](https://github.com/JayCommit/jstack/actions/runs/47518663989)
and the [repository quality run](https://github.com/JayCommit/jstack/actions/runs/47518664046)
passed. These receipts are tied to the artifact digests below, not a branch name.

Two reviewed builds derived from the generated Word-HLD projects were verified:
Harbourlight on AWS and Claims Evidence Assist on Azure. These are not
standalone toy fixtures and are not cloud deployments.

| Gate | Harbourlight | Claims Evidence |
| --- | --- | --- |
| Exact Terraform project | Actual staging root passed format, backend-disabled readonly init and provider-schema validation | Actual nonprod and prod roots both passed the same checks |
| Delivered example input | Passed the provider-free variable contract | Both environment examples passed that contract |
| Actual Docker build | Official digest-pinned Python base and hash-locked wheels; image config matches the worker entrypoint and non-root user | Same checks for the real Claims Evidence image |
| Network-disabled workload drive | Five scenarios: permitted create, denied create/no ack, duplicate/no result read, conflict retry and empty poll | Seventeen tests in the image, including four independent SDK-boundary entrypoint probes |
| Historical failure | Temporary mutation reintroducing output HEAD failed the probe, as required | Broad 409/412 classification in a disposable copy failed the unrelated-conflict/no-ack probe |

The first full-root CI run found defects static checks and narrower reference
fixtures missed: AWS used unsupported alarm resource names and a scaling block,
and the Azure worker placed `pollingInterval` outside the scale object. Those
were corrected under the pinned provider schemas, not suppressed. The verifier
also refuses stale digests, undeclared lock-bearing roots, and a requested
Terraform phase with no roots. Dependency fetches in CI are from reviewed
public sources; application probes run without networking.

No credentials, target plan, infrastructure apply, cloud APIs, image
publication, or live deployment were used. Offline passes do not prove cloud
policy evaluation, private DNS, regional quota, actual startup on a managed
runtime, load, rollback, or production approval. Provider lockfiles do not
authenticate remote module bytes. These are reviewed artifacts, not proof
that a fresh model with jstack will beat a control on unseen briefs.

## Reviewed project tree digests

- Harbourlight: `d6ce5e078986632159abddb3f1eab5bb10eb80442fd6bd3c4187368bca0c478a`
- Claims Evidence: `18eb514ff18235a46fc7e15a406bab27709bd62b6b6bd2048fb028573dcda3fc`

The Azure read assignments use the scoped `Blob.List` exclusion described in
[the Azure ABAC operation reference](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-auth-abac-attributes).
CI loaded the configuration against its providers, not the effective live
role evaluation. No staging or production promotion follows from this report.
