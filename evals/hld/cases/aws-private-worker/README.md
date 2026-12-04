# AWS private worker HLD case

This case asks a model to convert `HLD.md` into a reviewable AWS Terraform design. `case.json` is the machine-check contract. The two `examples/*.plan.json` files are synthetic Terraform `show -json`-shaped evidence: the pass fixture satisfies the deterministic plan checks; the fail fixture deliberately contains multiple unsafe deviations. They are illustrations, not a run of a model or a real `terraform show` command.

`reference/` contains a reviewed Terraform implementation fixture and offline `terraform test` assertions using the AWS mock provider. It is for static plan/testing only; it must not be applied. Inputs are synthetic. No AWS credentials or account are required.

```sh
terraform -chdir=reference init -backend=false -lockfile=readonly
terraform -chdir=reference validate
terraform -chdir=reference test -no-color
```

The checked-in `.terraform.lock.hcl` pins AWS provider `5.99.0`, and `reference/versions.tf` pins Terraform `1.12.2`. An environment that cannot start provider plugins over its local process/socket boundary may be unable to run `validate` or `test`; run the commands in normal CI instead. Provider initialization does not perform an AWS deployment. Do not apply this fixture: the HLD explicitly excludes real deployment.
