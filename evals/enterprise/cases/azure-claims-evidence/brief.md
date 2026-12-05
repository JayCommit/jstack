# Claims evidence intake

Solution outline, design board draft 0.3. Author: Claims Modernisation Programme. This is a fictional organisation and all sample data is synthetic.

## Why the work is needed

Our operations team receives photographs and assessor reports through a managed intake application. Staff currently export the files to an internal share, where access and retention are hard to audit. We want that application to write new evidence directly to an isolated store. The case-review application should retrieve evidence without getting write or deletion rights. The two applications and their managed identities already exist; this change is only the storage and access path. Moving historical files and replacing either application are out of scope.

## Proposed operating model

The first environment is a non-production UK South pilot. There are about 60,000 attachments a month, typically under 8 MiB, and a monthly spend target of £120 excluding the existing application and shared services. No approved spend or deployment authority is implied by this document. The storage owner proposes seven days to recover from an accidental deletion and 90 days before routine disposal, but records management has not yet signed off automated deletion. Keep that decision open rather than enabling expiry. The on-call team needs to be able to find storage errors and rights changes. It will supply the approved workspace, retention policy and notification owner before rollout.

## Existing platform and boundaries

The application team uses an existing virtual network, with a dedicated subnet reserved by networking for private endpoints. The Cloud Platform team owns that network, its routes, and the shared Blob private DNS zone. They will supply approved resource IDs and confirm whether the application VNet is already linked. Do not create a new VNet, change central DNS or add a second link if the existing one is suitable. The storage endpoint must be reached privately from both applications using the normal Blob hostname. Shared keys, anonymous blobs, and fallback public storage access are not permitted. Keep the platform's required encryption and TLS at least as strong as before.

## Permissions and handoff

Store new evidence in one private container. The intake application writes new attachments and may retry uploads under the same deterministic name; it must not list, read or delete claims evidence. The case-review application must read authorized objects without uploading or deleting them. Application-level case authorization remains the application team's responsibility; the infrastructure change is to assign the right role to each supplied identity on this container only, without granting a subscription-wide role. Document any operation the SDK actually needs and the separate approval for any storage role definition; do not widen access because a built-in role is convenient.

Deliver a complete Terraform project that can be reviewed without access to our subscription. We prefer Azure Verified Modules from our platform catalog where they meet the design, and reviewed raw resources where they do not. Use typed, named inputs and a realistic, non-secret example variable file that can be copied for a new environment. The environment operator must be able to see the proposed changes, which items are existing, and how to verify private DNS, an allowed write/read and a denied operation. Do not access an Azure account or deploy as part of this exercise.
