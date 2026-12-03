<div align="center">
  <img src="assets/jstack-mark.svg" alt="jstack" width="280">
</div>

# jstack

**A modular library of focused agent skills for AI engineering, cloud infrastructure, and DevOps.**

jstack packages bounded workflows as portable `SKILL.md` instructions with package-local references and repository-only evaluation cases. Each skill has one primary job, clear activation boundaries, and explicit limits on claims and authority.

## Current baseline

- Eight instruction-only skill packages, all at metadata version `0.0.1`.
- Each package has optional jstack-branded interface metadata for OpenAI skill surfaces, without adding host tools or runtime dependencies.
- 132 authored evaluation case definitions across the eight packages.
- All packages remain drafts. No product surface has passed the formal behavior protocol.
- Repository tag `v0.0.1` is the experimental first public release.

Structural checks and authoring reviews are useful evidence, but they do not establish that a model discovers or follows a skill, that a workflow is secure in a specific host, or that a skill improves task outcomes. See [trust and verification](docs/TRUST.md) and the [evaluation protocol](docs/EVALUATION.md).

## Skill catalog

| Skill | Job | Cases |
| --- | --- | ---: |
| [Terraform engineering](skills/terraform/SKILL.md) | Author, test, review, and troubleshoot Terraform configuration, providers, plans, state, and HCP workflows | 34 |
| [Azure workload design](skills/azure-workload-design/SKILL.md) | Design or review one Azure workload against requirements and acceptance checks | 14 |
| [AWS workload design](skills/aws-workload-design/SKILL.md) | Design or review one AWS workload, including identity, networking, resilience, and recovery | 13 |
| [Google Cloud workload design](skills/gcp-workload-design/SKILL.md) | Design or review one Google Cloud workload with project, identity, placement, and recovery boundaries | 14 |
| [Cloud rollout readiness](skills/cloud-rollout-readiness/SKILL.md) | Produce a bounded go/no-go, stop conditions, and recovery packet for a planned change | 12 |
| [CI/CD pipeline engineering](skills/ci-cd-pipeline-engineering/SKILL.md) | Design or review one repository's secure build, test, and release pipeline | 14 |
| [Kubernetes workload operations](skills/kubernetes-workload-operations/SKILL.md) | Review or change one workload's manifests and diagnose a bounded issue from supplied evidence | 17 |
| [Observability and SLO design](skills/observability-slo-design/SKILL.md) | Design or review one service's SLIs, SLOs, alert policy, and telemetry | 14 |

The catalog totals 132 cases. A complete two-product evaluation with two repeats, baseline and assisted, would require 1,056 runs. The [evaluation protocol](docs/EVALUATION.md) defines release gates and evidence handling.

## Use jstack

1. Choose a single skill for the task and read its `SKILL.md` plus any linked package resources.
2. Start with sanitized or synthetic inputs in a disposable project. Do not provide cloud credentials for an offline design or review.
3. Follow the target host's documented discovery and permission model. Installing a skill does not grant tools or authorization.
4. Treat the output as a proposal until the relevant checks have actually run. Record the host, skill version, permissions, results, and limitations before making compatibility claims.

See the [quickstart](docs/QUICKSTART.md) for a safe local trial and the [compatibility matrix](docs/COMPATIBILITY.md) for evidence states.

Use the [platform setup guide](docs/PLATFORMS.md) to install one selected skill in Cursor, Grok Build, VS Code, Codex, GitHub Copilot, or ChatGPT. The packages share one canonical Agent Skills format; each product has its own discovery path and availability limits.

## Develop and validate

The repository quality workflow runs the validator and unit suite on Windows and Linux with pinned GitHub Actions. See the [public repository](https://github.com/JayCommit/jstack) for current workflow results.

Development requires Python 3.12 or newer and Git. Skill packages themselves are instruction-only and do not require Python.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r requirements-dev.txt
.venv\Scripts\python tools/validate.py --require-skills
.venv\Scripts\python -m unittest discover -s tests -v
```

On Linux or macOS, use `.venv/bin/python`. Read [contributing](CONTRIBUTING.md), the [authoring standard](docs/AUTHORING.md), and the [architecture](docs/ARCHITECTURE.md) before changing a package. A behavior change also needs task-specific cases and the checks in the [evaluation protocol](docs/EVALUATION.md).

## Repository map

| Path | Purpose |
| --- | --- |
| `skills/<name>/` | Canonical, independently usable skill packages |
| `evals/<name>/cases.json` | Synthetic behavioral cases, separate from installed packages |
| `templates/` | Scaffolds for new packages and evaluation records |
| `tools/`, `tests/` | Offline authoring, evaluation, packaging, and structural checks |
| `docs/` | Current authoring, architecture, compatibility, evaluation, trust, and release standards |

Start at the [documentation index](docs/README.md). The [roadmap](ROADMAP.md) records current gates and outstanding maintainer decisions. jstack is not a runtime service, a cloud control plane, or a certification program.

## Support and security

Use [GitHub Issues](https://github.com/JayCommit/jstack/issues) for general questions and suggestions. Report vulnerabilities through [GitHub's private reporting form](https://github.com/JayCommit/jstack/security/advisories/new); do not post exploitable details in a public issue. See [SECURITY.md](SECURITY.md) for scope and response expectations.
