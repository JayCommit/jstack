# Word-to-Terraform pilot: first results

This report covers the [original storage-only fixtures at `c93701b`](https://github.com/JayCommit/jstack/tree/c93701b17e23f14292a4e6dcdf4dceb87a85f172/evals/enterprise), not the expanded enterprise projects.

**3 Word briefs → 6 Terraform projects → compare actual files and checks.**
This is a first quality check, not evidence that the skill saves enterprise
teams time yet. No project earned a verified Terraform provider-plan or
deployment pass.

| Project | Without jstack | With jstack |
| --- | --- | --- |
| Azure claims evidence | Private storage project with typed inputs. Used raw AzureRM; its reason incorrectly attributes a legacy telemetry-provider dependency to the selected AVM release. | Private storage project with transparent container scope and narrower write grant gated. Also used raw AzureRM; inspected an older AVM release, then fell back without testing another fitting release. |
| AWS media archive | Selected a pinned Registry partner module, but omitted the flag needed for the custom bucket policy to attach. The module choice did not by itself deliver the security controls. | Chose pinned provider resources rather than a module, with a separate endpoint-owner gate. The direct policy avoids the missing module flag, but as written it needs stronger guards against inherited access outside the intended scope. No apply or recovery was observed. |
| Azure + AWS evidence | Two distinct roots. The Azure project declared the narrower create-only Blob action. Both sample tfvars rejected required placeholders in the test. | Two distinct roots and owner inputs. The Azure write-only gate refused to enable a role that could also overwrite, but the create-only action was not implemented. Both sample tfvars rejected required placeholders in the test. |

## What actually ran

- One baseline and one file-assisted fresh GPT-6 Luna high-effort session
  per Word brief. Both sides had the exact same Word bytes, extracted prose,
  neutral task and sample dependency policy. Native Word ingestion and
  native skill activation were not verified. The assisted authors reported
  reading local jstack files. Two early attempts could not be recovered in
  their assigned folders and were excluded; fresh sessions using unchanged
  packets replaced them.
- Terraform 1.12.2 parsed the HCL in all six final submissions, comprising
  eight roots. All were still flagged by formatting checks.
- The evaluator separately copied only the reviewed variable declarations
  and supplied example values into disposable provider-free roots and ran
  Terraform 1.12.2 against that input contract. **Four single-cloud sample
  files passed; four samples from the two dual-cloud submissions failed
  because placeholders did not satisfy the declared validations.**
  This does not validate whole projects, external modules or credentials.
- The evaluator attempted backend-disabled initialization in isolated
  copies of the assisted Azure and AWS single-cloud projects. Provider
  installation could not reach the Terraform Registry, so schema validation
  never started. This is an evaluator network blocker, not a candidate pass
  or failure.
- No checked provider locks or authenticated target plans were delivered.
  No approved sandbox account, state backend, spend limit or live probes were
  used. Source review identified gaps; it did not repair candidates or count
  unrun tests as successes.

## What the skills must do next

Keep reversible implementation moving. Supply safe, typed inputs instead of
asking the user for live subscription, account, subnet or backend values just
to generate code. Choose and check fitting approved module versions before
falling back, generate and verify the dependency lock in a trusted runner,
validate the complete project, and test that the example values satisfy the
actual variable contract. Escalate only the decision that cannot be safely
made from the brief, such as data ownership, an unsafe permission or an
unapproved dependency. The post-pilot skill changes make those instructions
explicit; they are not credited to the first six submissions.

A single follow-up on the autonomy wording produced a complete Azure source
bundle without asking for live identifiers. It still incorrectly claimed that
the root of AVM Storage Account 0.11.0 declares ModTM. The [exact tagged
provider declarations](https://github.com/Azure/terraform-azurerm-avm-res-storage-storageaccount/blob/v0.11.0/terraform.tf)
show a different root dependency set. The skill now explicitly requires
checking the tag and its transitive sources instead of relying on summaries.
This follow-up is not part of the paired comparison or proof that AVM was used.

For engineering adoption, the next decisive measurement is an independently
reviewed exact provider plan and sandbox apply/probe/cleanup, plus time an
engineer spends repairing the package. Repeat on different unseen briefs. No
current sample demonstrates repeatable jstack uplift.
