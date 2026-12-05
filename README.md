<div align="center">
  <img src="assets/jstack-mark.svg" alt="jstack" width="280">
</div>

# jstack

**A modular library of focused agent skills for AI engineering, cloud infrastructure, and DevOps.**

jstack packages bounded workflows as portable `SKILL.md` instructions with package-local references and repository-only evaluation cases. Each skill has one primary job, clear activation boundaries, and explicit limits on claims and authority.

## Install the preview

From the project where you want the skills, choose the full collection or just Terraform. These commands use the tagged public preview:

```sh
# Install all nine for Codex in this project
npx skills@1.10.1 add JayCommit/jstack@v0.0.2 --skill '*' -a codex --copy

# Or install only Terraform
npx skills@1.10.1 add JayCommit/jstack@v0.0.2 --skill terraform -a codex --copy
```

Review the skills before installing. For individual ZIPs, checksums, and other agents, see the [platform setup guide](docs/PLATFORMS.md). Installing files is not a live agent qualification.

## Current baseline

- Nine instruction-only skill packages, all at draft metadata version `0.0.3`.
- Each package has optional jstack-branded interface metadata for OpenAI skill surfaces, without adding host tools or runtime dependencies.
- 177 authored evaluation case definitions cover all nine packages.
- All packages remain drafts. No product surface has passed the formal behavior protocol.
- [v0.0.2](https://github.com/JayCommit/jstack/releases/tag/v0.0.2) is the current public preview of all nine draft packages. The first public release, `v0.0.1`, contained eight packages.

Structural checks and authoring reviews are useful evidence, but they do not establish that a model discovers or follows a skill, that a workflow is secure in a specific host, or that a skill improves task outcomes. See [trust and verification](docs/TRUST.md) and the [evaluation protocol](docs/EVALUATION.md).

## Test results

| Check | Observed result |
| --- | --- |
| Terraform state migration (Terraform 1.12.2, Linux) | **Pass.** Two resource addresses moved with no value changes. The control without `moved` blocks planned two creates and two destroys. |
| Repository checks (Linux, Python 3.12) | **Pass.** 9 packages validated; 35 unit tests passed. |
| Public v0.0.2 archives | **Pass.** All 9 ZIPs matched published checksums, rebuilt byte-for-byte, and installed and deactivated cleanly. |
| Codex CLI and Grok Build behavior | **Not yet verified.** No scored baseline or skill-assisted results. |

See the [test report](docs/TEST-RESULTS.md) for the tested revision, reproduction steps, and limits, and the [all-skill review](docs/SKILL-REVIEW-2026-12-04.md) for what changed after the scenario walkthroughs.

## Skill catalog

| Skill | Job | Cases |
| --- | --- | ---: |
| [Cloud workload delivery](skills/cloud-workload-delivery/SKILL.md) | Identify the provider from a brief or artifact and coordinate one workload through the requested stage and human review | 14 |
| [Terraform engineering](skills/terraform/SKILL.md) | Author, test, review, and troubleshoot Terraform configuration, providers, plans, state, and HCP workflows | 38 |
| [Azure workload design](skills/azure-workload-design/SKILL.md) | Design, implement, or review one Azure workload against requirements and acceptance checks | 18 |
| [AWS workload design](skills/aws-workload-design/SKILL.md) | Design, implement, or review one AWS workload, including identity, networking, resilience, and recovery | 17 |
| [Google Cloud workload design](skills/gcp-workload-design/SKILL.md) | Design, implement, or review one Google Cloud workload with project, identity, placement, and recovery boundaries | 18 |
| [Cloud rollout readiness](skills/cloud-rollout-readiness/SKILL.md) | Produce a bounded go/no-go, stop conditions, and recovery packet for a planned change | 16 |
| [CI/CD pipeline engineering](skills/ci-cd-pipeline-engineering/SKILL.md) | Design, implement, or review one repository's secure build, test, and release pipeline | 17 |
| [Kubernetes workload operations](skills/kubernetes-workload-operations/SKILL.md) | Review or change one workload's manifests and diagnose a bounded issue from supplied evidence | 21 |
| [Observability and SLO design](skills/observability-slo-design/SKILL.md) | Design, implement, or review one service's SLIs, SLOs, alert policy, and telemetry | 18 |

The [evaluation protocol](docs/EVALUATION.md) defines release gates and evidence handling. These 177 case definitions are not executed evaluations.

Use the [Word HLD/LLD intake](evals/enterprise/README.md#start-with-your-own-word-hld-and-lld) for one or more design documents. For the [Word-to-Terraform benchmark](evals/enterprise/README.md), the same enterprise Word brief goes to the same AI with and without jstack. The [paired report](evals/enterprise/WORKLOAD-RESULTS.md) compares private Azure, AWS, and dual-cloud AI workloads, including VM operations and IAM/RBAC. Use the [release acceptance guide](evals/enterprise/RELEASE-ACCEPTANCE.md) to distinguish a build and local checks from an authorized sandbox exercise and a production decision. The [latest hardening evidence](evals/enterprise/PRODUCTION-HARDENING.md) records whole-project validation, worker-image checks, rollout and queue-monitor regressions, and what remains unverified.

For AWS and Azure Terraform work products, pull a case from the [HLD acceptance suite](evals/hld/README.md). The [real-world v2 briefs](evals/hld/REAL-WORLD.md) include numbered acceptance criteria and a request-versus-delivery review tool. See [the 12-run v2 comparison](docs/HLD-REAL-WORLD-RESULTS-2026-12-05.md) for results and limits. It prepares with/without-skill runs and grades supplied plans without cloud credentials. The [Luna HLD rerun](docs/HLD-RETEST-2026-12-05.md) found 4/4 assisted cloud submissions parsed versus 2/4 without the skills. The local state and HOLD checks are scored separately. No cloud candidate earned a provider-plan or deployment pass. See the [first pilot](docs/HLD-PILOT-2026-12-05.md) for the original baseline.

The [sequential AWS project evaluation](evals/project/aws-queue-worker/README.md) exercises all nine skills on one synthetic project. It checks native skill loads and offline Terraform evidence, not live deployment.

For a small public demonstration on OpenCode, see the [manual smoke workflow](evals/smoke/opencode/README.md). It is intentionally preliminary and does not count as product qualification.

## Use jstack

**Generate infrastructure code.** Use [Terraform engineering](skills/terraform/SKILL.md) when you know the provider and want HCL. Use [cloud workload delivery](skills/cloud-workload-delivery/SKILL.md) when the target needs to be inferred from a brief or repository. The [AWS queue starter](skills/terraform/examples/aws-queue/README.md) shows the files and mock tests you can ask the agent to adapt.

1. Choose the relevant skill for the task and read its `SKILL.md` plus only the linked resources needed. Use cloud workload delivery when the provider must be inferred, then the relevant specialist skill when available.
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
