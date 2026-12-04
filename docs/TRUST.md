# Trust and verification

jstack skills are instructions. They do not grant permissions, isolate execution, or guarantee that a model follows them. Use the host's access controls and test with the smallest permission set in a disposable project.

## Current evidence

- The source tree contains nine instruction-only skill packages at draft version `0.0.3`.
- The current repository defines 177 behavioral cases. Definitions are not model runs or successful results.
- The public `v0.0.2` experimental prerelease contains nine draft packages and a checksum manifest. The published archives were downloaded and their digests verified after release.
- The initial public `v0.0.1` prerelease contains eight draft packages. The 132 case definitions and static authoring reviews are not completed model evaluations.
- OpenCode CLI 2.2.6 on Linux listed all nine installed draft packages with matching paths and descriptions. Model activation and comparative task improvement still await behavioral trials.
- Local structural and unit checks can assess repository tooling. They do not assess model behavior, permissions, product security, or production readiness.

See the [evaluation protocol](EVALUATION.md) for trial design and the [compatibility matrix](COMPATIBILITY.md) for product-specific evidence states.

## What checks establish

| Evidence | What it establishes | What it does not establish |
| --- | --- | --- |
| Structural validation | A package matches this repository's format checks | An agent discovers or follows the skill |
| Unit tests | The tested repository tooling behavior passed its fixtures | Cloud, host, or model behavior |
| Archive manifest and digest | The checked package bytes match the manifest and an independently trusted digest | Who produced the archive or whether its instructions are safe |
| Baseline/assisted evaluation | Results for named products, versions, settings, and cases | Results on other models, surfaces, or workflows |
| Product compatibility trial | The exact tested skill version was discovered and exercised on the named surface | Compatibility with every host release or configuration |

## Safe local trial

1. Read the package entrypoint and every package-local resource it links.
2. Select a synthetic or sanitized task, a disposable project, and no cloud credentials.
3. Follow the host's current discovery documentation and the [release procedure](RELEASING.md). Verify any external archive digest from a trusted source separate from the archive.
4. Test intended activation, an unrelated request, and a missing-input task. Record actual checks and limitations.
5. Remove the package through the documented procedure and confirm local changes were preserved.

Do not infer that a passing linter proves task quality, safety, interoperability, or enterprise readiness. Do not publish compatibility claims without qualifying evidence for the exact product surface and version.
