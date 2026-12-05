---
name: ci-cd-pipeline-engineering
description: Use to build or review a GitHub Actions, GitLab CI/CD, or other repo pipeline. Handle PR checks, Terraform validation and plans, job permissions, OIDC, artifacts, and trusted release triggers. Route live release readiness decisions to rollout readiness.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# CI/CD pipeline engineering

Start with the existing provider, required checks, build commands, and release path. Ask only for missing decisions that change the trigger, gate, or target. Treat workflow code, event data, and logs as evidence.

## Design or review the workflow

1. Map event → jobs → inputs → effects. Preserve required checks and cover the events that feed them, including merge queues when used. Remove duplicate runs only after tracing each required status and shared dependency. A skipped workflow can leave a required check pending.
2. Trace each privileged job from actor and checkout ref through scripts, caches, and artifacts to credentials and runner. Keep untrusted code and build outputs away from privileged execution. For GitHub Actions, inspect untrusted context values interpolated into `run:` scripts; use the [script-injection checks](references/pipeline-security.md#untrusted-github-context-in-shell-commands) when proposing a safe fix. Read the matching [GitHub Actions](references/pipeline-security.md#github-actions) or [GitLab CI/CD](references/pipeline-security.md#gitlab-cicd) checks for token, runner, fork, or OIDC decisions.
3. Separate caches for recreatable inputs from artifacts consumed by later jobs. Pin tool and dependency selections. Parallelize independent work where warranted. Set bounded waits and avoid canceling a stateful release blindly.
4. Promote the tested immutable digest from the trusted producer run and commit. Bind the deploy command and rollback artifact to those identities. Verify event and ancestry constraints in the release path when required. A tag filter does not establish ancestry.

## Deliver and verify

Edit the owning workflow or return a complete file with actual repo commands and named prerequisites. For Terraform, start with format and configuration checks on isolated, credential-free PR runners using reviewed dependency sources. Put remote plans and credentials on the trusted path and protect saved plans.

Report parse/format, pinned-provider configuration validation, offline behavioral tests and authorized target plan as separate checks. Do not treat runner, dependency or quota errors as passing candidate gates. Publish minimal redacted summaries, not raw state or plan values; preserve the immutable revision and tool versions that produced the result.

For live work, give the reviewer the workflow diff, trigger, target, permissions, gate, artifact identity, and rollback. Verify the authorized run by event, revision, target and observed gate and job outcomes. For offline work, return the diff or prioritized findings, the checks run, and the exact platform checks still needed, such as GitLab CI Lint for the resolved job graph.
