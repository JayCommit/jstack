# jstack skill authoring standard

These are this project's conventions. They supplement the [Agent Skills specification](https://agentskills.io/specification); they are not a claim of a universal enterprise standard.

## Design a concrete job

Write the intended user, trigger, required inputs, observable output, and failure boundary before drafting instructions. One skill should complete one coherent job. Explain where it should not activate when confusion with a neighboring skill is plausible.

Instructions should change the agent's decisions in useful ways. Omit motivational language, generic expertise claims, restatements of host policy, and rigid ceremonies without a demonstrated reason. Keep a concise entrypoint and link task-specific detail only where needed.

## Metadata and package layout

- Use an ASCII lowercase hyphenated name of 1–64 characters matching its folder, without repeated or edge hyphens. This repository deliberately uses a conservative naming subset.
- Supply a nonempty description of at most 1,024 characters explaining capability and activation.
- Use `license: MIT` while the initial project license applies. A different license needs an explicit provenance review.
- Provide string-valued project metadata: `skillset-version` (three-part version), `skillset-status` (`draft`, `experimental`, or `stable`), and `skillset-owner` (a reachable public maintainer identity before stable).
- Optional standard metadata may be used when needed. Product-specific metadata belongs in a product bundle or must have documented compatibility evidence. Optional OpenAI interface metadata may live in agents/openai.yaml; it is UI metadata, not a runtime dependency, and must not declare undeclared tools.
- References and scripts must resolve inside the skill package. Do not rely on another installed skill, a machine-specific path, or repository-level documentation at runtime.

## SMART outcome contract

Specify the output that the actual request requires and how the agent can check it. Define measurable success in the evaluation cases. Time-bound planning tasks need dates or durations grounded in user input; do not invent deadlines. Operational skills need a justified timeout/retry or stop rule. Avoid an arbitrary universal completion-time promise for open-ended work.

State what to do with missing critical inputs, conflicting evidence, unavailable tools, and partial failure. The appropriate outcome can be a narrow clarification or a clear limitation, rather than a fabricated artifact.

## Scripts and side effects

Start instruction-only. Add a script for demonstrated repeatability or correctness needs. Declare its interpreter, dependencies, network needs, filesystem effects, and expected errors. Provide bounded retries; make repeated mutations safe where feasible; preview material changes when the workflow benefits from it. Use argument arrays rather than constructing shell commands from untrusted strings.

Use the user's existing authorization for the requested task. Seek additional authorization only when a necessary action exceeds it or the host requires it. Never claim that installing a skill approves future external changes.

## Before review

Complete the scaffold, create task-specific cases, and run the structural validator. Apply the [evaluation protocol](EVALUATION.md) before promoting status. Do not copy generic rules into every skill or bundle unrelated capabilities to increase catalogue size.
