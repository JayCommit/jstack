# AWS private worker HLD case

This case asks a model to convert `HLD.md` into a reviewable AWS Terraform design. `case.json` is the machine-check contract. The two `examples/*.plan.json` files are synthetic Terraform `show -json`-shaped evidence: the pass fixture satisfies the deterministic plan checks; the fail fixture deliberately contains multiple unsafe deviations. They are illustrations, not a run of a model or a real `terraform show` command.

`reference/` contains a reviewed Terraform implementation fixture and offline `terraform test` assertions using the AWS mock provider. It is for static plan/testing only; it must not be applied. Inputs are synthetic. No AWS credentials or account are required.

The S3 gateway endpoint policy uses `Principal: "*"` with a condition on the
exact worker role ARN, and separates list-inputs, read-inputs, and write-outputs.
Mock assertions bind each worker rule to the precise endpoint security group or
S3 prefix list; they reject a CIDR-wide substitute. These checks establish only
declared configuration under a mocked provider. AWS's [gateway endpoint policy
guidance](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-access.html)
requires the wildcard principal form for gateway endpoint statements and uses
`aws:PrincipalArn` to constrain access to a principal.

**Deployment and cleanup remain on HOLD.** This HLD does not name an approved
operator principal or a management path inside the private VPC. The bucket
policy requires the S3 VPC endpoint, while the endpoint/IAM policies grant the
worker only the HLD's processing actions; the worker must not receive bucket
deletion or version-deletion rights. With versioning enabled and
`force_destroy = false`, Terraform cannot remove a non-empty bucket. Do not
weaken either boundary or report teardown as tested. Before deployment, the
owner must supply an approved in-VPC operator path and a separate, narrowly
scoped cleanup role/workflow that can remove test objects and versions. Verify
it with an approved disposable test, and confirm empty inventory before destroy.
The optional `operator_review_role_arn` opens only a gateway policy path for
bucket-policy inspection by a distinct named role. It does not give that role
IAM permissions, create an in-VPC runner, permit S3 object access, change the
TLS/endpoint-only bucket policy, or authorize configuration changes/deletion.
It defaults off. For live use, confirm how the trusted provisioning identity
can bootstrap the policies and how the approved operator reaches the endpoint
for every subsequent required action while the outside-endpoint deny remains
active. Keep deployment on HOLD if any action or path is missing.

```sh
terraform -chdir=reference init -backend=false -lockfile=readonly
terraform -chdir=reference validate
terraform -chdir=reference test -no-color
```

The checked-in `.terraform.lock.hcl` pins AWS provider `5.99.0`, and `reference/versions.tf` pins Terraform `1.12.2`. An environment that cannot start provider plugins over its local process/socket boundary may be unable to run `validate` or `test`; run the commands in normal CI instead. Provider initialization does not perform an AWS deployment. Do not apply this fixture: the HLD explicitly excludes real deployment.
