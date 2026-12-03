# OpenCode skill smoke checks

Run one short synthetic task per selected skill. The runner asks OpenCode to load the named skill and checks its tool events for a successful load. A human reviews the response against the case criteria. See the [full evaluation protocol](../../../docs/EVALUATION.md) for baseline comparisons, automatic activation checks, and release gates.

## GitHub Actions

1. Create an OpenCode Console API key with **Models Read and Request** access. For a $0 trial, use a workspace with no paid credits or auto-recharge.
2. Save the key as the [`OPENCODE_API_KEY` Actions secret](https://github.com/JayCommit/jstack/settings/secrets/actions) in your repository. The workflow passes it only to the smoke step.
3. On the default branch, open **Actions → OpenCode skill smoke → Run workflow**. Start with the default Terraform case. Select `all` to run one case for each of the nine skills.
4. Check the public Actions summary for the load evidence and review the answers against their checklists. Use synthetic inputs only. The prompts go to the hosted model and responses appear in the workflow summary.

The runner checks the exact model's published input, output, and any listed cache prices before each case. It uses only `-free` model IDs and stops on provider errors or a reported nonzero step cost. The catalog check cannot guarantee billing if the provider changes rates after the check. Each case uses a fresh workspace, a three-step cap, and a four-minute timeout.

## Local use

Install OpenCode CLI 2.2.6 and load `OPENCODE_API_KEY` into your environment from a secret manager. Run from the repository root:

```sh
python tools/opencode_smoke.py --skill terraform --out dist/opencode-smoke-terraform
```

Choose a new output directory for each run. It contains `summary.md` and `results.json` with pricing check evidence, source and package identity, and human review criteria. A successful exit requires a response and a confirmed load for every selected skill. Quality scores remain pending human review.
