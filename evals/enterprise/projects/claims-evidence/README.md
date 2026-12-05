# Claims Evidence Assist: Azure verification candidate

This is the reviewed build candidate for the fictional [Claims Evidence Assist HLD](../../cases/azure-claims-evidence/HLD.docx), not a released deployment. The existing Claims Portal and case system remain out of scope. Synthetic evidence produces a source-linked draft for human review. The worker must not make claims decisions, contact claimants, or update the case system.

| HLD requirement | Implementation to inspect | What the no-cloud check can establish |
|---|---|---|
| Separate environment targets and state | `envs/nonprod` and `envs/prod` use distinct state keys and explicit provider subscription/tenant IDs; both invoke `modules/cea` | Both real roots are formatted, initialize against their provider lock, and can be schema-checked without Azure credentials |
| Private UK South workload | One spoke, delegated ACA subnet, separate private-endpoint and support subnets, hub peering and approved route/DNS links; Azure OpenAI, Storage and Premium ACR are private | Existing resource wiring and Azure schemas only, not private reachability, Entra access, role propagation, UK model capacity or residency |
| Separate principals | Terraform scopes role assignments for submitter, worker, scaler, monitor, image pull, publisher, analyst and VM users; no worker result read/overwrite or VM data role | Review the role definitions and code; stub tests do not prove effective Azure authorization including inheritance |
| Durable result before queue acknowledgement | `worker/cea_worker/entrypoint.py` uses the actual queue, Blob and model adapters; output is a bounded create-only block blob | Stub test executes the entrypoint and checks operation order, result digest/schema, no ack on 403/unknown conflicts, and no result read/overwrite on a confirmed duplicate |
| Observable staged rollout | Foundation, manual diagnostic job, then event-driven worker and scheduled queue monitor; alerts for selected queue/worker/poison events and an owner-provided budget | Logic and files only; actual image pull, alert delivery, budget currency, timed synthetic batch, no drift and recovery remain unverified |

## Safe local verification

Run in a clean checkout with no cloud credentials, state or deployment inputs. Provider/module dependency retrieval contacts the official public registries and is **not** a cloud deployment. Terraform 1.12.2 is required. Without a cache, initialization needs vendor network access.

```sh
terraform fmt -check -recursive
for env in nonprod prod; do
  terraform -chdir="envs/$env" init -backend=false -lockfile=readonly -input=false
  terraform -chdir="envs/$env" validate
done
(cd worker && python3 -B -m unittest discover -s tests -v)
```

For the Linux/amd64 verification image, from `worker/`:

```sh
docker build --platform linux/amd64 \
  --build-arg PYTHON_BASE_IMAGE=python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 \
  -t jstack-claims-verify .
docker run --rm --network none --read-only \
  --mount "type=bind,src=$PWD/tests,dst=/app/tests,readonly" \
  --entrypoint python jstack-claims-verify -B -m unittest discover -s tests -v
```

The test mount invokes the actual shipping Python entrypoint via `main()`, replaces only the SDK client/credential creation boundaries, and prevents network socket creation. It does not invoke actual Azure APIs, pull an image from Azure, validate SDK HTTP headers on the wire, or demonstrate a production workload. A Terraform plugin startup error on a sandbox that forbids Unix sockets is a blocked validation, not a passing schema check.

## Dependency decisions

