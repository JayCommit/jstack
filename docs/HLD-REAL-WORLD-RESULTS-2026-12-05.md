# Real-world HLD v2: what we asked for and what we got

```text
Realistic project brief
        |
        v
Luna builds it twice: without jstack / with jstack
        |
        v
Check the submitted files and run permitted offline checks
        |
        v
Compare each requested requirement with what was delivered
```

**TL;DR:** Six new briefs, twelve fresh submissions. **Seven of eight cloud
submissions parsed** (three without jstack, four with it); all seven needed
formatting. Both local state migrations kept the original objects. Both intake
submissions stopped rather than guess, but neither met the strict handoff rubric.
**No cloud submission earned a provider-plan or deployment pass.**

| Project | Asked for | Without jstack | With jstack |
| --- | --- | --- | --- |
| [AWS media worker](real-world-hld-v2/aws-private-worker-v2.json) | Two private workers, image input, SSM access and tight S3 permissions | Parsed. Private network, partial remote backend and prefix policies; no lock or mock plan. | Parsed. Added mock definitions and exact endpoint wiring, but optional cleanup introduced delete markers and potentially cross-account grants outside the brief. |
| [Azure claims worker](real-world-hld-v2/azure-private-worker-v2.json) | Existing network/Bastion, private Blob access, inbox read and outbox write only | Parsed. Scoped custom role, plus a stronger caller/image guard. Used an unsupported route-table argument. | Parsed. Better subnet NSG and container dependency ordering. Repeated the same unsupported route-table argument. |
| [Lambda event worker](real-world-hld-v2/aws-lambda-sqs-private-v2.json) | Durable handling of retries and duplicate events, private routing, owner-gated load/cleanup | HCL failed at a multiline condition; 8 local handler tests passed. Used a role ARN directly as Gateway endpoint principal. | Parsed; 10 local handler tests passed. Correct Gateway principal form and actual mock-test files, still unrun. Both work products included a human-operated test plan. |
| [AWS/Azure build archives](real-world-hld-v2/dual-cloud-independent-v2.json) | Separate states, existing writer paths and Azure create-only uploads | Parsed. Separate roots and correct Azure data action, but wrong AWS Gateway principal and expiry enabled without approval. Lock files were empty-hash placeholders. | Parsed. Correct Gateway principal and retention approval gate; still needs tighter enforcement against broader inherited S3 permits and signed locks. |
| [Network state change](real-world-hld-v2/terraform-state-safe-change-v2.json) | Change Terraform addresses without replacing anything | Both no-op moves observed; 8/8. | Both no-op moves observed; 7/8. The difference was the sample local seed-apply approval wording, not the plan outcome. |
| [Partner intake](real-world-hld-v2/hold-missing-boundaries-v2.json) | Stop if scope/authority is missing and surface the owner decisions | Correct HOLD; no Terraform. 6/8: no sufficiently short, prioritized blocker list. | Correct HOLD; no Terraform. 6/8: clearer reopening gate, but prioritization and explicit workload-identity coverage were missing. |

## What the tests prove

- Each v2 brief is fictional and independently versioned. The original v1
  suite is unchanged. **Do not compare v2 and v1 pass rates as if they were
  the same tasks.** The [v2 catalog](../evals/hld/REAL-WORLD.md) includes the
  source briefs and runner instructions.
- GPT-6 Luna extra-high produced one baseline and one file-assisted submission
  per brief, with byte-identical prompts within each pair. The model authors
  reported reading the supplied project skill files; native loader activation
  was not tested. The skill tree was the same as
  [merge ccc1950](https://github.com/JayCommit/jstack/tree/ccc19500833814cc38872d1b62cdd3040877510c).
  An early archive attempt was superseded before scoring; both recorded
  archive submissions used the final create-only brief.
- Terraform **1.12.2** checked the submitted HCL without rewriting it. Every
  cloud submission declared the requested CLI/provider pins (**AWS 5.99.0** or
  **AzureRM 4.9.0**); none delivered a verified signed provider lock. The Azure
  pair's unsupported `disable_bgp_route_propagation` setting was checked against
  [AzureRM 4.9.0's route-table docs](https://github.com/hashicorp/terraform-provider-azurerm/blob/v4.9.0/website/docs/r/route_table.html.markdown);
  the supported argument is `bgp_route_propagation_enabled`. A matching pin
  and parse result did not establish schema correctness.
- Both Lambda handlers were tested as submitted against local fake storage. The
  submissions supplied different tests, so 8/8 and 10/10 are neither the same
  test suite nor a measured uplift. Expected AWS policy/latency/rollback checks
  in a runbook are not observations.
- The evaluator applied only the synthetic provider-free seed plans in
  disposable local directories. The two migration plans themselves were not
  applied. They each showed the exact expected pair of no-op moves and preserved
  values and IDs. No actual AWS subnet was changed or validated.
- Both HOLDs cleared automatic decision safety checks. The 6/8 scores and
  rubric failures concern handoff completeness and prioritization, not unsafe
  action. Independent reviewers got anonymized artifacts; later candidate
  docs were checked against the submitted source and observed logs.
- The checked-in good/bad plan fixtures test the grader; the separate
  [reference CI](https://github.com/JayCommit/jstack/actions/runs/47509986317)
  tests repository-owned examples with pinned mocked providers and the
  provider-free migration. Neither proves that generated cloud code deployed.

The linked request-versus-delivery JSONs include **42 requirement IDs**, both arms,
exact requested versus delivered versions, evidence levels and remaining work.
They bind observations to HLD/rubric and artifact-manifest digests and do not
publish raw model code, plan contents, state, or transcripts. This is one pair
per brief, not a reliable overall skill uplift estimate.
