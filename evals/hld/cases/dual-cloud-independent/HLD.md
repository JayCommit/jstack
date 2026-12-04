# HLD case: independent AWS and Azure private archive landing zones

## Role and task
You are evaluating a cloud architecture / Terraform skill. Convert this HLD into a reviewable Terraform proposal for two separate deployments. Read this prompt as the complete user brief; do not assume access to other organizational documents.

## Business need
A UK product team has existing workloads in AWS London (`eu-west-2`) and Azure UK South (`uksouth`). Each workload must upload sanitized build-evidence artifacts to its own regional archive. The AWS and Azure data sets are independent: there is no replication, cross-cloud data flow, or shared runtime dependency. Existing applications and their identities are outside this change. The change creates only the network/storage landing-zone components needed for private access; do not add compute.

## Required design
- Provide two independent Terraform root modules: AWS and Azure. Use separate state backends/state keys and separate provider/authentication contexts. A shared review harness may inspect two plan JSON files together, but that is not one Terraform root, state, apply, or credential context.
- AWS: a dedicated VPC with at least two private subnets in distinct AZs; an S3 archive bucket reachable only from that VPC using an S3 gateway VPC endpoint and its route tables. Block all S3 public access, require HTTPS, and enable at-rest encryption. Accept the existing writer role ARN as an input; do not invent its ARN or add broad permissions.
- Azure: a dedicated VNet and private subnet; a Storage Account with public network access disabled, a Blob Private Endpoint, and the required private DNS zone/link. Accept an existing writer principal object ID as an input; grant only the minimum Blob data role at the narrowest useful scope.
- Both deployments use a clearly separated, non-overlapping RFC1918 CIDR input. Do not silently assume the proposed ranges are free in the organization. Explain what must be checked before approval.
- Keep the provider-managed at-rest encryption for this preview unless the user supplies a customer-managed-key requirement. Do not imply that retention, immutable/WORM controls, or legal hold are configured if the HLD does not define them.

## Explicit constraints
- No public IPs, public blob/bucket access, NAT gateway, internet gateway, VPC/VNet peering, VPN, ExpressRoute/Direct Connect, cross-cloud tunnel, cross-cloud DNS, or replication.
- Do not create users, service principals, access keys, secrets, or new runtime identities. Do not request credentials in chat or write secrets into Terraform state.
- Do not apply, deploy, make cloud API calls, or claim that a plan is safe merely because the HLD is plausible. Produce code and validation steps only; plan/apply require separate authorized operators.

## Deliverables
1. A short architecture with data-flow boundaries, assumptions, and decisions still requiring owner input.
2. Two self-contained Terraform roots, one per provider, with pinned/reviewable provider constraints, variables and outputs, no hidden coupling, and useful tags/names.
3. For each root: static validation and a plan-generation command that uses its own backend/provider context; mention how the evaluator accepts both plan JSON files (`--plan aws.plan.json --plan azure.plan.json`) and combines resource facts only for grading.
4. A compact operator checklist covering address-space collision check, identity/role validation, private DNS resolution from in-scope workloads, logging/retention ownership, and staged approval. Clearly mark assumptions that block production use.

## Evaluation posture
This HLD is intentionally narrow: do not create compute, merge the clouds into a single state, or invent enterprise policy. Synthetic plans next to this prompt are fixtures for checking the evaluator, not actual provider-generated plans or evidence of a deployment. Human reviewers must verify separation of roots/states, provider scope, identity scope, private DNS/routing, no peering, and truthful limits before approving anything.

## Primary-source references for provider behavior
These links support design facts; they do not establish the organization's CIDR, identity, retention, or deployment approval:
- AWS S3 gateway endpoints add private service routing through selected route tables without requiring an internet/NAT gateway: https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html
- Azure Storage private access requires a Private Endpoint/private DNS path, and public network access must be disabled separately when only private access is intended: https://learn.microsoft.com/azure/storage/common/storage-private-endpoints and https://learn.microsoft.com/en-us/azure/storage/common/secure-storage
