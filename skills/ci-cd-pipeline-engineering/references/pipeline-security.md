# CI/CD pipeline security and reliability checks

Use these focused checks when the requested pipeline touches the corresponding platform. The documentation describes platform capabilities; it does not prove the repository is configured to enforce them. Reviewed **3 December 2026**.

## GitHub Actions

Trace each credential to the step that receives it. For a named repository secret, check the environment mapping or action input. Assess the automatic workflow token and its effective permissions separately. [GitHub secret usage](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)

- Review event semantics and trust context before choosing a trigger. A workflow that runs contributor-controlled code must not receive write credentials or secrets merely because it is convenient. Treat `pull_request_target` and similar privileged contexts as high risk; inspect checkout/ref behavior before recommending them.
- If a check is required for merge, verify it still reports on each required event. A workflow skipped by a path or branch filter can leave its check pending. Prefer a reliable required status with path decisions inside the workflow when only some jobs need to run. Check shared build inputs before treating a path as irrelevant. [Skipping workflow runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs)
- Set least-privilege `permissions` at workflow or job scope. Grant `id-token: write` only to jobs that need token minting; the cloud trust policy must still constrain repository, ref/environment and audience. Prefer short-lived OIDC credentials where supported by the target.
- Before recommending a GitHub OIDC trust condition, inspect the subject-claim format and relevant token claims for this repository and job. By default, `sub` reflects the ref when no GitHub Environment is used, and reflects the environment when one is used; do not assume the default subject binds both a release tag and environment. Enforce the tag boundary through supported environment deployment-branch rules or a verified custom subject/trust condition. On GitHub.com, check whether immutable owner/repository IDs or an organization/repository subject template changes the format. Ensure cloud trust conditions match the emitted claims and audience; do not guess or use a broad wildcard.
- Pin third-party actions and reusable workflows to reviewed full commit SHAs, or use an enforced dependency-lock policy. Pinning constrains the referenced code but does not establish that code is trustworthy or constrain unrelated build inputs.
- Keep deployment jobs separate from untrusted test jobs. Use protected environments, required reviewers and branch or tag restrictions when the repository requires a human-controlled production boundary. Verify repository visibility, plan and organization settings before claiming a control is available or enforced.
- For a privileged `workflow_run` consumer, verify the exact upstream run, its repository, event, successful conclusion and trusted source revision before consuming outputs. Fetch by verified run and artifact identity, then compare with the digest from the trusted build/test path. Avoid resolving the newest artifact by name across runs. Keep caches and artifacts from untrusted jobs out of privileged execution paths. [Workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run)
- Clarify whether a release tag must identify a commit reachable from the default branch. If so, verify ancestry in the trusted release job with sufficient history of both refs. Tag filters select workflow events. Tag protections can restrict ref creation.

Official sources:

- [Secure use reference](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions)
- [Workflow dependency lockfiles](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles)
- [OpenID Connect reference](https://docs.github.com/en/actions/reference/security/oidc)
- [Security hardening deployments with OIDC](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments)
- [Deployment environments](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments)
- [Managing deployment environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
- [Git `merge-base --is-ancestor`](https://git-scm.com/docs/git-merge-base)

## GitLab CI/CD

For an external contribution, identify where the pipeline runs. Fork pipelines use fork resources. A pipeline run in the parent for the same merge request can use parent resources with contribution-controlled configuration. Trace variable protection and scope in the actual execution project.

- Review `workflow: rules` and job `rules` against the intended push, merge-request, schedule, tag, and downstream-pipeline events. Check whether fork and merged-results pipelines use different source/target code and permissions.
- Treat `.gitlab-ci.yml`, included configuration, and scripts as executable code. A change to them can expose variables or runner access; inspect before running a privileged pipeline. Masking alone is not a security boundary against malicious scripts.
- Scope sensitive values to protected branches/tags and specific environments where appropriate; prefer an external secret manager for credentials. Use protected runners for jobs that need protected resources, and ensure ordinary runners cannot accidentally receive those jobs.
- Prefer typed CI/CD inputs for pipeline parameters when supported by the project's GitLab version. Review whether unrestricted pipeline variables can override predefined values or interact with sensitive variables.
- Separate test/build jobs from production deploy jobs. Check environment protection and deployment permissions against the intended approvers and branch policy.

Official sources:

- [Pipeline security](https://docs.gitlab.com/ci/pipeline_security/)
- [Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)
- [CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/)

Confirm the deployed GitHub/GitLab product version, tier, runner type, and organizational settings before claiming any control is available or enforced. This guide is not a full threat model or certification.
