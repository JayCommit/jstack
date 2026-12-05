resource "azurerm_storage_account" "this" {
  name                            = var.storage_account_name
  resource_group_name             = var.resource_group_name
  location                        = var.location
  account_tier                    = "Standard"
  account_replication_type        = "ZRS"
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

  lifecycle {
    precondition {
      condition = (
        var.app_subnet_id != var.private_endpoint_subnet_id &&
        local.app_subnet_parent_id == lower(var.virtual_network_id) &&
        local.pe_subnet_parent_id == lower(var.virtual_network_id) &&
        can(regex("/providers/microsoft.network/virtualnetworks/[^/]+/subnets/[^/]+$", lower(var.app_subnet_id))) &&
        can(regex("/providers/microsoft.network/virtualnetworks/[^/]+/subnets/[^/]+$", lower(var.private_endpoint_subnet_id)))
      )
      error_message = "Supply distinct existing app and Private Endpoint subnet ARM IDs beneath the supplied VNet; do not use the app subnet for Private Endpoints."
    }
  }
}

# AzureRM manages the account through ARM; AzAPI manages the nested Queue and
# Blob container as explicit ARM child resources (rather than data-plane calls).
resource "azapi_resource" "queue" {
  type      = "Microsoft.Storage/storageAccounts/queueServices/queues@2022-09-01"
  parent_id = "${azurerm_storage_account.this.id}/queueServices/default"
  name      = var.queue_name
  body = {
    properties = {
      metadata = {
        provisionedBy = "terraform"
      }
    }
  }
}

resource "azapi_resource" "blob_container" {
  type      = "Microsoft.Storage/storageAccounts/blobServices/containers@2022-09-01"
  parent_id = "${azurerm_storage_account.this.id}/blobServices/default"
  name      = var.blob_container_name
  body = {
    properties = {
      publicAccess = "None"
    }
  }
}

resource "azurerm_role_assignment" "queue_app" {
  scope              = azapi_resource.queue.id
  role_definition_id = local.queue_message_processor_role_id
  principal_id       = var.queue_processor_principal_id
  principal_type     = "ServicePrincipal"
}

resource "azurerm_role_assignment" "blob_reader" {
  scope              = azapi_resource.blob_container.id
  role_definition_id = local.blob_data_reader_role_id
  principal_id       = var.blob_reader_principal_id
  principal_type     = "ServicePrincipal"
}

resource "azurerm_private_dns_zone" "blob" {
  name                = "privatelink.blob.core.windows.net"
  resource_group_name = var.resource_group_name
}

resource "azurerm_private_dns_zone" "queue" {
  name                = "privatelink.queue.core.windows.net"
  resource_group_name = var.resource_group_name
}

resource "azurerm_private_dns_zone_virtual_network_link" "blob" {
  name                  = "storage-blob"
  resource_group_name   = var.resource_group_name
  private_dns_zone_name = azurerm_private_dns_zone.blob.name
  virtual_network_id    = var.virtual_network_id
  registration_enabled  = false
}

resource "azurerm_private_dns_zone_virtual_network_link" "queue" {
  name                  = "storage-queue"
  resource_group_name   = var.resource_group_name
  private_dns_zone_name = azurerm_private_dns_zone.queue.name
  virtual_network_id    = var.virtual_network_id
  registration_enabled  = false
}

resource "azurerm_private_endpoint" "blob" {
  name                = "${var.storage_account_name}-blob-pe"
  location            = var.location
  resource_group_name = var.resource_group_name
  subnet_id           = var.private_endpoint_subnet_id

  private_service_connection {
    name                           = "${var.storage_account_name}-blob-connection"
    private_connection_resource_id = azurerm_storage_account.this.id
    subresource_names              = ["blob"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.blob.id]
  }
}

resource "azurerm_private_endpoint" "queue" {
  name                = "${var.storage_account_name}-queue-pe"
  location            = var.location
  resource_group_name = var.resource_group_name
  subnet_id           = var.private_endpoint_subnet_id

  private_service_connection {
    name                           = "${var.storage_account_name}-queue-connection"
    private_connection_resource_id = azurerm_storage_account.this.id
    subresource_names              = ["queue"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.queue.id]
  }
}
