# jstack release procedure

This procedure distinguishes a public experiment from a stable release. Neither passing local tooling checks nor a version tag is proof of production readiness.

## Candidate preparation

1. Select explicit skill versions. Confirm public name, maintainer identity/contact, license, and third-party attribution. Review the diff for secrets, private information, provenance, and unintended capability changes.
2. Run `python tools/validate.py --require-skills` and the tooling tests. Run the authoritative format validator as an additional compatibility check when available; the local checker intentionally implements only the project profile.
3. Apply all gates in [the evaluation protocol](EVALUATION.md). Review sanitized evidence manually; changing `skillset-status` to `stable` does not prove that a gate passed.
4. Produce self-contained selected packages with applicable license and notices, plus a manifest of skill versions and SHA-256 hashes. Verify archive paths and contents, and install into fresh test folders without overwriting existing skills. Use the local packaging commands below; real host discovery and a verified Windows run still require evidence.
5. Exercise rollback to the preceding artifact. For a first release, exercise clean removal. Explain how users preserve local modifications rather than replacing them silently.
6. Prepare release notes: behavior changes, demonstrated improvements, exact verified surfaces, limitations, dependency/runtime needs, provenance, and migration instructions where applicable. Ensure the root changelog agrees.

## Experimental prereleases

The first public release of this repository is `v0.0.1`, matching the eight packages' `0.0.1` metadata. Keep the Git tag and package metadata versions aligned. This release is an experimental prerelease because none of the skills has completed formal product behavior evaluation. Validate the source, run the tooling suite, review the disclosure scope, verify deterministic archives and fresh-folder install/deactivation, and produce SHA-256 checksums for every package. Review for sensitive data and unintended external actions. Use GitHub's prerelease flag and label undocumented, untested, and unverified capabilities clearly. A public prerelease does not waive any stable gate. Confirm the release URL, tag target, and downloadable assets after publishing.

## Build a candidate from one exact revision

```bash
python tools/release_candidate.py --revision FULL_REVIEWED_COMMIT_SHA --version 0.0.3 --out candidate
```

The command packages the named commit, not dirty working-tree edits. It
rebuilds each archive, verifies its hash and package contents, and tests a
fresh install and deactivation outside normal skill discovery. Keep
`CANDIDATE.json` with the archives: it ties each installable digest to the Git
commit and tree and explicitly marks the checks this command did not run.
Build twice and compare receipts for reproduction. Do not treat the receipt
as a signature, external release, proof of native model activation, or
rollback to a previous release. For a release, keep the independently
approved evidence and signer identity with the exact promoted bundle.

## Build and check a local artifact

From the repository root, using the same Python environment as the validator:

```text
python tools/package_skill.py build terraform terraform.zip
python tools/package_skill.py verify terraform.zip
# If you received the archive, supply a digest from a trusted source:
python tools/package_skill.py verify terraform.zip --sha256 EXPECTED_HEX_DIGEST
python tools/package_skill.py install terraform.zip /path/to/isolated-skill-folder --local-build
python tools/package_skill.py deactivate terraform.zip /path/to/isolated-skill-folder /path/to/new-backup
```

The install directory must already exist. Point it at a clean, project-only skill discovery directory for an actual host trial, not at your global skills. The install refuses to overwrite a name. For a downloaded archive, pass the same trusted `--sha256` to install instead of `--local-build` so the check applies to the exact bytes being installed. The command requires one of those two choices. Deactivation moves an install whose file paths and bytes match the artifact to a new backup directory outside the discovery tree on the same filesystem. It refuses to move changed or unexpected files; file modes and empty folders are outside the comparison and move with the backup. Stop the agent and avoid concurrent edits for either operation.

To roll back, first verify the known-good previous archive, deactivate the current installation to a fresh backup, then install the previous archive. Keep the backup until verified. If installation fails, restore the saved copy to its original name only if that name is still free. For a first release, test deactivation and clean reinstall instead.

Each ZIP contains one skill directory with an entrypoint, its resources, license, applicable repository or package notices, and a deterministic SHA-256 manifest (including the name and version). File hashes detect corruption and mismatches; they do not authenticate an untrusted distributor. Inspect the source, verify the archive hash against a trusted release record before installation, and do not deploy an unreviewed archive. This release profile accepts instruction-only packages; support for a runnable script needs a separate design and verified permissions on each host. Packaging validation does not run a skill or establish that any agent loaded it.

## Repository controls before public beta

Protect the default branch with required quality checks and review appropriate to the maintainer count. Keep secret scanning and push protection, dependency alerts and security updates, and private vulnerability reporting enabled; verify the report route after changing repository settings. Verify action pins and development dependency locks; establish an update owner and cadence. Keep the workflow's token permission limited to read-only contents for validation jobs.

Use least-privilege CI permissions. Keep pull-request checks free of secrets and avoid privileged execution of untrusted contributions. Create tags and publish artifacts only when the user has authorized that publication. Do not infer that preparing a candidate authorizes publishing it.

## Support and recovery

Record the supported version window and maintainer capacity in release notes; initial proposal is latest stable plus a documented migration path from the preceding release. On a reported critical defect, mark the affected skill/version unsafe or unsupported, stop recommending installation, and provide a known-good version or removal procedure. Investigate privately when disclosure itself creates risk. Publish a correction and regression evidence before restoring the support claim.

Review compatibility documentation before every release and at least monthly while maintained. Review dependency updates monthly and promptly when a relevant advisory appears. Deprecations need a reason, replacement when available, and a removal target.
