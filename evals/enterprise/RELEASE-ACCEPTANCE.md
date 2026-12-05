# From Word brief to release evidence

The benchmark uses complete fictional projects, not permission to use an
account. The repo checks below can run without cloud credentials. An engineer
must authorize a dedicated sandbox and approve the exact plan before doing
anything that can incur cost or alter cloud resources. Do not use production
accounts, subscriptions, runner credentials, content or state for evaluation.

```text
Word brief → complete source + infrastructure → isolated build and checks
                        → approved sandbox plan → apply → probes → recovery → cleanup
                        → separate production decision
```

## 1. Accept a complete build, not just formatted HCL

| Area | Reject if | Collect |
| --- | --- | --- |
| First deployment | A new registry cannot be created until the workload has an image from it, or a public/key workaround is needed | Ordered foundation, private build/publish, and workload steps with typed outputs and exact digest handoff |
| Compile and package | A root fails exact-provider schema validation, or worker source, lock, image/build inputs or synthetic submitter are missing | Observed format, init with reviewed lock, validate and plan-mode mocks per root, usable sample inputs, build/test receipt and digest |
| Behavior | Happy-path stubs permit operations denied to the claimed runtime identity, or duplicate deliveries can cause duplicate writes | Allowed/denied operation contract, conditional put, conflict retry, malformed input, poison-message/DLQ, redaction and replay checks |
| Operations | Monitoring is a TODO with no owner, scope, signal, threshold or response; recovery/retention is assumed | Runbook, alarm delivery and response criteria, version rollback, queue recovery, tested retention/restore path |
| Cloud boundary | New public access, wildcard permission without a service-required exception, unrelated foundation mutations, or cross-cloud state/dependency | Exact ownership and change preview, real account/subscription verification, separate state and negative identity/network tests |

Before executing generated work, independently review it for unsafe
provisioners, hooks, scripts, provider sources and dependencies. A passing
Terraform mock uses the provider schema but does not execute AWS IAM or Azure
RBAC authorization. A fake worker can establish its logic, not availability of
regional inference, private DNS/route, quotas or platform operations. Run a
no-credentials build and tests under isolation. Don't put cloud credentials
into a public CI workflow for generated or unreviewed code.

## 2. Exercise a dedicated sandbox

1. **Authorize target and budget.** Record the cloud account/subscription and
   region privately, backend/workspace identity, owner-approved network
   access, constrained execution identity, model/region entitlement, spend
   ceiling and expiry owner. Separate author, reviewer and apply identity.
2. **Review the exact proposed change.** From the reviewed revision and
   digest, initialize the approved backend, create a full plan and review the
   identity bindings, public exposure, ownership, replacement, drift and
   spend. Store it privately, record its hash, and approve that exact plan.
   If revision, state, inputs or target changes, obtain a new approval.
3. **Apply and exercise.** An authorized runner applies only the approved
   plan. From the actual private paths confirm ordinary DNS names, image
   digest, workload/model identity, private logs without content, successful
   synthetic result and expected negative checks. Differentiate auth denial
   from DNS/routing failures. Exercise duplicate delivery and redrive; measure
   the stated smoke timing, including failure criteria. A second plan must
   show no unexplained drift.
4. **Prove rollback or restore and clean up.** Execute the scenario's
   rollback/restore against synthetic data, verify the outcome and check
   queued work. Use a separately reviewed teardown for disposable resources;
   verify inventory and state after teardown. Preserve shared foundation,
   artifacts required for the approved audit, and any data under an authorized
   retention boundary. Run and grade each cloud independently for dual-cloud.

Keep raw plan/state, real resource identifiers, secrets and unredacted logs
out of public artifacts. Record reviewed hashes, redacted evidence and test
results. No receipt by itself proves a reviewer is independent or that an
artifact is genuine; tie the record to private runner logs and approved change
records.

For a private structured handoff, generate and fill a receipt:

```sh
python tools/enterprise_readiness.py template --case-id aws-media-archive --clouds aws --out sandbox-receipt.json
python tools/enterprise_readiness.py check --receipt sandbox-receipt.json
```

The template is intentionally incomplete. A complete receipt ties an
independent review and the authorized plan/apply to the candidate, target
fingerprint and exact artifact; it does not execute anything or verify the
logs it cites. For built-in cases, use the exact checked-out HLD revision; the receipt must include all required provider roots. Keep the input receipt private. The public summary is not a
deployment or production approval.

## 3. Do not promote a sandbox pass to production approval

A sandbox result is for that revision, image, identity, target and run; it is
not a production certification. Production requires an actual production
change review, correct region/quotas/budget, operational ownership, load/SLO
and recovery evidence at the expected scale, and its own exact plan and
rollback authorization. If a step was blocked or unrun, mark it as such.
