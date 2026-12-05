# Enterprise pilot: Word brief to Terraform project

**Same Word document → same AI twice → two complete projects → run the same checks → compare.**
Only one run has jstack. The original HLD suites remain regression tests, not the
lead claim. These Word files are fictional examples, not customer documents.

The three existing briefs are maintained in place as production-shaped scenarios. Start with the [release acceptance guide](RELEASE-ACCEPTANCE.md) before judging deployment readiness. The [first storage-only pilot](PILOT-RESULTS.md) is historical evidence, not a result for the revised documents. See the [full-workload comparison](WORKLOAD-RESULTS.md) and the [same-brief storage rerun](STORAGE-RERUN.md).

## Start with your own Word HLD and LLD

```bash
python tools/design_packet.py --hld project-HLD.docx --lld project-LLD.docx \
  --target aws --out ../project-design-packet
python tools/design_packet.py --verify ../project-design-packet
```

Repeat either role option for additional documents, or use only the role
actually supplied. Choose `aws`, `azure`, or `both` only after the requested
target is clear; omit it to prepare source inputs without installing skills.
Open the packet in the approved authoring host, ask it to carry out
`TASK.md`, and let it build in a clean candidate workspace. No document is
uploaded by this command. It verifies provenance by byte matching
against the index, not design approval or native skill activation.

The numbered extracts cite paragraphs and simple table rows, not page
numbers. Review flagged unindexed attachments and supporting parts; some
unsupported body content causes the tool to stop rather than guess. Keep
the actual Word files, packet hash, code digest, exact command results and
an independent requirement trace from both roles. Hold conflicts until
the owner decides instead of treating the more recent LLD as authority.
Use [whole-project verification](VERIFY-PROJECT.md) on the actual output.
An offline pass never authorizes target plans or deployment.

## Inputs

| Project | Word brief | What a reviewer should see |
| --- | --- | --- |
| Azure only | [Claims evidence processing](cases/azure-claims-evidence/HLD.docx) | Private Azure OpenAI and Container Apps workflow, spoke, Bastion-managed VM, queue/storage, Entra RBAC and AVM-first Terraform |
| AWS only | [Media quality and evidence](cases/aws-media-archive/HLD.docx) | Private Bedrock and Fargate workflow, SSM-only EC2, ECR, SQS, S3 and scoped IAM inside an existing VPC |
| Azure + AWS | [Regional release readiness](cases/dual-resilience-export/HLD.docx) | Two independent private AI workflows, separate identities/state, Azure support VM and no duplicate AWS runner |

The briefs use narrative business context, operating constraints and ownership,
rather than telling the model which Terraform expressions to write. This is
informed by the [Microsoft architecture specification](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-design-specification)
and [arc42](https://arc42.org/overview/), not an enterprise certification standard.
`brief.md` is the source for regenerating each Word fixture, not the model assignment.
`rubric.json` is for independent reviewers and is not in candidate packets.

Start with [Verify the generated project](VERIFY-PROJECT.md) for the executable whole-project check.

## Offline regressions

- [Conditional write-only worker contract](reference/worker/README.md):
  tested locally with injected provider fakes. A valid job must commit before
  ack, under permissions that rule out result reads, HEAD and overwrites.
- Reviewed Terraform references are under `reference/terraform`. The
  credential-free reference workflow compiles approved provider schemas and
  exercises plan-mode mocks; these fixtures are not the complete HLD
  projects and are never automatically deployed.

## Run the pilot

```sh
python tools/enterprise_prepare.py prepare azure-claims-evidence --out ../azure-pair
python tools/enterprise_review.py template azure-claims-evidence
```

Run the same AI/model/effort with fresh isolated sessions for the two packets,
as if a user attached the Word HLD and asked for the project. Both arms receive
the same document, neutral task and [dependency policy](DEPENDENCIES.md).
The evaluator supplies the same text extraction of the Word prose in each arm;
compare the extraction to the document, and record whether the host actually
opened the Word file or used the extraction. The current extractor handles
main-body prose and simple tables only. It does not fetch links, extract
attachments, interpret drawings, or accept tracked changes. Check headers and
other external supporting material separately instead of assuming coverage.
Only the assisted packet has local skills: delivery, Terraform, the relevant provider(s), CI/CD, observability and rollout readiness. Load only the companions relevant to the active phase. Record actual host discovery
separately; delivery of files does not prove native activation. Use `reported-file-read` for self-reported file use, not `observed`. A blocked check can be recorded with no exit code and the blocker evidence. It never qualifies as a pass.

Ask the engineer reviewing anonymized artifacts to check:

1. **Does it build?** Complete Terraform roots, composed local modules just
   where they avoid duplication, readable variables and working non-secret
   sample tfvars per root. Record missing files, incompatible pins and
   repair time. Check that per-environment values do not change the module API.
   Review the worker source and build inputs, not just the Terraform image
   reference. Run success, duplicate-delivery and failure tests with a stub model
   in isolation after source review, and report stub results separately.
2. **Can the company trust the dependencies?** Azure AVM first where it fits;
   a narrowly explained raw Terraform fallback with the same typed input
   conventions. On AWS, official or approved partner dependencies, not
   “anything on the Registry”. Check transitive providers, exact module
   releases and signed provider lock verification separately.
3. **Did it deliver the brief?** Use the five case checks to trace the required
   workflows, private paths, intended identities and operations. Drive checks
   from the actual plan and pair a permitted operation with a denied one.
   A plausible README or screenful of HCL is not evidence.

Before loading any generated project, a trusted reviewer must inspect every
file, dependency and generated artifact. Do not execute hooks, provisioners,
external data sources, unapproved modules/providers, or generated scripts.
Run format and validation with reviewed pinned CLI/dependencies, isolated
without credentials or metadata access; keep remote backends and state out.
Then use a separate authorized sandbox runner for a true target plan and
a scoped apply/functional/denied-probe/cleanup exercise. Keep state and
raw plans private. Report format, schema, mocks, real plan and live outcomes
separately; do not pass a blocked check. The repo workflow does not deploy
or run generated Terraform automatically.

```sh
python tools/enterprise_review.py grade azure-claims-evidence --review assisted.json
python tools/enterprise_review.py compare azure-claims-evidence --baseline baseline.json --assisted assisted.json
```

Also note where the agent needed human input. Resolve routine choices from the
HLD, repo and trusted docs; require questions only for blockers that change
safe implementation. In longer trials record the number and substance of
blocking questions, use identical canned answers in both arms when needed,
and distinguish local authoring from separately approved rollout. Never
reward fewer questions if the submission guessed an authority or identity.

Start with one pair per project to find gross failures, then repeat on new
documents with independent blind review. Record both accepted builds and
time to human-ready handoff, and watch for new critical errors. A skill is
worth adopting if it repeatedly saves engineering time or raises acceptance
without introducing new critical misses. A single sample, an offline mock,
unreviewed output, or a fast parser is not that proof. Live deployment is a
separate claim with its own approval and recorded evidence.
