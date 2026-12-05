# Offline write-only report contract

`write_only.py` is a small, benchmark-owned regression contract for the
application worker requested by the enterprise briefs. It checks the storage
operation and queue-ack boundary without importing AWS/Azure SDKs or making
network calls. The fake providers in `tests/test_enterprise_worker_contract.py`
assert the request shape. This is **not** a model evaluation, provider emulator,
Terraform test, live identity/RBAC check, deployment test, or production-ready
worker implementation.

## Contract

1. The trusted queue adapter authenticates the delivery. It verifies the exact
   input bytes against the immutable job digest before constructing a
   `VerifiedJob` with `verify_job`.
2. The worker validates model output as bounded JSON with an exact schema before
   contacting storage. It includes the verified job ID, correlation ID, and
   input SHA-256 in the deterministic report body. Model output never selects
   the object name or storage destination.
3. Each provider receives exactly one create-only request. No `HEAD`, `GET`,
   list, read-back, or overwrite fallback is permitted.
4. A new durable object is acknowledged only after the provider reports
   success. A failed, denied, unrecognized, or ambiguous write is not acked.
   An ack failure after a successful write is also safe to redeliver.
5. A duplicate is acknowledged only for a digest-verified immutable logical
   job under this writer's exclusive `reports/v1/` namespace. There must be no
   other writer, rename/mutation path, or lifecycle deletion for active keys.
   Replay classification does not claim byte-for-byte read-back verification;
   this principal intentionally has no read permission.

### AWS S3

The adapter makes one `PutObject` with `If-None-Match: *`. Exact
`412 PreconditionFailed` is treated as a logical duplicate under the namespace
assumptions above. Exact `409 ConditionalRequestConflict` is a retryable
conflict and never acknowledges. Exact `403` is denied and never acknowledges.
Unknown responses fail closed. AWS documents these conditional-write status
semantics in [Conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)
and the [PutObject API](https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html).

In a versioned bucket, S3's conditional check is against the current version;
the bucket policy, delete/version permissions, and lifecycle policy must uphold
the exclusive immutable-key assumption. The mock contract cannot verify those
controls.

### Azure Blob Storage

The adapter makes one `Put Blob` with `If-None-Match: *` and `x-ms-blob-type:
BlockBlob`. It never falls back to overwrite or reads first. Only exact
`412 ConditionNotMet` or `409 BlobAlreadyExists` for that create-only request is
treated as a duplicate. Exact `403` is denied. Other errors fail closed.
For Microsoft Entra authorization, the documented action for creating a new
block blob is
`Microsoft.Storage/storageAccounts/blobServices/containers/blobs/add/action`;
creating or replacing an existing blob requires the broader
`.../blobs/write` action. See the permission table in Microsoft's [Put Blob REST API](https://learn.microsoft.com/en-us/rest/api/storageservices/put-blob)
and the [Entra authorization table](https://learn.microsoft.com/en-us/rest/api/storageservices/authorize-with-azure-active-directory).
The built-in Storage Blob Data Contributor role includes broader write access,
so it is not proof of create-only least privilege. A custom role and/or
supported Azure ABAC condition must be reviewed for the intended container and
prefix; this mock cannot prove the effective role.

The specific role assignment, data-plane authorization, conditions, scope,
denies, private endpoint, DNS, and tenant policy require separate target-side
review. A mocked `403` test is not proof that the real identity is least
privileged.

## Run locally

From the repository root:

```sh
python -m unittest tests.test_enterprise_worker_contract -v
```

The test module injects tiny fakes; it does not import cloud SDKs, access
credentials, invoke a model, or contact either cloud. Passing only establishes
that this reference helper obeys its tested offline contract. It does not prove
that a generated candidate contains or uses this implementation.
