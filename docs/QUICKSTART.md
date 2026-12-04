# jstack quickstart

## Generate Terraform from a brief

Load the [Terraform skill](../skills/terraform/SKILL.md) on your agent and try this in an empty directory:

> Write a Terraform root for a standard AWS SQS orders queue with four days of retention and a dead-letter queue after five receives. Make the AWS account, Region, and queue name required inputs. Return the files, a mock test, and the exact checks you ran. Prepare it for review without accessing AWS.

For an existing repository, give the agent the environment root and the resources it should keep or change. Use [cloud workload delivery](../skills/cloud-workload-delivery/SKILL.md) if the provider needs to be inferred. The [copyable queue starter](../skills/terraform/examples/aws-queue/README.md) includes complete HCL and the commands to validate it without credentials.

## Try one skill safely

1. Download a versioned archive and its SHA-256 manifest from the [public releases](https://github.com/JayCommit/jstack/releases). Follow the [platform setup guide](PLATFORMS.md) to verify its digest and install it in a disposable project. Choose a single workflow from the [catalog](../README.md).
2. Read that package's `SKILL.md` and the references relevant to your task.
3. Use a synthetic or sanitized request in a disposable project. Do not provide cloud credentials for an offline review.
4. Check whether the skill activates for the intended task, stays out of an unrelated task, and asks for missing inputs rather than inventing them.
5. Compare the proposed output with the supplied evidence and run only checks you are authorized to run. Label unperformed checks clearly.

Use the [platform setup guide](PLATFORMS.md) for installation commands and the [compatibility matrix](COMPATIBILITY.md) for the target host's documented skill location. Record a product trial before claiming that surface is verified. Installing a package does not authorize future cloud or production actions.

## Validate repository changes

From the repository root:

```text
python tools/validate.py --require-skills
python -m unittest discover -s tests -v
```

For behavior changes, update the relevant case file under `evals/` and follow the [evaluation protocol](EVALUATION.md). Structural validation and unit tests do not run a model or certify a skill.

## Build a local package

Use the [release procedure](RELEASING.md#build-and-check-a-local-artifact) to build and verify a package archive, install it in a disposable directory, and deactivate it without overwriting local changes. Do not install the whole repository as a skill.
