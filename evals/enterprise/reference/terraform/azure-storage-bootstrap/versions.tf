terraform {
  required_version = "= 1.12.2"

  required_providers {
    azapi = {
      source  = "Azure/azapi"
      version = "= 2.5.0"
    }
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "= 4.9.0"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

provider "azapi" {}
