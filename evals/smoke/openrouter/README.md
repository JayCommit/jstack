# Terraform paired pilot using OpenRouter

This pilot uses OpenCode CLI with the same pinned free OpenRouter model across 16 fresh sessions: four tasks, two repeats per task, with Terraform installed and absent. It changes the package presence, not the request or assistant configuration. Case order is fixed and arm order alternates by repeat. The condition with the skill requires an observed OpenCode load event for a rubric pass. The other condition must have no such load. It does not establish reliability beyond this pilot.

## Run on GitHub

1. Use a dedicated, unfunded free-tier OpenRouter account/key. Do not set up BYOK or paid fallback routes. Save the key as the repository Actions secret `OPENROUTER_API_KEY`. Do not send it in a message or add it to Git.
2. After this workflow is on the default branch, use **Actions → Terraform OpenRouter pilot → Run workflow**. It is manual only and does not run on PR code.
3. Read the workflow summary. It includes the source revision, pinned model, rubric checks by condition and observed skill loads. It does not include model output or raw transcripts.

OpenCode is pinned to 2.2.6. Terraform 1.12.2 runs only the reviewed provider-free package example, using local state; no model-generated commands or configuration are executed. The model proposes state mappings as data, which are compared to the reviewed reference. This contrasts with the three static enterprise review tasks: stateful replacement, an aliased production account, and missing apply approval.

Each session uses a new home/project without cloud credentials. Shell, editing, web access and external directory reads are denied; the model sees only the synthetic task and approved skill resources. Only fixed rubric indicators are retained. The strict rubric checks decisions, named evidence and moves, not comprehensiveness or production readiness.

## Cost and limits

The only allowed model is `nvidia/nemotron-3.5-lightning:free`. Before launch the runner verifies that OpenRouter lists zero prices and tool support, the account reports free-tier status, and at least 48 free requests remain (16 sessions × a maximum of 3 model steps). It rechecks price and quota between sessions, sets a zero input/output price filter, disables fallback routing in the request settings, and stops on errors, timeouts or unexpected reported costs. Request limits and availability can change; internal provider/client requests are not counted as model steps. Use no funded credits. Do not substitute private Terraform plans, state, customer data, or credentials for the fixtures.

Programmatic results measure the listed checks for this OpenCode/OpenRouter setup only. Do not treat results as independent reviewer scores, proof of time savings for humans, or qualification of Codex, Grok Build, or the other skills. The [full evaluation protocol](../../../docs/EVALUATION.md) remains required for those claims.

## Local verification

`python tools/openrouter_pilot.py --dry-run` checks the design without a key or network. To run the pilot locally, make the pinned binaries available on PATH, set `OPENROUTER_API_KEY` via a secret manager, and run:

```sh
python tools/openrouter_pilot.py --out dist/terraform-openrouter-pilot
```
