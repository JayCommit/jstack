# Reviewed reference fixture

This fixture is a reference implementation for the synthetic `azure-private-worker` case, not a deployment recipe certified for a specific tenant. It intentionally creates no public IP, inbound SSH rule, public storage path, broad data role, or general Internet egress. It uses a prebuilt Shared Image Gallery image (supplied by ID) so Terraform does not install packages or fetch bootstrap scripts from the Internet.

The mock test is plan-only and uses Terraform's native provider mocks. It does not authenticate to Azure, contact a cloud API, or apply resources. Before an operator separately approves any deployment, validate the actual Shared Image Gallery image, existing Bastion/admin path, approved route behavior, DNS forwarders/resolvers, Azure platform dependencies, and the resource provider/API behavior in the target subscription. A plan does not establish runtime DNS, token acquisition, RBAC propagation, or blob read/write success.

Reference sources for the design and version-sensitive implementation include [Azure Storage private endpoints](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints), [Azure Blob Storage built-in data roles](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/storage#storage-blob-data-reader), [Azure Bastion](https://learn.microsoft.com/en-us/azure/bastion/bastion-overview), [AzureRM provider version history](https://learn.microsoft.com/en-us/azure/developer/terraform/provider-version-history-azurerm), and [Terraform provider mocking](https://developer.hashicorp.com/terraform/language/tests/mocking).

The fixture pins AzureRM `4.9.0` and requires Terraform `1.7.0` or newer because native test mocking was added in 1.7. AzureRM 4.9 is the first provider release supporting `storage_account_id` on `azurerm_storage_container`; its Resource Manager container ID is used for least-privilege RBAC scope. A reviewed `.terraform.lock.hcl` is included for Linux AMD64 and Windows AMD64. CI should use `terraform init -backend=false -lockfile=readonly`. The lock was generated from signed provider metadata, but provider schema validation and the mocked test could not complete in this environment because the downloaded provider process failed its plugin handshake; no Terraform validation or passing mock test is claimed.

Run from this directory after preparing a reviewed lock file:

```sh
terraform init -backend=false -lockfile=readonly
terraform test
```

The mocked test needs no Azure credentials and makes no Azure API calls. A normal `terraform plan` uses the real provider and is intentionally not part of this offline evaluation; do not run it against a tenant as part of the case. Never run `terraform apply` as part of this evaluation. The plan JSON examples alongside the case are synthetic, intended to exercise the grading contract, and are not Terraform CLI output from a live subscription.
