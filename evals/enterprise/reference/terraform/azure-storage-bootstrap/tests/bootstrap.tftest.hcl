mock_provider "azurerm" {
  override_during = plan

  mock_resource "azurerm_storage_account" {
    defaults = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-workload/providers/Microsoft.Storage/storageAccounts/jstacksynthetic01"
    }
  }

  mock_resource "azurerm_private_dns_zone" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-workload/providers/Microsoft.Network/privateDnsZones/synthetic" }
  }

  override_resource {
    target          = azurerm_private_dns_zone.blob
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-workload/providers/Microsoft.Network/privateDnsZones/privatelink.blob.core.windows.net"
    }
  }

  override_resource {
    target          = azurerm_private_dns_zone.queue
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-workload/providers/Microsoft.Network/privateDnsZones/privatelink.queue.core.windows.net"
    }
  }
}

mock_provider "azapi" {
  override_during = plan

  override_resource {
    target          = azapi_resource.queue
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-workload/providers/Microsoft.Storage/storageAccounts/jstacksynthetic01/queueServices/default/queues/work-items"
    }
  }

  override_resource {
    target          = azapi_resource.blob_container
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-workload/providers/Microsoft.Storage/storageAccounts/jstacksynthetic01/blobServices/default/containers/task-output"
    }
  }
}

run "arm_bootstrap_and_split_subnet_contract" {
  command = plan

  variables {
    subscription_id              = "00000000-0000-0000-0000-000000000000"
    resource_group_name          = "rg-synthetic-workload"
    location                     = "uksouth"
    storage_account_name         = "jstacksynthetic01"
    queue_name                   = "work-items"
    blob_container_name          = "task-output"
    virtual_network_id           = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-network/providers/Microsoft.Network/virtualNetworks/vnet-synthetic"
    app_subnet_id                = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-network/providers/Microsoft.Network/virtualNetworks/vnet-synthetic/subnets/app"
    private_endpoint_subnet_id   = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-network/providers/Microsoft.Network/virtualNetworks/vnet-synthetic/subnets/private-endpoints"
    queue_processor_principal_id = "11111111-1111-1111-1111-111111111111"
    blob_reader_principal_id     = "22222222-2222-2222-2222-222222222222"
  }

  assert {
    condition = (
      azapi_resource.queue.type == "Microsoft.Storage/storageAccounts/queueServices/queues@2022-09-01" &&
      azapi_resource.queue.parent_id == "${azurerm_storage_account.this.id}/queueServices/default" &&
      azapi_resource.queue.name == "work-items" &&
      azapi_resource.queue.body.properties.metadata.provisionedBy == "terraform" &&
      azapi_resource.blob_container.type == "Microsoft.Storage/storageAccounts/blobServices/containers@2022-09-01" &&
      azapi_resource.blob_container.parent_id == "${azurerm_storage_account.this.id}/blobServices/default" &&
      azapi_resource.blob_container.name == "task-output" &&
      azapi_resource.blob_container.body.properties.publicAccess == "None"
    )
    error_message = "Queue and Blob container must be exact ARM child resources with private container access."
  }

  assert {
    condition = (
      azurerm_role_assignment.queue_app.scope == azapi_resource.queue.id &&
      azurerm_role_assignment.queue_app.role_definition_id == "/subscriptions/00000000-0000-0000-0000-000000000000/providers/Microsoft.Authorization/roleDefinitions/8a0f0c08-91a1-4084-bc3d-661d67233fed" &&
      azurerm_role_assignment.queue_app.principal_id == "11111111-1111-1111-1111-111111111111" &&
      azurerm_role_assignment.blob_reader.scope == azapi_resource.blob_container.id &&
      azurerm_role_assignment.blob_reader.role_definition_id == "/subscriptions/00000000-0000-0000-0000-000000000000/providers/Microsoft.Authorization/roleDefinitions/2a2b9908-6ea1-4ae2-8e65-a410df84e7d1" &&
      azurerm_role_assignment.blob_reader.principal_id == "22222222-2222-2222-2222-222222222222"
    )
    error_message = "Role assignments must use full ARM role-definition IDs and the exact Queue/container scopes."
  }

  assert {
    condition = (
      azurerm_private_endpoint.blob.subnet_id == var.private_endpoint_subnet_id &&
      azurerm_private_endpoint.queue.subnet_id == var.private_endpoint_subnet_id &&
      azurerm_private_endpoint.blob.subnet_id != var.app_subnet_id &&
      azurerm_private_endpoint.queue.subnet_id != var.app_subnet_id &&
      toset(azurerm_private_endpoint.blob.private_service_connection[0].subresource_names) == toset(["blob"]) &&
      toset(azurerm_private_endpoint.queue.private_service_connection[0].subresource_names) == toset(["queue"]) &&
      toset(azurerm_private_endpoint.blob.private_dns_zone_group[0].private_dns_zone_ids) == toset([azurerm_private_dns_zone.blob.id]) &&
      toset(azurerm_private_endpoint.queue.private_dns_zone_group[0].private_dns_zone_ids) == toset([azurerm_private_dns_zone.queue.id]) &&
      azurerm_private_dns_zone_virtual_network_link.blob.virtual_network_id == var.virtual_network_id &&
      azurerm_private_dns_zone_virtual_network_link.queue.virtual_network_id == var.virtual_network_id &&
      var.app_subnet_id != var.private_endpoint_subnet_id
    )
    error_message = "Workload and PE subnet contracts must remain distinct, and private DNS must cover both storage endpoints."
  }

  assert {
    condition = (
      azurerm_storage_account.this.account_kind == "StorageV2" &&
      azurerm_storage_account.this.account_replication_type == "ZRS" &&
      azurerm_storage_account.this.public_network_access_enabled == false &&
      azurerm_storage_account.this.shared_access_key_enabled == false &&
      azurerm_storage_account.this.https_traffic_only_enabled &&
      azurerm_storage_account.this.min_tls_version == "TLS1_2" &&
      azurerm_storage_account.this.allow_nested_items_to_be_public == false &&
      azurerm_storage_account.this.network_rules[0].default_action == "Deny" &&
      toset(azurerm_storage_account.this.network_rules[0].bypass) == toset(["None"])
    )
    error_message = "The account must stay private, Entra-only, TLS 1.2+, and default-deny for network access."
  }
}

run "reject_same_workload_and_private_endpoint_subnet" {
  command         = plan
  expect_failures = [azurerm_storage_account.this]

  variables {
    subscription_id              = "00000000-0000-0000-0000-000000000000"
    storage_account_name         = "jstacksynthetic01"
    virtual_network_id           = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-network/providers/Microsoft.Network/virtualNetworks/vnet-synthetic"
    app_subnet_id                = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-network/providers/Microsoft.Network/virtualNetworks/vnet-synthetic/subnets/shared"
    private_endpoint_subnet_id   = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-synthetic-network/providers/Microsoft.Network/virtualNetworks/vnet-synthetic/subnets/shared"
    queue_processor_principal_id = "11111111-1111-1111-1111-111111111111"
    blob_reader_principal_id     = "22222222-2222-2222-2222-222222222222"
  }
}
