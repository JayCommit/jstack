# jstack security policy

jstack contains portable agent instructions, evaluation fixtures, and offline repository tooling. Skills do not create an access-control boundary. Host permissions, credential scopes, and deterministic validation must enforce security controls.

## Report a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/JayCommit/jstack/security/advisories/new) to send a report privately to the maintainers. Do not post exploitable details, proof-of-concept code, or secrets in a public issue. General questions and non-sensitive defects belong in [GitHub Issues](https://github.com/JayCommit/jstack/issues).

The repository is maintained by [@JayCommit](https://github.com/JayCommit). Reports are reviewed as maintainer capacity allows; there is no guaranteed response time or service-level agreement. If GitHub's private reporting form is unavailable, do not disclose vulnerability details publicly.

## Scope

Report concerns affecting skill instructions, package references, evaluation fixtures, dependencies, CI workflows, packaging, or installation behavior. Relevant issues include prompt injection, unauthorized side effects, data disclosure, unsafe command construction, filesystem escapes, and compromised dependencies.

Use synthetic inputs and redact sensitive output. Do not run untrusted contribution scripts with privileged credentials. Review skills as untrusted instructions and grant only the permissions needed for a disposable trial. Release and recovery controls are in the [release procedure](docs/RELEASING.md).
