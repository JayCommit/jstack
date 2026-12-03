# Preserve identity from count to for_each

Try this only in a new disposable folder. It uses Terraform 1.4 or newer and the built-in `terraform_data` resource; it creates real local state for disposable objects and requires no cloud credentials or external providers.

Save this as `main.tf`:

```hcl
terraform {
  required_version = ">= 1.4.0"
}

locals {
  items = [
    { key = "alpha", payload = "one" },
    { key = "beta", payload = "two" },
  ]
}

resource "terraform_data" "item" {
  count = length(local.items)
  input = local.items[count.index]
}
```

Initialize and apply only this synthetic fixture to create two local state entries: `terraform init -input=false`, then `terraform apply -input=false -auto-approve`. Replace `main.tf` with:

```hcl
terraform {
  required_version = ">= 1.4.0"
}

locals {
  items = {
    alpha = { key = "alpha", payload = "one" }
    beta  = { key = "beta", payload = "two" }
  }
}

resource "terraform_data" "item" {
  for_each = local.items
  input    = each.value
}

moved {
  from = terraform_data.item[0]
  to   = terraform_data.item["alpha"]
}

moved {
  from = terraform_data.item[1]
  to   = terraform_data.item["beta"]
}
```

Run `terraform plan -input=false -out=refactor.tfplan` and inspect `terraform show -json refactor.tfplan`. Expect two `resource_changes` with matching `previous_address` and `change.actions` exactly `["no-op"]`. Stop for any unexpected create, delete, replacement, or value change. A real workspace requires evidence of the old-to-new identity mapping and matching state and plan; do not apply a real plan without approval. Keep removals or input changes separate from the refactor. Treat saved plans and their JSON as sensitive unless you know they are only synthetic.

HashiCorp sources: [built-in resource](https://developer.hashicorp.com/terraform/language/resources/terraform-data), [moved blocks](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring), [for_each](https://developer.hashicorp.com/terraform/language/meta-arguments/for_each), and [plan JSON](https://developer.hashicorp.com/terraform/internals/json-format).
