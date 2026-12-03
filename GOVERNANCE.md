# jstack governance

This file records current project choices and decisions that affect maintenance or publication. It is not a certification or a grant of authority to change external systems.

## Current decisions

| Decision | Current position | Revisit when |
| --- | --- | --- |
| Project name | `jstack`, selected by the maintainer on 3 December 2026 | Before public branding or trademark claims |
| Canonical format | Agent Skills packages with `SKILL.md` and package-local resources | A required target cannot consume the format |
| Scope | Nine focused AI, cloud, infrastructure, delivery, and observability drafts | Evidence shows demand or maintenance burden warrants a change |
| License | MIT as the current repository license; provenance review remains required for contributions | Before changing license or accepting incompatible material |
| Versioning | Independent three-part `skillset-version` per package | A release workflow requires a stronger compatibility contract |
| Current baseline | Public repository `JayCommit/jstack`; nine `0.0.2` packages are published as `draft` in an experimental prerelease | After formal product evaluation and a reviewed release decision |
| Evidence | Documented, experimental, verified, and unsupported claims remain distinct | This distinction is not removed |

The public `v0.0.1` tag is the first release of this repository and contains the original eight-skill baseline. The public `v0.0.2` prerelease contains all nine draft packages. All packages remain drafts until they meet the evaluation and release gates.

## Ownership and support

The project owner and release decision-maker are [@JayCommit](https://github.com/JayCommit). Use [GitHub Issues](https://github.com/JayCommit/jstack/issues) for public support and the private reporting route in [SECURITY.md](SECURITY.md) for vulnerabilities. Reports are handled as maintainer capacity allows; no response window or service-level agreement is promised.

## Release decisions

The `v0.0.1` release is an experimental public prerelease. Before beta or stable promotion, select the intended audience and release subset, set an evaluation budget and timeline, name the exact product surfaces for trials, and confirm public attribution. Follow the [release procedure](docs/RELEASING.md); preserve the evidence and limits in the [compatibility matrix](docs/COMPATIBILITY.md).

Current policy is maintained in the active documentation set; release history is summarized in [CHANGELOG.md](CHANGELOG.md).
