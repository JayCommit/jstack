# Contributing to jstack

Contribute from a real user job, reproducible defect, or source-backed maintenance need. Check the [skill catalog](README.md) for overlap before proposing another package. Keep each skill focused on one observable task and maintain one canonical copy of runtime guidance.

## Change workflow

1. Read the [authoring standard](docs/AUTHORING.md), [architecture](docs/ARCHITECTURE.md), and the relevant package and cases.
2. Edit the canonical package under `skills/`; keep required resources package-local. For behavior changes, update the matching `evals/<name>/cases.json` with measurable criteria and sanitized fixtures.
3. Use synthetic data. Never add credentials, customer records, private transcripts, or unapproved third-party content.
4. Run the repository checks:

   ```text
   python tools/validate.py --require-skills
   python -m unittest discover -s tests -v
   ```

5. For behavioral changes, report which product-level evaluations ran, their evidence, and any unavailable checks. A structural pass is not behavioral evidence.

Submit a pull request with the outcome, rationale, scope, compatibility and permission changes, checks actually run, and known limitations. The [pull request template](.github/pull_request_template.md) provides the review fields. Do not mark a skill stable or claim product compatibility from documentation review or local tooling alone.

Report vulnerabilities through the private channel described in [SECURITY.md](SECURITY.md). Contributions must be original or redistributable under compatible terms with required attribution preserved; see [governance](GOVERNANCE.md).
