# jstack changelog

## Unreleased (0.0.3 drafts)

- Exercise all nine drafts against synthetic problems and tighten their guidance and regression criteria. Document the observed scope and pilot limits. Add tested project-local install commands for the full public preview or Terraform only.

- Correct target selection, retention and rollback guidance, IAM retries, image-pull diagnosis, OIDC subjects, and fleet SLI calculations. Add one regression case per skill and reject missing Region values in the Terraform starter.

- Clarify skill activation, cloud target selection, and specialist handoffs.
- Add decision checks for Terraform test setup and plan scope, retry-safe queue processing, Azure deployment previews, Cloud Run connection budgets, Kubernetes surge capacity, artifact promotion, rollout holds, and delayed telemetry.
- Strengthen existing synthetic cases with observable decisions and realistic near misses.
- Make infrastructure generation produce complete files or a focused repository diff. Add a runnable Terraform starter with a pinned AWS provider and mock plans for an encrypted work queue and dead-letter queue.

## v0.0.2 — 2026-12-03 (experimental prerelease)

Nine draft packages add provider intake, specialist handoffs, scoped review before execution, and artifact-based evaluation fixtures. The [public release](https://github.com/JayCommit/jstack/releases/tag/v0.0.2) contains nine verified archives and a SHA-256 manifest. Product qualification is pending.

## v0.0.1 — 2026-12-03 (experimental prerelease)

This is the first public jstack repository baseline. The Git tag and all eight package metadata versions are `0.0.1`; every skill remains `draft`.

- Published eight focused, instruction-only skills for Terraform, Azure, AWS, Google Cloud, rollout readiness, CI/CD, Kubernetes, and observability/SLO design.
- Added 132 synthetic behavioral case definitions, offline structural validation, tooling tests, deterministic per-skill ZIP packaging, SHA-256 manifests, and safe install/deactivation commands.
- Added pinned Windows/Linux GitHub Actions quality checks, dependency update configuration, platform setup guidance for Cursor, Grok Build, VS Code, Codex, GitHub Copilot, and ChatGPT, and jstack-branded OpenAI interface metadata.
- Added contributor, security, governance, compatibility, evaluation, and release guidance for public maintenance.

The case files define evaluations; they are not completed model runs. No product surface has passed the formal behavior protocol, and platform routes are documented rather than runtime-verified. This prerelease makes no stable, enterprise-certification, or cross-product compatibility claim. See [release notes](docs/releases/v0.0.1.md), the [evaluation protocol](docs/EVALUATION.md), and the [compatibility matrix](docs/COMPATIBILITY.md).
