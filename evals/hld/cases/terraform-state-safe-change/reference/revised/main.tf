terraform {
  required_version = "= 1.12.2"
}

locals {
  items = toset(["alpha", "beta"])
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
