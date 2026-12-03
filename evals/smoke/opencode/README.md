# OpenCode public smoke run

This is a small, manually triggered public demonstration: one short synthetic task per selected skill, one pass, and a human score still required. It checks explicit skill loading and response quality at a glance. It is **not** the paired/repeated release evaluation in [docs/EVALUATION.md](../../../docs/EVALUATION.md), a baseline comparison, automatic-discovery test, security certification, or evidence that the skill is enterprise-ready.

## GitHub Actions

1. Create an OpenCode Console API key with **Models: Read and Request** permission. Use a workspace/key whose budget and billing settings you understand. The workflow never adds credits, configures auto-recharge, or falls back to another model.
2. In the GitHub repository, add the key as an Actions secret named `OPENCODE_API_KEY`. Do not paste it into chat, a workflow input, a terminal command, or a repository file. The workflow runs manually on `main` only and does not run for pull requests.
3. Open **Actions → OpenCode skill smoke → Run workflow**. Select one skill for a one-run trial, or `all` for at most nine runs. Keep the default model initially. The workflow checks the live OpenCode model catalog immediately before inference and stops unless that exact OpenCode-hosted model has explicit zero input, output, and cache prices.
4. Review the workflow run summary. It marks every result **pending** until a human checks its criteria. Only cite reviewed results, and describe them as preliminary smoke evidence.

The live pricing guard prevents a paid model from being selected through this workflow; it cannot guarantee a free model remains available or that the provider's account rules never change. The runner does not retry a failed case or fall back to a paid model; OpenCode may apply its own transient request handling. It allows no shell, edit, or external-service tools; only the selected skill and read access to that skill package are enabled. Each case has a three-step agent limit and a 240-second timeout. The whole suite is serialized, and a repeated run needs a new workflow dispatch. Prompts are sent to OpenCode and its selected model provider; cases use synthetic information only. On this public repository, the generated responses and criteria appear in the public GitHub Actions run summary.

## Local use

Install OpenCode CLI 2.2.6 or later, then set `OPENCODE_API_KEY` through your operating system's secret manager or shell environment. The runner accepts `--skill <id>` (repeat to select multiple), `--model <id>`, and `--out <new-directory>`. It refuses missing, nonzero, or unclear model pricing and does not overwrite existing report files.

```sh
python tools/opencode_smoke.py --skill terraform --model deepseek-v4.1-flash-free --out dist/opencode-smoke-terraform
```

The API key is read from the environment and passed only to the OpenCode child process. The report contains synthetic prompts, the model response, skill package digest, live model/pricing metadata, and human-review criteria. Do not add generated reports or raw transcripts to the public repository without reviewing them first.

## Cases

`cases.json` contains one representative positive task for each of the nine published skills. The prompts are synthetic, avoid credentials and real cloud changes, and define observable manual-review criteria. The smoke runner intentionally does not score outputs automatically or mark evidence as passed.
