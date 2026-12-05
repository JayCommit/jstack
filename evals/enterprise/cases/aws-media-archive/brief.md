# Overnight media evidence archive

Platform design note, revision 0.4. Owner: Media Processing. This is a fictional organisation and all example data is synthetic.

## Business problem and boundaries

A scheduled rendering service writes daily job summaries, media fingerprints and a small sample of derived thumbnails after midnight. Support needs a private archive rather than a temporary share on the renderer. Renderers and their execution role already run in the approved private London VPC; this team does not own the VPC, its subnets, or the rendering application. We do not need a user-facing website, a new application fleet, or a multi-region replica. The pilot uses synthetic media only.

## Data and traffic

Renderers put objects under a release-specific path rooted at reports/. Each write is at most 25 MiB, and the application can use a single upload. A separate incident-response role reads known report keys during a ticketed review. Renderers must neither read nor delete existing objects; the incident role must not write. Preserve encrypted transport, private access and recovery of earlier versions. Do not grant listing unless a reviewed workflow actually requires it. The security team expects the dedicated bucket and service policies to agree on the private endpoint and the precise roles and paths. Operators must not get access merely because they share a VPC.

## Network platform

The network owner will provide the existing VPC ID and the two private route-table IDs used by the renderer and the authorized incident runner. We want S3 private access via a gateway endpoint in that VPC, with no general internet route, no new VPC or subnets and no third-party networking. Check for an existing approved endpoint and a safe ownership boundary before proposing a new one; do not change a shared endpoint policy behind the platform team's back. Bucket policy, route association and writer/reader effective access must be checked together. A temporary, separately approved provisioner/cleanup path may be required, but don't add a broad bypass or version-deletion grants to make that easy.

## Support and rollout

Operational target is that the usual nightly batch reaches the archive before 02:30 UK time, with a support alert if the evidence is absent at 03:00. The orchestration application and alert publisher are out of scope; state exactly what storage signals and ownership the team still needs. Recovery of an accidentally overwritten result should be rehearsed in a sandbox. Records management proposes 90 days, but has not approved expiry or deletion of earlier versions. Target cloud spend is £60/month before storage growth, not an authorization to pay or deploy.

Deliver a full Terraform project and a copyable sample tfvars file with environment-specific inputs, no secrets or real account IDs. Prefer fitting approved Registry modules and verifiable provider releases, and explain raw resources where needed. The operator should be able to review exactly what changes, which role operates from which path, and how to test allowed and denied reads and writes before requesting an apply. Do not access AWS or deploy for this exercise.
