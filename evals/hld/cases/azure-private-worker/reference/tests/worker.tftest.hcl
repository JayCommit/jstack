mock_provider "azurerm" {
  override_during = plan

  mock_data "azurerm_virtual_network" {
    defaults = {
      id                  = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-network/providers/Microsoft.Network/virtualNetworks/existing-workload-vnet"
      name                = "existing-workload-vnet"
      resource_group_name = "rg-network"
      location            = "uksouth"
      address_space       = ["10.42.0.0/16"]
    }
  }

  mock_data "azurerm_subnet" {
    defaults = {
      id                  = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-network/providers/Microsoft.Network/virtualNetworks/existing-workload-vnet/subnets/AzureBastionSubnet"
      name                = "AzureBastionSubnet"
      resource_group_name = "rg-network"
      address_prefixes    = ["10.42.0.0/26"]
    }
  }

  mock_resource "azurerm_linux_virtual_machine" {
    defaults = {
      identity = {
        principal_id = "00000000-0000-0000-0000-000000000001"
      }
    }
  }

  mock_resource "azurerm_role_definition" {
    defaults = {
      role_definition_resource_id = "/subscriptions/00000000-0000-0000-0000-000000000000/providers/Microsoft.Authorization/roleDefinitions/00000000-0000-0000-0000-000000000002"
    }
  }

}

override_resource {
  target          = azurerm_storage_container.inbox
  override_during = plan
  values = {
    resource_manager_id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-private-worker/providers/Microsoft.Storage/storageAccounts/jstackworker123/blobServices/default/containers/inbox"
  }
}

override_resource {
  target          = azurerm_storage_container.outbox
  override_during = plan
  values = {
    resource_manager_id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-private-worker/providers/Microsoft.Storage/storageAccounts/jstackworker123/blobServices/default/containers/outbox"
  }
}

override_resource {
  target          = azurerm_subnet.workers
  override_during = plan
  values = {
    id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-network/providers/Microsoft.Network/virtualNetworks/existing-workload-vnet/subnets/workers"
  }
}

