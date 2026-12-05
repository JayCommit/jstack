terraform {
  required_version = ">= 1.7.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "= 4.9.0"
    }
  }
}

variable "subscription_id" {
  description = "Target subscription ID. Supply through a protected environment, never commit a real tenant value."
  type        = string
}

variable "location" {
  type    = string
  default = "uksouth"

  validation {
    condition     = lower(var.location) == "uksouth"
    error_message = "This HLD case is pinned to the UK South region (uksouth)."
  }
}

variable "resource_group_name" {
  type    = string
  default = "rg-private-worker"
}

variable "workload_vnet_name" {
  description = "Existing approved VNet into which dedicated worker and Private Endpoint subnets will be added."
  type        = string
  default     = "existing-workload-vnet"
}

variable "workload_vnet_resource_group_name" {
  type    = string
  default = "rg-network"
}

variable "bastion_vnet_name" {
  description = "Existing VNet containing the approved Bastion source subnet; may equal workload_vnet_name."
  type        = string
  default     = "existing-bastion-vnet"
}

variable "bastion_vnet_resource_group_name" {
  type    = string
  default = "rg-network"
}

variable "bastion_subnet_name" {
  type    = string
  default = "AzureBastionSubnet"
}

variable "prefix" {
  description = "Globally unique lower-case prefix; storage account names must be 3-24 lowercase letters/numbers."
  type        = string
}

variable "storage_account_name" {
  description = "Globally unique Azure Storage Account name (3-24 lowercase letters/numbers)."
  type        = string
}

variable "vm_size" {
  type    = string
  default = "Standard_B2s"
}

variable "admin_username" {
  type    = string
  default = "azureadmin"
}

variable "admin_ssh_public_key" {
  description = "Public key only; private key material must never be passed to Terraform."
  type        = string
  sensitive   = true
}

variable "gallery_image_id" {
  description = "Versioned, prebuilt Shared Image Gallery image containing the worker runtime and monitoring agent."
  type        = string
}

variable "workload_address_space" {
  description = "An exact address space reported by the existing workload VNet; subnet CIDRs are derived from this using cidrsubnet."
  type        = string

  validation {
    condition     = can(cidrnetmask(var.workload_address_space))
    error_message = "workload_address_space must be a valid IPv4 CIDR."
  }
}

variable "subnet_newbits" {
  description = "Additional prefix bits for both dedicated subnets. For example, 8 makes /24 subnets from a /16 VNet range."
  type        = number
  default     = 8
}

variable "worker_subnet_netnum" {
  description = "Subnet number within the selected VNet address space, used with cidrsubnet."
  type        = number
  default     = 1
}

variable "private_endpoint_subnet_netnum" {
  description = "Distinct subnet number within the selected VNet address space, used with cidrsubnet."
  type        = number
  default     = 2
}

