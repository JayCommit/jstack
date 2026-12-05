terraform {
  required_version = "= 1.12.2"
  required_providers {
    azurerm = { source = "hashicorp/azurerm", version = "= 4.72.0" }
    azapi   = { source = "Azure/azapi", version = "= 2.12.0" }
    random  = { source = "hashicorp/random", version = "= 3.9.1" }
    time    = { source = "hashicorp/time", version = "= 0.14.2" }
  }
  backend "azurerm" {}
}

provider "azurerm" {
  subscription_id                 = var.subscription_id
  tenant_id                       = var.tenant_id
  storage_use_azuread             = true
  resource_provider_registrations = "none"
  features {}
}

provider "azapi" {
  subscription_id            = var.subscription_id
  tenant_id                  = var.tenant_id
  skip_provider_registration = true
}

module "cea" {
  source          = "../../modules/cea"
  subscription_id = var.subscription_id
  tenant_id       = var.tenant_id
  settings        = var.settings
}