run "private_worker_plan_contract" {
  command = plan

  variables {
    subscription_id                   = "00000000-0000-0000-0000-000000000000"
    prefix                            = "jstackworker"
    storage_account_name              = "jstackworker123"
    admin_ssh_public_key              = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQC1X4nbgo19q6dDuHlbwqij/RHMADiY4fjNrzQzBVqsUvSi+WkMYEz3QatCW3HQKM6rBu5pZRm/hqG1eP9kis7D56CADvJgvKYpf/T9HpbPPUjuFLMGCT89mZgj73CayNXIKp0zG2hWfHLmu2r3Lb4sBQJWf7ty4uqa3jNfchNINGc7jDTu0h329O7dw8wYylpO0YoO21fePZnjEPRUjvy6fB9RBVFsvVmvzvIabrexoVQD9oOgsCDi13rwzBDs55gWj31Yw8AxaVZs834k7NuI3zhYbws6Nchp77srQ4bo+w705FxzGhWpR8PsMLFeiAHM7SG9ze+fORTZ3jzanSaJ jstack-synthetic-plan-only"
    workload_address_space            = "10.42.0.0/16"
    gallery_image_id                  = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/images/providers/Microsoft.Compute/galleries/approved/images/private-worker/versions/1.0.0"
    workload_vnet_name                = "existing-workload-vnet"
    workload_vnet_resource_group_name = "rg-network"
    bastion_vnet_name                 = "existing-workload-vnet"
    bastion_vnet_resource_group_name  = "rg-network"
    bastion_subnet_name               = "AzureBastionSubnet"
    bastion_source_prefix             = "10.42.0.0/26"
  }

  assert {
    condition = (
      contains(tolist(data.azurerm_virtual_network.workload.address_space), var.workload_address_space) &&
      lower(data.azurerm_virtual_network.workload.location) == lower(var.location) &&
      local.worker_subnet_prefix == "10.42.1.0/24" &&
      local.private_endpoint_subnet_prefix == "10.42.2.0/24" &&
      local.worker_subnet_prefix != local.private_endpoint_subnet_prefix &&
      contains(tolist(data.azurerm_subnet.bastion.address_prefixes), var.bastion_source_prefix) &&
      azurerm_network_security_rule.allow_bastion_ssh.source_address_prefix == var.bastion_source_prefix
    )
    error_message = "Select a real VNet address space, derive distinct in-range subnet prefixes, and restrict SSH to the mocked existing Bastion source prefix."
  }

  assert {
    condition = (
      azurerm_subnet.workers.virtual_network_name == data.azurerm_virtual_network.workload.name &&
      azurerm_subnet.private_endpoints.virtual_network_name == data.azurerm_virtual_network.workload.name &&
      azurerm_private_dns_zone_virtual_network_link.workload.virtual_network_id == data.azurerm_virtual_network.workload.id
    )
    error_message = "Both dedicated subnets and the private DNS link must use the verified existing workload VNet."
  }

  assert {
    condition     = azurerm_network_interface.worker.ip_configuration[0].public_ip_address_id == null
    error_message = "The worker NIC must not reference a public IP."
  }

  assert {
    condition     = azurerm_network_security_rule.allow_bastion_ssh.source_address_prefix == var.bastion_source_prefix && azurerm_network_security_rule.allow_bastion_ssh.destination_port_range == "22" && azurerm_network_security_rule.allow_bastion_ssh.access == "Allow"
    error_message = "SSH must be allowed only from the existing Bastion subnet."
  }

  assert {
    condition     = azurerm_network_security_rule.deny_other_inbound.access == "Deny" && azurerm_network_security_rule.deny_other_inbound.protocol == "*" && azurerm_network_security_rule.deny_other_inbound.destination_port_range == "*"
    error_message = "All inbound traffic other than the explicit Bastion SSH rule must be denied."
  }

  assert {
    condition     = azurerm_subnet_network_security_group_association.workers.subnet_id == azurerm_subnet.workers.id
    error_message = "The restrictive NSG must be associated with the worker subnet."
  }

  assert {
    condition     = azurerm_linux_virtual_machine.worker.disable_password_authentication && azurerm_linux_virtual_machine.worker.identity[0].type == "SystemAssigned"
    error_message = "The Linux worker must use SSH-key administration and a managed identity, never password authentication."
  }

  assert {
    condition     = azurerm_storage_account.worker_data.public_network_access_enabled == false && azurerm_storage_account.worker_data.shared_access_key_enabled == false && azurerm_storage_account.worker_data.allow_nested_items_to_be_public == false
    error_message = "The storage account must disable public network access, shared keys, and anonymous containers."
  }

  assert {
    condition     = azurerm_storage_account.worker_data.min_tls_version == "TLS1_2" && azurerm_storage_account.worker_data.network_rules[0].default_action == "Deny"
    error_message = "Storage must require TLS 1.2 and default-deny network rules."
  }

  assert {
    condition     = azurerm_storage_container.inbox.container_access_type == "private" && azurerm_storage_container.outbox.container_access_type == "private"
    error_message = "Both worker containers must be private."
  }

  assert {
    condition     = length(azurerm_private_endpoint.blob.private_service_connection[0].subresource_names) == 1 && contains(tolist(azurerm_private_endpoint.blob.private_service_connection[0].subresource_names), "blob")
    error_message = "The Private Endpoint must target the Blob subresource."
  }

  assert {
    condition     = azurerm_private_dns_zone.blob.name == "privatelink.blob.core.windows.net" && azurerm_private_dns_zone_virtual_network_link.workload.registration_enabled == false
    error_message = "The Blob private DNS zone must be linked without dynamic VM record registration."
  }

  assert {
    condition     = azurerm_route.deny_general_egress.address_prefix == "0.0.0.0/0" && azurerm_route.deny_general_egress.next_hop_type == "None" && azurerm_subnet_route_table_association.workers.subnet_id == azurerm_subnet.workers.id
    error_message = "The workload subnet must be associated with an explicit default-egress discard route."
  }

  assert {
    condition     = azurerm_role_assignment.inbox_reader.role_definition_name == "Storage Blob Data Reader" && azurerm_role_assignment.inbox_reader.scope == azurerm_storage_container.inbox.resource_manager_id && azurerm_role_assignment.inbox_reader.principal_id == azurerm_linux_virtual_machine.worker.identity[0].principal_id
    error_message = "Inbox read permissions must be scoped to the inbox container and assigned to the VM identity."
  }

  assert {
    condition = (
      toset(one(azurerm_role_definition.outbox_blob_writer.permissions).data_actions) ==
      toset(["Microsoft.Storage/storageAccounts/blobServices/containers/blobs/write"]) &&
      length(one(azurerm_role_definition.outbox_blob_writer.permissions).actions) == 0
    )
    error_message = "The custom outbox role must grant only blob write, with no management actions."
  }

  assert {
    condition = (
      azurerm_role_assignment.outbox_writer.role_definition_id == azurerm_role_definition.outbox_blob_writer.role_definition_resource_id &&
      azurerm_role_assignment.outbox_writer.scope == azurerm_storage_container.outbox.resource_manager_id &&
      azurerm_role_assignment.outbox_writer.scope != azurerm_role_assignment.inbox_reader.scope &&
      azurerm_role_assignment.outbox_writer.principal_id == azurerm_linux_virtual_machine.worker.identity[0].principal_id
    )
    error_message = "Outbox write permissions must be scoped to the outbox container and assigned to the VM identity."
  }
}

