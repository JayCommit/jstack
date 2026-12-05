# Handoff for a deployable workload

Use this when a brief asks for a build an owner can deploy, not just architecture
or example HCL. Deliver the complete working tree and independently testable
release interfaces. An environment owner may have to supply approved inputs and
authorize execution; they should not have to finish implementation or guess
which bootstrap commands were omitted.

## Make the first deployment possible

1. **Draw the deploy order before writing code.** List existing, created and
   separately approved dependencies. Show which phase creates the private
   registry, private endpoints, identity/role bindings, KMS keys, queues and
   state, and what phase consumes their exact outputs. A deployment that
   requires an image digest before it can create the only registry capable of
   holding that image has a cycle. Split ownership/roots if necessary or use an
   already-approved pre-existing registry. Do not solve a cycle by opening a
   temporary public endpoint, doing an undocumented targeted apply or giving
   the worker deployment credentials.
2. **Define the repository entry points.** Include the dependency lock and
   rules for installing exact reviewed dependencies; build definition,
   application sources and fixtures; environment input schema and usable
   synthetic tfvars; backend bootstrap/locking and who owns it; plan,
   deployment and verification runbook. Give commands in order, working
   directories, output names, stop conditions and who runs each command.
   Review all configuration in the actual tree before treating it as safe.
3. **Build and run the artifact you intend to release.** Pin/verify the base
   image and runtime dependencies; build from a named immutable revision
   and test the resulting image or deployable artifact against local stubs.
   Record the digest, platform, dependency scan and provenance. Make the
   workload accept the exact approved digest from its private publishing
   phase. Do not call a Dockerfile or a mutable tag a verified image.
4. **Walk deployment and runtime separately.** For build, pull, start,
   queue/object/model access, logs and office/on-call access, list each API
   operation, caller identity and trust, destination, private DNS/route and
   effective authorization. Include actual startup on private endpoints, not
   only a health check from the runner. Exercise success, wrong role, wrong
   resource, non-private path, contention, throttling and malformed content
   against the same permissions the deployment intends to use. A mock that
   grants an extra operation is not a permission test.

## Check in increasing order of authority

| Stage | Evidence required | Never infer |
| --- | --- | --- |
| Static and isolated | Formatting, signed/verified dependency pins, provider schema and validation in every root, usable sample contract, policy assertions and worker tests | An authenticated plan or successful provider API call |
| Built artifact | Tested pinned image/build digest and release artifact inventory; scan findings resolved or explicitly held | A successful image pull or app startup |
| Sandbox | Approved isolated target and budget, exact saved-plan review, same plan applied by the authorized runner, running version and intended/denied probes, bounded retries, redaction, smoke timing, second plan, rollback/restore and cleanup inventory | Production permission, load, SLA or security approval |
| Production change | Approved target and release identity, new exact plan and impact review, platform/data/security/on-call owners, capacity/SLO criteria, rollback and stop conditions | Approval based only on passing the sandbox |

Do not run a credentialed plan or apply from a generated script or project
without source review and explicit environment permission. Use short-lived and
purpose-scoped identities where available; check effective target, backend and
workspace, revision, lockfiles, input identities and registry digest before a
plan. Keep saved plans, state and credentials private. Bind the approved
change to the exact saved-plan digest and target; replan if revision, input or
state changes. A teardown needs its own preview, approval and ownership check;
never delete foundation resources to make a cleanup test green.

## Recap without overclaiming

Ship one brief acceptance record per root. Name which commands actually ran
and link or fingerprint safe logs; use **not run**, **blocked**, **failed** or
**passed** per check. Record an unimplemented or failed requirement as such,
not as a future runbook step that earns a pass. Stop the affected work if the
only available workaround widens access or changes residency. Use a
production-ready label only when the specific release and environment meet
their own acceptance and change-review gates. Otherwise say **source
validated**, **artifact tested**, **sandbox exercised**, or state the exact
blocker.

Sources: [Terraform validate](https://developer.hashicorp.com/terraform/cli/commands/validate),
[saved plans](https://developer.hashicorp.com/terraform/tutorials/cli/plan),
[backend configuration and credentials](https://developer.hashicorp.com/terraform/language/backend).