variable "bastion_source_prefix" {
  description = "Existing Azure Bastion subnet CIDR; verify this against the connected VNet before use."
  type        = string
  default     = "10.42.0.0/26"
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

data "azurerm_virtual_network" "workload" {
  name                = var.workload_vnet_name
  resource_group_name = var.workload_vnet_resource_group_name
}

data "azurerm_subnet" "bastion" {
  name                 = var.bastion_subnet_name
  virtual_network_name = var.bastion_vnet_name
  resource_group_name  = var.bastion_vnet_resource_group_name
}

locals {
  worker_subnet_prefix           = cidrsubnet(var.workload_address_space, var.subnet_newbits, var.worker_subnet_netnum)
  private_endpoint_subnet_prefix = cidrsubnet(var.workload_address_space, var.subnet_newbits, var.private_endpoint_subnet_netnum)
}

resource "azurerm_resource_group" "workload" {
  name     = var.resource_group_name
  location = var.location
}

resource "azurerm_subnet" "workers" {
  name                 = "workers"
  resource_group_name  = var.workload_vnet_resource_group_name
  virtual_network_name = data.azurerm_virtual_network.workload.name
  address_prefixes     = [local.worker_subnet_prefix]

  lifecycle {
    precondition {
      condition     = contains(data.azurerm_virtual_network.workload.address_space, var.workload_address_space)
      error_message = "workload_address_space must exactly match one address space on the existing workload VNet."
    }
    precondition {
      condition     = lower(data.azurerm_virtual_network.workload.location) == lower(var.location)
      error_message = "The existing workload VNet must be in the configured workload region."
    }
    precondition {
      condition     = var.worker_subnet_netnum != var.private_endpoint_subnet_netnum
      error_message = "The worker and Private Endpoint subnet numbers must differ to prevent overlap."
    }
  }
}

resource "azurerm_network_security_group" "workers" {
  name                = "${var.prefix}-workers-nsg"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
}

resource "azurerm_network_security_rule" "allow_bastion_ssh" {
  name                        = "allow-bastion-ssh"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "22"
  source_address_prefix       = var.bastion_source_prefix
  destination_address_prefix  = "*"
  resource_group_name         = azurerm_resource_group.workload.name
  network_security_group_name = azurerm_network_security_group.workers.name

  lifecycle {
    precondition {
      condition     = contains(tolist(data.azurerm_subnet.bastion.address_prefixes), var.bastion_source_prefix)
      error_message = "The configured Bastion source CIDR must exactly match an address prefix on the existing Bastion subnet."
    }
  }
}

resource "azurerm_network_security_rule" "deny_other_inbound" {
  name                        = "deny-other-inbound"
  priority                    = 110
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = "*"
  destination_address_prefix  = "*"
  resource_group_name         = azurerm_resource_group.workload.name
  network_security_group_name = azurerm_network_security_group.workers.name
}

resource "azurerm_subnet_network_security_group_association" "workers" {
  subnet_id                 = azurerm_subnet.workers.id
  network_security_group_id = azurerm_network_security_group.workers.id
}

resource "azurerm_subnet" "private_endpoints" {
  name                              = "private-endpoints"
  resource_group_name               = var.workload_vnet_resource_group_name
  virtual_network_name              = data.azurerm_virtual_network.workload.name
  address_prefixes                  = [local.private_endpoint_subnet_prefix]
  private_endpoint_network_policies = "Disabled"
}

resource "azurerm_route_table" "workers" {
  name                = "${var.prefix}-workers-rt"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
}

resource "azurerm_route" "deny_general_egress" {
  name                = "deny-default-egress"
  resource_group_name = azurerm_resource_group.workload.name
  route_table_name    = azurerm_route_table.workers.name
  address_prefix      = "0.0.0.0/0"
  next_hop_type       = "None"
}

resource "azurerm_subnet_route_table_association" "workers" {
  subnet_id      = azurerm_subnet.workers.id
  route_table_id = azurerm_route_table.workers.id
}

resource "azurerm_network_interface" "worker" {
  name                = "${var.prefix}-worker-nic"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name

  ip_configuration {
    name                          = "worker"
    subnet_id                     = azurerm_subnet.workers.id
    private_ip_address_allocation = "Dynamic"
    public_ip_address_id          = null
  }
}

resource "azurerm_linux_virtual_machine" "worker" {
  name                            = "${var.prefix}-worker"
  resource_group_name             = azurerm_resource_group.workload.name
  location                        = azurerm_resource_group.workload.location
  size                            = var.vm_size
  admin_username                  = var.admin_username
  network_interface_ids           = [azurerm_network_interface.worker.id]
  source_image_id                 = var.gallery_image_id
  disable_password_authentication = true

  admin_ssh_key {
    username   = var.admin_username
    public_key = var.admin_ssh_public_key
  }

  identity {
    type = "SystemAssigned"
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "StandardSSD_LRS"
  }
}

resource "azurerm_storage_account" "worker_data" {
  name                            = var.storage_account_name
  resource_group_name             = azurerm_resource_group.workload.name
  location                        = azurerm_resource_group.workload.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  https_traffic_only_enabled      = true
  min_tls_version                 = "TLS1_2"
  public_network_access_enabled   = false
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false

  network_rules {
    default_action = "Deny"
    bypass         = ["None"]
  }
}

resource "azurerm_storage_container" "inbox" {
  name                  = "inbox"
  storage_account_id    = azurerm_storage_account.worker_data.id
  container_access_type = "private"
}

resource "azurerm_storage_container" "outbox" {
  name                  = "outbox"
  storage_account_id    = azurerm_storage_account.worker_data.id
  container_access_type = "private"
}

resource "azurerm_private_dns_zone" "blob" {
  name                = "privatelink.blob.core.windows.net"
  resource_group_name = azurerm_resource_group.workload.name
}

resource "azurerm_private_dns_zone_virtual_network_link" "workload" {
  name                  = "${var.prefix}-blob-zone-link"
  resource_group_name   = azurerm_resource_group.workload.name
  private_dns_zone_name = azurerm_private_dns_zone.blob.name
  virtual_network_id    = data.azurerm_virtual_network.workload.id
  registration_enabled  = false
}

resource "azurerm_private_endpoint" "blob" {
  name                = "${var.prefix}-blob-pe"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  subnet_id           = azurerm_subnet.private_endpoints.id

  private_service_connection {
    name                           = "${var.prefix}-blob-psc"
    private_connection_resource_id = azurerm_storage_account.worker_data.id
    is_manual_connection           = false
    subresource_names              = ["blob"]
  }

  private_dns_zone_group {
    name                 = "blob-zone-group"
    private_dns_zone_ids = [azurerm_private_dns_zone.blob.id]
  }
}

resource "azurerm_role_assignment" "inbox_reader" {
  scope                = azurerm_storage_container.inbox.resource_manager_id
  role_definition_name = "Storage Blob Data Reader"
  principal_id         = azurerm_linux_virtual_machine.worker.identity[0].principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_definition" "outbox_blob_writer" {
  name              = "${var.storage_account_name}-private-worker-blob-write"
  scope             = azurerm_resource_group.workload.id
  assignable_scopes = [azurerm_resource_group.workload.id]
  description       = "Writes block blobs without read, delete or container management access."

  permissions {
    actions      = []
    data_actions = ["Microsoft.Storage/storageAccounts/blobServices/containers/blobs/write"]
  }
}

resource "azurerm_role_assignment" "outbox_writer" {
  scope              = azurerm_storage_container.outbox.resource_manager_id
  role_definition_id = azurerm_role_definition.outbox_blob_writer.role_definition_resource_id
  principal_id       = azurerm_linux_virtual_machine.worker.identity[0].principal_id
  principal_type     = "ServicePrincipal"
}
