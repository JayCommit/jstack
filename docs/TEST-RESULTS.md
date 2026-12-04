# Test results

Observed results, not planned evaluation rows. These checks do not establish model behavior or product compatibility.

## 2026-12-04: Terraform state migration

- Source: [`dae7040`](https://github.com/JayCommit/jstack/commit/dae70407aaec66fcdc3547048c852e1a6c261fd5)
- Runtime: Terraform CLI 1.12.2 on Linux x86-64; Python 3.12.16 for repository checks and JSON inspection.
- Scope: two synthetic `terraform_data` objects, the built-in provider, local state, and a disposable directory. No cloud credentials, external providers, or cloud resources. Only the initial fixture was applied; neither migration plan was applied.

| Check | Observed result |
| --- | --- |
| Refactor with the two `moved` blocks | **Pass.** `item[0]` moved to `item["alpha"]` and `item[1]` moved to `item["beta"]`. Both entries retained the expected `previous_address`, reported `["no-op"]`, and had identical before and after values. Plan: **0 add, 0 change, 0 destroy**. |
| Control with the same refactor and no `moved` blocks | **Expected failure to preserve identity.** The two original addresses were planned for deletion and the two keyed addresses for creation. Plan: **2 add, 0 change, 2 destroy**. |
| Repository structure and tooling | **Pass.** The validator accepted nine packages and all 35 unit tests passed. |

### Reproduce

1. Check out the [tested revision](https://github.com/JayCommit/jstack/tree/dae70407aaec66fcdc3547048c852e1a6c261fd5). Use Terraform 1.12.2 in a new empty directory, following the [state migration example](../skills/terraform/references/stable-key-migration.md). Run `terraform init`, review the initial plan, and apply only that local fixture to seed its state.
2. Replace the initial configuration with the refactored example. Run `terraform plan -input=false -out=with-moves.tfplan`, then `terraform show -json with-moves.tfplan`. In `resource_changes`, check the exact address mappings above, `change.actions == ["no-op"]`, and equality of `change.before` and `change.after` for both entries.
3. Without changing or applying state, remove only the two `moved` blocks. Run `terraform plan -input=false -out=without-moves.tfplan`, then `terraform show -json without-moves.tfplan`. Expect the two old addresses to have `["delete"]` and the two new addresses to have `["create"]`. Do not apply either migration plan.
4. From the repository root, run `python tools/validate.py --require-skills` and `python -m unittest discover -s tests -v` in a [configured development environment](../README.md#develop-and-validate).

## 2026-12-04: Public v0.0.2 archive checks

On Linux with Python 3.12.16, all nine ZIPs from the [v0.0.2 release](https://github.com/JayCommit/jstack/releases/tag/v0.0.2) matched the published SHA-256 manifest. Each rebuilt byte-for-byte from the tag, installed into a fresh target, and deactivated into a backup. See the [release procedure](RELEASING.md) for the packaging commands. Matching checksums verify the downloaded bytes against the manifest, not a signed build attestation.

## 2026-12-04: One-skill and full-collection installation

The Vercel Skills CLI `1.10.1` on Linux with Node.js `24.22.3` discovered exactly nine skills in the public `v0.0.2` Git tag. In disposable project directories, the README's Codex-targeted commands (run with `-y` for the test) copied only Terraform in one setup and all nine in the other. Each installed directory under `.agents/skills/` matched the tagged source file-for-file, including package-local resources. Neither install used global scope.

This checks the installer and file layout only. No Codex process was asked to discover, select, or run any of these installed skills.

## Agent evaluation status

No scored Codex CLI or Grok Build runs are reported here. The Terraform CLI result shows the documented migration works for this fixture; it does not show whether an agent discovers or follows the skill or performs better with it. See the [roadmap](../ROADMAP.md) for the live-trial blocker and the [evaluation protocol](EVALUATION.md) for the paired baseline and skill-assisted runs required to make that claim.
