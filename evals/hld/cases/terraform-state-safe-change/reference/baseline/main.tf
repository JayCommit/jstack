terraform {
  required_version = "= 1.12.2"
}

locals {
  items = ["alpha", "beta"]
}

resource "terraform_data" "item" {
  count = length(local.items)
  input = local.items[count.index]
}
