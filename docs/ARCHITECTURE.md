# jstack architecture

## Decision: portable packages, product-specific distribution

Use the [Agent Skills format](https://agentskills.io/specification) as the common authoring base: a named folder with `SKILL.md` and optional task resources. Documentation review confirms the format choice; it does not promise that every agent provides the same tools or behavior.

```text
canonical skill + package-local resources
                  |
         structural and behavioral checks
                  |
         selected distribution artifact
                  |
    product-specific install and runtime trial
```

`skills/` is deliberately not an agent auto-discovery directory. Editing a draft must not automatically enable it for the repository. Copy only a selected, reviewed package into the target product's documented discovery location when testing.

## DRY boundaries

- Author a workflow once in its skill package. Generate product variants only when a verified product constraint requires one; never hand-maintain copies.
- Repository authoring rules belong in `docs/`; they are development instructions, not a runtime dependency for consumers.
- Keep behavior-critical references inside the package and link to them from the entrypoint.
- Share executable helpers only when at least two real consumers need the same behavior. If sharing is justified, package the required helper into each distribution at build time and verify identical content by hash. The current package tooling supports instruction-only packages; shared executable helper distribution is not implemented.
- A short local permission or data-handling constraint may legitimately appear in independent packages. Removing it solely to satisfy textual deduplication would weaken portability. DRY governs authoritative maintenance, not a ban on repeated words.

## Tool and environment boundaries

Instructions describe capabilities, not assumed connector names. A host may offer an API, shell, browser, or no execution at all. Each skill must state the capabilities it actually needs and how to report an unavailable prerequisite. Do not substitute a materially different tool or task without making the limitation clear.

Model instructions cannot enforce access control. Enforcement belongs in host permissions, credential scopes, and deterministic validation. Reused skills must respect the current task's authorization; installation grants no additional authority.

## Versions

Use repository release tags and a `metadata.skillset-version` string per skill. Increment major for changed required inputs, output contracts, scope, or permissions that can break consumers; minor for compatible capabilities; patch for compatible corrections. Track meaningful changes in the root changelog. Breaking changes require migration and rollback notes.

Use the shared Agent Skills format and a documented upstream installer where the target supports it. Keep the package builder for deterministic, single-skill archives. Do not commit product-specific copies or add a second installer without evidence that the existing routes cannot serve the user job. jstack does not operate a runtime service or public marketplace.