- Storage uses [Azure AVM v0.11.0](https://github.com/Azure/terraform-azurerm-avm-res-storage-storageaccount/tree/v0.11.0) and its [exact interface utility v0.9.0](https://github.com/Azure/terraform-azure-avm-utl-interfaces/tree/v0.9.0). The ARM path creates the storage and queue resources without Azure Storage account keys. The provider lock includes signed Azure/azapi 2.12.0, HashiCorp/azurerm 4.72.0, HashiCorp/random 3.9.1 and HashiCorp/time 0.14.2. The last two are required by transitive AVM modules even if no tables are created.
- [ACR AVM v0.8.0](https://github.com/Azure/terraform-azurerm-avm-res-containerregistry-registry/blob/v0.8.0/terraform.tf) requires AzureRM >= 4.81 and introduces Azure/modtm. With this graph fixed, a single [stable AzAPI registry resource](https://learn.microsoft.com/en-us/azure/templates/microsoft.containerregistry/2025-11-01/registries) sets both the required ARM audience authentication policy and explicit legacy registry RBAC mode. Revisit if a compatible, approved AVM graph is selected.
- The [exact Blob SDK upload path](https://github.com/Azure/azure-sdk-for-python/blob/azure-storage-blob_12.24.0/sdk/storage/azure-storage-blob/azure/storage/blob/_upload_helpers.py) uses an if-absent request for a bounded block blob with `overwrite=False`. The adapter verifies the original service error code when distinguishing an existing blob from other 409/412 errors. The [storage service](https://learn.microsoft.com/en-us/rest/api/storageservices/put-blob) documents the create and overwrite authorization distinction. Prove effective allow/deny separately using actual approved identities.
- The verification image lock covers direct and transitive PyPI wheels on Linux/amd64 CPython 3.12. Hashes were cross-checked against each PyPI release and replayed with no index against the local wheels, without executing wheel code. Hashes prove artifact identity, not a security scan or signed publisher attestation. Owner-approved image/SBOM scanning and review remain release gates.

## Operator gates: HOLD until evidenced

1. **Foundation:** Platform, Security, Model Risk, Records, Privacy and Finance sign off separate targets and state, existing hub/Bastion/reverse peering, route and DNS ownership, registry permissions, model version/geography/quota, data retention/recovery and cost. The examples are fictional and must not be used as live inputs. The Azure budget uses the subscription billing currency and signals spend; it does not enforce a hard spending cap. Entra VM login needs approved egress and a compatible owner-managed VM image.
2. **Private path:** from an authorized non-production build runner, verify the registry path, publish scanned digest-pinned images and then run the diagnostic job. Record private DNS and routing from ACA, ACR pull using the exact identity, Entra token acquisition, synthetic model inference, and telemetry/alert delivery. DNS-only diagnostics do not prove traffic traverses the approved route. Do not promote when proof is missing.
3. **Worker acceptance:** prove allowed and denied actions using the actual scoped identities; prove worker result read/list/overwrite/delete are denied, analysts cannot write, submitter cannot read results, scaler does not consume messages, and the VM has no data permissions. Record the HLD's 100-fixture timed run, duplicate and failure handling, no data in logs, and zero unexplained second-plan drift. The scheduled observer uses durable pending-work markers independent of queue visibility; prove the marker permissions, invisible-job deadline and alert/heartbeat delivery in the approved environment.
4. **Recovery and production:** after dedicated-sandbox authorization, rehearse replay, poison recovery, restore from approved versions/backup, known-good digest rollback and cleanup; record measured RTO/RPO. Never blindly delete durable case data or move production to another region. Promotion needs a reviewed exact plan, named change owner and independent operational, privacy, model-risk, retention and budget approvals. Do not run live tests from this verification checkout.

The two container-scoped read assignments add an [Azure Blob ABAC condition](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-auth-abac-attributes) to exclude `Blob.List`, which otherwise shares the blob read operation. Confirm authorized object reads and denied listing with the eventual approved test identities; Terraform validation does not evaluate the effective RBAC/ABAC result.


## Pending-work watchdog (content-free)

The portal integration must pass an `AzurePendingTracker` for the private `pending` container to `prepare_submission`. It writes a zero-byte marker with the first submission timestamp before enqueue and before returning acceptance. Same-ID retries must retain the portal digest proof and cannot refresh that timestamp. The worker deletes only that marker after a durable result or poison transfer, before queue acknowledgement. It cannot read/list/delete business results. The monitor lists only marker metadata through the same private Blob path and observes oldest **pending job age**, including invisible and deferred jobs, rather than claiming Queue peek sees in-flight work. Queue depth remains an approximate gauge.

No cross-service transaction exists: a failed/ambiguous queue send leaves a marker for reconciliation. Do not erase it on timeout: the queue may have accepted the work. A marker orphan can therefore raise a conservative alert; the operator must use the portal's durable request ledger plus queue/job/terminal evidence to resolve it, never blindly delete old markers. A terminal result committed just before a cleanup failure remains safe but may raise an orphan alert. Late duplicate delivery can temporarily have no marker after its job is terminal; a nonempty queue without any markers reports unknown coverage, not a fabricated healthy age. Do not use markers as a business audit ledger or acceptance source. Every authorized producer must use the marker contract; queue depth cannot prove marker completeness if some producers bypass it while other jobs are tracked. Restrict message-add access and exercise each approved producer during acceptance. If an acknowledgement fails after a durable write, retry the receipt without misclassifying the job as poison.

The monitor follows SDK continuation pages and fails closed above 5,000 active markers, malformed/future timestamps, denied storage access or enumeration failures. This is a deliberate operational bound, not silently truncated success. Scaling the bound or introducing a sharded index requires a revised budget/performance review. Blob versioning retains old marker versions until authorized retention policies are set; current listing excludes versions/deleted entries. Markers contain opaque UUID and timestamp only; Records Management still owns retention and cleanup. Submitter may add markers, worker delete them, monitor list metadata only (no blob download or queue message peek); these grants are container-scoped and confer no extra customer-data access.

The one-minute monitor emits `queue_observed` only after complete enumeration; known pending age >300 seconds emits an age event. Unknown evidence is critical. A separate scheduled-query alert detects no complete observation for five minutes, including observer/ingestion loss. The observer runs each minute; the alerts evaluate every five minutes (one-minute log rules require the table to already have data). The age threshold is five minutes, not a delivery-time guarantee: allow the observation interval, ingestion delay and alert evaluation interval. Confirm these delays are acceptable before promotion. Verify initial console-table ingestion, queries and action-group delivery in the future authorized environment; the checked Terraform `skip_query_validation` is not that evidence.

Sources: [Queue peek limit/visibility](https://learn.microsoft.com/en-us/rest/api/storageservices/peek-messages), [Blob list metadata and continuation](https://learn.microsoft.com/en-us/rest/api/storageservices/list-blobs), [Python ContainerClient](https://learn.microsoft.com/en-us/python/api/azure-storage-blob/azure.storage.blob.containerclient?view=azure-python), and [Azure Monitor log alert intervals](https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/alerts-create-log-alert-rule). No cloud identity, timing or alert-delivery verification is claimed by the offline tests.


## Partial failure during poison transfer

Only the application/queue owns replay of a poison transfer. The pinned
Storage clients disable implicit transport retries; the connection and read
settings are not a full job deadline. If a send response is missing,
preserve the original receipt and watchdog marker. If send succeeded but
source deletion fails, emit `poison_ack_failed` for the on-call alert, and
do not repeat the transition in that invocation. The poison and work queues
do not share a transaction. A later dequeue, lost send response, or
competing worker can still yield duplicate poison records. Reconcile using
the original `message_id` plus `message_sha256` already recorded in the
poison record, not the pop receipt or a second copy of the original data.
Do not purge or re-drive blindly. Verify actual alert delivery and recovery
in the authorized environment.

References: [Azure Storage retry options](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-retry-policy-python)
and [Queue Delete Message receipt rules](https://learn.microsoft.com/en-us/rest/api/storageservices/delete-message2).