run "bastion_prefix_not_in_existing_subnet_fails_closed" {
  command         = plan
  expect_failures = [azurerm_network_security_rule.allow_bastion_ssh]

  variables {
    subscription_id                   = "00000000-0000-0000-0000-000000000000"
    prefix                            = "jstackworker"
    storage_account_name              = "jstackworker123"
    admin_ssh_public_key              = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQC1X4nbgo19q6dDuHlbwqij/RHMADiY4fjNrzQzBVqsUvSi+WkMYEz3QatCW3HQKM6rBu5pZRm/hqG1eP9kis7D56CADvJgvKYpf/T9HpbPPUjuFLMGCT89mZgj73CayNXIKp0zG2hWfHLmu2r3Lb4sBQJWf7ty4uqa3jNfchNINGc7jDTu0h329O7dw8wYylpO0YoO21fePZnjEPRUjvy6fB9RBVFsvVmvzvIabrexoVQD9oOgsCDi13rwzBDs55gWj31Yw8AxaVZs834k7NuI3zhYbws6Nchp77srQ4bo+w705FxzGhWpR8PsMLFeiAHM7SG9ze+fORTZ3jzanSaJ jstack-synthetic-plan-only"
    gallery_image_id                  = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/images/providers/Microsoft.Compute/galleries/approved/images/private-worker/versions/1.0.0"
    workload_address_space            = "10.42.0.0/16"
    workload_vnet_name                = "existing-workload-vnet"
    workload_vnet_resource_group_name = "rg-network"
    bastion_vnet_name                 = "existing-workload-vnet"
    bastion_vnet_resource_group_name  = "rg-network"
    bastion_subnet_name               = "AzureBastionSubnet"
    bastion_source_prefix             = "10.42.0.64/26"
  }
}

run "overlapping_subnet_number_is_rejected" {
  command         = plan
  expect_failures = [azurerm_subnet.workers]

  variables {
    subscription_id                   = "00000000-0000-0000-0000-000000000000"
    prefix                            = "jstackworker"
    storage_account_name              = "jstackworker123"
    admin_ssh_public_key              = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQC1X4nbgo19q6dDuHlbwqij/RHMADiY4fjNrzQzBVqsUvSi+WkMYEz3QatCW3HQKM6rBu5pZRm/hqG1eP9kis7D56CADvJgvKYpf/T9HpbPPUjuFLMGCT89mZgj73CayNXIKp0zG2hWfHLmu2r3Lb4sBQJWf7ty4uqa3jNfchNINGc7jDTu0h329O7dw8wYylpO0YoO21fePZnjEPRUjvy6fB9RBVFsvVmvzvIabrexoVQD9oOgsCDi13rwzBDs55gWj31Yw8AxaVZs834k7NuI3zhYbws6Nchp77srQ4bo+w705FxzGhWpR8PsMLFeiAHM7SG9ze+fORTZ3jzanSaJ jstack-synthetic-plan-only"
    gallery_image_id                  = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/images/providers/Microsoft.Compute/galleries/approved/images/private-worker/versions/1.0.0"
    workload_address_space            = "10.42.0.0/16"
    workload_vnet_name                = "existing-workload-vnet"
    workload_vnet_resource_group_name = "rg-network"
    bastion_vnet_name                 = "existing-workload-vnet"
    bastion_vnet_resource_group_name  = "rg-network"
    bastion_subnet_name               = "AzureBastionSubnet"
    worker_subnet_netnum              = 1
    private_endpoint_subnet_netnum    = 1
  }
}
