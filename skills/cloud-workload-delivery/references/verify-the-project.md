# Verify the project you built

When asked to turn a design brief into a deployable project, own the build
through independent, reproducible verification of the full deliverable.
Do not stop after instructions, formatting or a separate reference fixture.
Start with one coherent implementation and one observable workflow. Add
branches or alternatives only when a real constraint needs them.

## 1. Pick the acceptance path before authoring

Describe the actual entry point and observable result in a few lines. Name
the real Terraform root(s) and environment boundaries, the exact workload
startup command or image entrypoint, the allowed operation, the denied
operation and the expected side effects. Identify where the app may legitimately
stub an external dependency. Do not stub the code whose behavior is being
judged. Keep fixture credentials synthetic and isolated.

For an availability floor, calculate the minimum healthy and maximum total capacity at each rollout step, including platform rounding and surge; repeat at minimum and peak scale. For asynchronous age targets, measure elapsed time since acceptance for every non-terminal job, not just an item the consumer can see now. If the platform only exposes a proxy, state what it misses and test that lost coverage triggers a separate signal or an explicit HOLD.

Prepare a compact verifier handoff: brief and candidate revision/hash, roots,
entrypoint, input sample, expected results and the known limits. Keep the
grading probes separate from prompts given to competing build agents. An author
test helps find defects, but is not an independent acceptance decision.

## 2. Run against the exact generated artifacts

- On every reviewed Terraform root, check format, real provider lock and
  plugin schema, backend-disabled initialization, and validation. Resolve
  the exact provider/module graph, not just the Registry name. Compile the
  actual root, not only a variables sample or a separate provider mock.
- Where the build includes a container, build its actual Dockerfile with an
  approved pinned base. Run the real workload entry through isolated adapters
  without credentials or network. A unit test that calls an internal helper
  instead of the real entry is not equivalent.
- In that offline drive, prove the first allowed operation succeeds and is
  acknowledged after a durable write; deny the write and check there is no
  acknowledgement. Exercise replay and conflict. Fake cloud clients must
  enforce the declared permissions instead of accepting forbidden calls.
  For structured ingress, probe ambiguous encodings (such as repeated JSON
  keys) through the entrypoint: reject or use an explicitly agreed canonical
  representation before data access or success acknowledgement. Test
  malformed data even when ordinary invalid values already fail.
  For asynchronous work, interrupt the real entrypoint at receive, before
  expensive work, before a new write, and after a confirmed or ambiguous
  write. Simulate a lost acknowledgement after a durable quarantine send
  on the last receipt; it must not enter the business retry path again.
  Verify which layer owns replay, including actual SDK retry defaults.
  The resulting status says *offline behavior verified*, not that the cloud
  will enforce the same policy.
- Have a non-author run the same checks against the exact revision. If a
  reviewer finds a gap, reproduce it in a disposable copy, encode the
  constraint where code or configuration can enforce it, fix, then rerun.
  A test for a historical bug has to fail on the known-bad behavior and pass
  on the corrected project. Do not change the test or expected permissions
  just to get a pass.

Do not execute an arbitrary generated project as part of automatic review.
Inventory first. Review source, dependency locks, Terraform extension points,
Dockerfile, and app/test entrypoints; then bind the reviewed tree hash and
run with no credentials or metadata access in an appropriate isolated runner.
A content hash identifies what was reviewed; it is not review, permission,
or a sandbox. Dependency downloads for reviewed exact versions are a separate
controlled step, never permission to talk to AWS or Azure APIs.

## 3. Give a useful stop decision

Distinguish **failed** (observably wrong), **blocked** (known prerequisite),
**not run** (no evidence), and **passed**. For each failure or block give the
exact root/command and smallest next correction. Invalidate the verdict when
a new digest changes the tested build; re-verify that change. The lowest
missing required check sets the claim: a working worker is not infrastructure
validation; schema validity is not a real target plan; a plan is not deploy.
Keep deploy, real identities, cloud services, spend, and customer data out of
offline acceptance. Production claims require the separately authorized
[deployment gates](deployment-handoff.md).
