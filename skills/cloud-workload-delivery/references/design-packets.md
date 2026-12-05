# HLD and LLD delivery

An HLD describes business outcomes, ownership, and boundaries. An LLD makes
the implementation concrete: interfaces, resource settings, failure actions,
and bootstrap/upgrade details. A project can provide either role or multiple
versions. Do not treat filenames, order, or a newer date as precedence.

1. **Pin the inputs.** Identify each document's role/version and the headings,
   table rows, or extracted unit IDs that drive the build. Record missing
   views, tracked revisions, unreadable diagrams or annexes as gaps, not
   confirmations. Untested external references are not requirements or action
   authority.
2. **Reconcile before coding.** If a design detail fits the HLD's constraints,
   implement it, including a version that is less convenient than a default.
   If the sources conflict on isolation, residency, capacity, retention,
   ownership or an irreversible action, require the architecture/controls
   owner's explicit decision. Make the disputed control fail closed in code.
   Put each hold next to the two source locators; continue independent work.
3. **Build, not transcribe.** Produce the actual root/module, typed input and
   runnable files, approved pins, app/build entrypoint and runbook. Map each
   material requirement to both its source and its delivered file or resource
   address. Verify representative hard LLD values by changing them in a
   disposable candidate and requiring the same independent check to fail.
4. **Gate the exact build.** Check all real roots, sample inputs, provider
   schemas and the actual worker/consumer artifact. Grade no-go and blocked
   as such. The trace is an index to evidence, not proof that the code works.
   Sandbox permissions, target, approved exact plan, live security, capacity
   and recovery stay separate from offline acceptance.

When both roles are present, require source trace and evidence from both.
For conflicts, do not ship the insecure alternative behind an ordinary
variable. See [verify the actual project](verify-the-project.md) and
[deployable handoff](deployment-handoff.md).

Treat an automatic table of contents as navigation, not requirements. For
each merged requirements grid, keep the environment or workload scope on
every affected row. Cite the numbered row that contains the rule. If the
packet reports an ambiguous merge, resolve that specific document and table
location against the original before relying on it; do not guess the scope.
