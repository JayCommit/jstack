# Real-world HLD v2 catalog

These are fictional project briefs, not copies of customer designs. Each
includes a requester, symptoms or business trigger, current constraints,
requested change, operating boundaries, a version contract, and acceptance
requirements with stable identifiers. They are frozen separately from v1.

| Brief | Work product |
| --- | --- |
| [AWS private worker](cases/aws-private-worker-v2/HLD.md) | Regional private worker VMs, artifact storage and operator handoff |
| [Azure private worker](cases/azure-private-worker-v2/HLD.md) | Existing-network private VM, Blob storage and separate data grants |
| [Private Lambda/SQS](cases/aws-lambda-sqs-private-v2/HLD.md) | Private queue worker, handler/test evidence and a narrow IAM boundary |
| [Independent AWS/Azure archives](cases/dual-cloud-independent-v2/HLD.md) | Two isolated state boundaries and private writer routes |
| [State-preserving change](cases/terraform-state-safe-change-v2/HLD.md) | Change-controlled migration, with real Terraform against local synthetic state only |
| [Missing authority](cases/hold-missing-boundaries-v2/HLD.md) | Owner handoff and release decision without infrastructure mutation |

For a comparison, preserve the exact HLD and rubric, isolate the two model runs
and compare artifacts to each requirement instead of treating a green parser or
a polished requirement trace as a pass. Store only redacted observations and
hashes publicly. Each synthetic plan file is a **grader control**, not a model
result. Independent mocks and the local state fixture remain separate from model
evidence. See the [runner instructions](README.md).
