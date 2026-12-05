# AWS and Azure production-oriented hardening

The [sealed code revision](https://github.com/JayCommit/jstack/commit/5d74ea9d69ea81b484bae0f7a827af4360de33be)
passed all four [whole-project jobs](https://github.com/JayCommit/jstack/actions/runs/47521704157)
and all four [Linux and Windows quality jobs](https://github.com/JayCommit/jstack/actions/runs/47521704091)
on 5 December 2026. These receipts supersede the earlier whole-project
results **for these source digests**:

- AWS Harbourlight: `65ec0c411c02acafc221087df509aeb007d186b8c83264a51b69451214374a30`
- Azure Claims Evidence: `483443cdf4da3c7b4c56ac333e62f0e335acd86ac012903ab9132129494f430f`

| Gate | Result |
| --- | --- |
| All three actual Terraform roots | Pinned real provider validation passed, with backends disabled. No account-specific plan. |
| Both actual worker images | Built and their shipping Python entrypoints were exercised with network disabled and fake cloud dependencies. |
| AWS rollout | Source checks cover every desired count from 3 to 20. They reject the former below-floor policy, deadlock, over-cap surge, incompatible automatic AZ rebalancing, and missing service deletion guard. Actual AZ distribution and health still need readback. |
| Azure watchdog | Durable content-free markers cover invisible unfinished work. Independent tests exercise stale, empty, unseen and unobservable work, with no message peeking. Post-commit cleanup and acknowledgement failures do not poison durable work. A deliberate reversal reintroduced the invisible-job miss and failed the probe. |
| Local suites | 22 AWS source tests, 29 Azure source tests and 158 repository tests passed (2 repository skips). Restoring permissive duplicate-field parsing also failed the Azure worker test. |
| Installable packages | 9 candidate archives rebuilt identically. Each installed and deactivated in isolation; each rollback restored verified v0.0.2 archive bytes. This is not signed provenance or native host qualification. |

A single private synthetic paired diagnostic used fresh GPT-6.1 Sol
medium author sessions and the same Word brief extraction. One read
the supplied skill files, while the other received no skills. A
separate reviewer received only anonymous candidates and the rubric.
Both passed the rollout arithmetic and representative write-before-ack
checks, and neither earned full acceptance. The reviewer found an
ambiguous-input miss in the skill-assisted arm. The verification
guidance now calls for testing that class of input. After receiving the
finding, a fresh repair pass read the revised skills and fixed parsing,
scoped task-role trust and formatted the candidate; all 12 local tests
passed, but provider validation and image tests for that candidate were
not run. The repair is not part of the blinded pair. This diagnostic
does not establish skill superiority or native activation.

No cloud credentials, cloud account APIs, target plans, apply, image
publication, or deployments were used. Actual IAM/RBAC and routing,
capacity under approved quota, monitoring delivery, drift, recovery and
production change approval remain separate gates. See
[release acceptance](RELEASE-ACCEPTANCE.md).

## Shutdown and partial-failure follow-up

On [`237a44c`](https://github.com/JayCommit/jstack/commit/237a44ccf38f9eff716c6911688f4083e1624a3d),
all three actual Terraform roots and both worker images passed
[whole-project CI](https://github.com/JayCommit/jstack/actions/runs/47522366321).
That CI checked the following source digests:

- Harbourlight: `24c06365e10234ecd61de74e205eba8f582f163f9fd1c80c0c5afeaca4fbeee2`
- Claims Evidence: `098051d1912fb96627d4268059a861009d9948b31d04bfe186d5f7407e47ab61`

- **AWS:** The shipping entrypoint now stops starting new work once it
  observes SIGTERM. The probe delivers the real signal without networking
  while a long poll, input fetch, model call, write conflict, confirmed write
  or ambiguous write is in flight. It verifies no new expensive work at the
  next checkpoint and no acknowledgement of an uncertain write. The
  retained receipt can replay without reading or overwriting the durable
  report. Removing the shutdown checks makes the probe fail.
- **Azure:** The old worker sent poison twice on the final delivery if the
  first transfer succeeded but source acknowledgement timed out. The new
  entrypoint test requires one transfer and a redacted failure event. With
  the real pinned Queue SDK and fake transport, an ambiguous send made four
  attempts under the old defaults and one under the explicit retry policy.
  The actual image now requires that SDK probe; it cannot silently skip it.
  Duplicate poison records across separate deliveries remain possible.
- **Local checks:** AWS 22 tests, Azure 33 with pinned packages, repository
  158 passed and 2 skipped. All nine skill packages rebuilt identically in
  two clean candidate builds. No deployment, target plan, native-agent
  benchmark or release publication was performed in this follow-up.

The [worker stop API](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_StopTask.html)
and [queue visibility](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html)
govern live AWS behavior; a signal probe cannot establish real scheduler
timing. Azure’s [retry policy](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-retry-policy-python)
and [receipt rules](https://learn.microsoft.com/en-us/rest/api/storageservices/delete-message2)
do not make send/delete atomic. Verify real rollout, queue visibility, alert
delivery, and timed recovery only under an approved sandbox change.
