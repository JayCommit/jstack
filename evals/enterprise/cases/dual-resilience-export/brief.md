# Regional resilience evidence export

Design outline, revision 0.2. Owning teams: Release Engineering and the cloud platform teams. This is a fictional organisation and does not contain customer records.

## Purpose and division of ownership

We run UK release jobs in separate Azure and AWS landing zones. Operational review needs each service's release evidence even when the other platform is unavailable. Each job uploads its own per-run evidence package to its own regional store. Evidence is not copied between providers, neither provider needs the other to work, and there is no requirement to connect the networks, share credentials, or introduce a common Terraform state. Writers, identity lifecycle, release tooling and landing-zone networking are already managed by their owners; this project delivers storage plus the writer access paths only.

## Azure path

On Azure the release agents already run in an approved UK South VNet. Networking owns the private-endpoint subnet and the shared Blob private DNS zone. The writer identity and intended network and DNS resources will be passed to the project from the platform inventory. Require the ordinary Blob hostname to resolve to the private endpoint from the agents, with no public storage access or shared key signing. Every release produces a uniquely named block blob. The writer may create new blobs only; it must not overwrite, list, read or delete stored evidence. Build the narrow permission on the dedicated evidence container. Escalate if the planned upload client needs a wider operation instead of broadening its rights without approval.

## AWS path

On AWS the agents already run in the London VPC. Networking will identify which existing private route tables carry the agents' traffic and approve the S3 gateway endpoint association. No new VPC, public route or cross-cloud network is wanted. Use one dedicated, encrypted, versioned private bucket. The approved writer may put only into the evidence prefix through the approved endpoint over TLS. The writer must not list, read or delete; the application supplies the complete key. Keep any operator maintenance separately governed, and show who must verify that an approved path exists for the exact required actions.

## Operation and acceptance

Release Engineering wants uploads within five minutes of a completed release; both teams will test that with synthetic bundles under 25 MiB. If one region generates no evidence, the other must still work. Cloud teams retain separate on-call ownership and their own exact change approvals. The records team has not yet approved deletion policies, and the platform owners still need to agree on cost ceilings, logs and a sandbox account/subscription. Do not put guessed values in either environment. No shared DR or compliance claim follows from the two independent stores.

Deliver an independently runnable Terraform root for each provider, not one root with two provider blocks and shared state. Supply safe example tfvars for each, use Azure Verified Modules where appropriate on Azure, and verify AWS publisher and provider provenance. Use small raw pieces where needed with a clear rationale and consistent variables. Provide an operator handoff covering precise allowed and denied checks from each writer's network and separate change and cleanup boundaries. Do not access either cloud or deploy in this exercise.
