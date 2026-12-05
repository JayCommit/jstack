locals {
  tags = merge(var.settings.tags, {
    workload    = "claims-evidence-assist"
    environment = var.settings.environment
    managed_by  = "terraform"
  })
  sub_scope          = "/subscriptions/${var.subscription_id}"
  blob_add           = "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/add/action"
  blob_read          = "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/read"
  blob_delete        = "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/delete"
  queue_read         = "Microsoft.Storage/storageAccounts/queueServices/queues/read"
  queue_msg_read     = "Microsoft.Storage/storageAccounts/queueServices/queues/messages/read"
  queue_msg_add      = "Microsoft.Storage/storageAccounts/queueServices/queues/messages/add/action"
  queue_msg_process  = "Microsoft.Storage/storageAccounts/queueServices/queues/messages/process/action"
  app_enabled        = var.settings.application_stage == "application"
  diagnostic_enabled = var.settings.application_stage == "diagnostic"

  # Custom roles are deliberately exact. No wildcard and no output write/read/delete grant.
  custom_roles = {
    pending_delete = {
      description  = "CEA worker deletes terminal content-free watchdog markers only."
      actions      = []
      data_actions = [local.blob_delete]
    }
    pending_list = {
      description  = "CEA monitor lists content-free pending markers only."
      actions      = []
      data_actions = [local.blob_read]
    }
    input_create = {
      description  = "CEA submitter may create new input blobs only; no read, overwrite, list or delete."
      actions      = []
      data_actions = [local.blob_add]
    }
    blob_read = {
      description  = "CEA may read a specific input blob; no list, write or delete."
      actions      = []
      data_actions = [local.blob_read]
    }
    blob_create = {
      description  = "CEA worker may create a new result blob only; no result read, overwrite, list or delete."
      actions      = []
      data_actions = [local.blob_add]
    }
    blob_analyst_read = {
      description  = "CEA analyst may read a specific result blob; no list, write or delete."
      actions      = []
      data_actions = [local.blob_read]
    }
    queue_send = {
      description  = "CEA submitter may add messages to the work queue only."
      actions      = []
      data_actions = [local.queue_msg_add]
    }
    queue_scale_read = {
      description  = "CEA scaler may read work queue metadata and messages for scale decisions only."
      actions      = [local.queue_read]
      data_actions = [local.queue_msg_read]
    }
    queue_process = {
      description  = "CEA worker may read/process work messages; Update Message is intentionally not granted."
      actions      = [local.queue_read]
      data_actions = [local.queue_msg_read, local.queue_msg_process]
    }
    queue_poison_send = {
      description  = "CEA worker may add poison metadata only."
      actions      = []
      data_actions = [local.queue_msg_add]
    }
    queue_monitor_read = {
      description  = "CEA monitor may read queue properties only; no message data access."
      actions      = [local.queue_read]
      data_actions = []
    }
  }

  assignments = merge(
    {
      image_pull = {
        principal_id   = azurerm_user_assigned_identity.image_pull.principal_id
        principal_type = "ServicePrincipal"
        scope          = azapi_resource.acr.id
        built_in_role  = "/subscriptions/${var.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/7f951dda-4ed3-4680-a7ca-43fe172d538d" # AcrPull
      }
      image_publisher = {
        principal_id   = var.settings.image_publisher_principal_id
        principal_type = "ServicePrincipal"
        scope          = azapi_resource.acr.id
        built_in_role  = "/subscriptions/${var.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/8311e382-0749-4cb8-b61a-304f252e45ec" # AcrPush
      }
    },
    local.app_enabled ? {
      submitter_pending = {
        principal_id   = var.settings.submitter_principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.containers["pending"].id
        role_key       = "input_create"
      }
      worker_pending = {
        principal_id   = azurerm_user_assigned_identity.worker.principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.containers["pending"].id
        role_key       = "pending_delete"
      }
      monitor_pending = {
        principal_id   = azurerm_user_assigned_identity.queue_monitor[0].principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.containers["pending"].id
        role_key       = "pending_list"
      }
      submitter_input = {
        principal_id   = var.settings.submitter_principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.containers["inputs"].id
        role_key       = "input_create"
      }
      submitter_work = {
        principal_id   = var.settings.submitter_principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.queues["work"].id
        role_key       = "queue_send"
      }
      worker_input = {
        principal_id   = azurerm_user_assigned_identity.worker.principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.containers["inputs"].id
        role_key       = "blob_read"
      }
      worker_output = {
        principal_id   = azurerm_user_assigned_identity.worker.principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.containers["results"].id
        role_key       = "blob_create"
      }
      worker_work = {
        principal_id   = azurerm_user_assigned_identity.worker.principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.queues["work"].id
        role_key       = "queue_process"
      }
      worker_poison = {
        principal_id   = azurerm_user_assigned_identity.worker.principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.queues["poison"].id
        role_key       = "queue_poison_send"
      }
      scaler_work = {
        principal_id   = azurerm_user_assigned_identity.scaler.principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.queues["work"].id
        role_key       = "queue_scale_read"
      }
      monitor_work = {
        principal_id   = azurerm_user_assigned_identity.queue_monitor[0].principal_id
        principal_type = "ServicePrincipal"
        scope          = module.storage.queues["work"].id
        role_key       = "queue_monitor_read"
      }
    } : {},
    local.diagnostic_enabled ? {
      diagnostic_openai = {
        principal_id   = azurerm_user_assigned_identity.diagnostic[0].principal_id
        principal_type = "ServicePrincipal"
        scope          = azurerm_cognitive_account.openai.id
        built_in_role  = "/subscriptions/${var.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/5e0bd9bd-7b93-4f28-af87-19fc36ad61bd" # Cognitive Services OpenAI User
      }
    } : {},
    local.app_enabled ? {
      worker_openai = {
        principal_id   = azurerm_user_assigned_identity.worker.principal_id
        principal_type = "ServicePrincipal"
        scope          = azurerm_cognitive_account.openai.id
        built_in_role  = "/subscriptions/${var.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/5e0bd9bd-7b93-4f28-af87-19fc36ad61bd" # Cognitive Services OpenAI User
      }
    } : {},
    local.app_enabled ? {
      for id in var.settings.analyst_group_object_ids : "analyst_${id}" => {
        principal_id   = id
        principal_type = "Group"
        scope          = module.storage.containers["results"].id
        role_key       = "blob_analyst_read"
      }
    } : {}
  )
}

resource "azurerm_resource_group" "workload" {
  name     = var.settings.resource_group_name
  location = var.settings.location
  tags     = local.tags
}

# HLD network boundary: new spoke owned here; hub, firewall, Bastion, routes, and DNS zones remain owner inputs.
resource "azurerm_virtual_network" "spoke" {
  name                = "${var.settings.name_prefix}-vnet"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  address_space       = [var.settings.vnet_address_space]
  tags                = local.tags
}

resource "azurerm_subnet" "aca" {
  name                 = "snet-aca-workload"
  resource_group_name  = azurerm_resource_group.workload.name
  virtual_network_name = azurerm_virtual_network.spoke.name
  address_prefixes     = [var.settings.subnet_cidrs.aca]
  delegation {
    name = "Microsoft.App.environments"
    service_delegation {
      name    = "Microsoft.App/environments"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "private_endpoints" {
  name                              = "snet-private-endpoints"
  resource_group_name               = azurerm_resource_group.workload.name
  virtual_network_name              = azurerm_virtual_network.spoke.name
  address_prefixes                  = [var.settings.subnet_cidrs.private_endpoints]
  private_endpoint_network_policies = "Disabled"
}

resource "azurerm_subnet" "support" {
  name                 = "snet-support"
  resource_group_name  = azurerm_resource_group.workload.name
  virtual_network_name = azurerm_virtual_network.spoke.name
  address_prefixes     = [var.settings.subnet_cidrs.support]
}

resource "azurerm_virtual_network_peering" "spoke_to_hub" {
  name                         = "${var.settings.name_prefix}-to-platform-hub"
  resource_group_name          = azurerm_resource_group.workload.name
  virtual_network_name         = azurerm_virtual_network.spoke.name
  remote_virtual_network_id    = var.settings.hub_vnet_id
  allow_virtual_network_access = true
  allow_forwarded_traffic      = true
  allow_gateway_transit        = false
  use_remote_gateways          = false
}

resource "azurerm_subnet_route_table_association" "aca" {
  subnet_id      = azurerm_subnet.aca.id
  route_table_id = var.settings.aca_route_table_id
}

resource "azurerm_subnet_route_table_association" "support" {
  subnet_id      = azurerm_subnet.support.id
  route_table_id = var.settings.support_route_table_id
}

# The platform supplies and owns these zones. AzAPI lets the explicitly authorized link be
# created in the zone's owning subscription without creating or mutating the zone itself.
resource "azapi_resource" "private_dns_link" {
  for_each  = var.settings.private_dns_zones
  type      = "Microsoft.Network/privateDnsZones/virtualNetworkLinks@2024-06-01"
  name      = "${var.settings.name_prefix}-${each.key}-spoke-link"
  parent_id = each.value.id
  location  = "global"
  body = {
    properties = {
      registrationEnabled = false
      resolutionPolicy    = "Default"
      virtualNetwork      = { id = azurerm_virtual_network.spoke.id }
    }
  }
  tags = local.tags
}

resource "azurerm_log_analytics_workspace" "ops" {
  name                = var.settings.log_analytics_workspace_name
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  sku                 = "PerGB2018"
  retention_in_days   = var.settings.log_retention_days
  tags                = local.tags
}

resource "azurerm_container_app_environment" "jobs" {
  name                           = "${var.settings.name_prefix}-aca-env"
  location                       = azurerm_resource_group.workload.location
  resource_group_name            = azurerm_resource_group.workload.name
  infrastructure_subnet_id       = azurerm_subnet.aca.id
  internal_load_balancer_enabled = true
  public_network_access          = "Disabled"
  logs_destination               = "log-analytics"
  log_analytics_workspace_id     = azurerm_log_analytics_workspace.ops.id
  workload_profile {
    name                  = var.settings.workload_profile.name
    workload_profile_type = var.settings.workload_profile.type
    minimum_count         = var.settings.workload_profile.minimum_count
    maximum_count         = var.settings.workload_profile.maximum_count
  }
  tags       = local.tags
  depends_on = [azurerm_subnet_route_table_association.aca, azurerm_virtual_network_peering.spoke_to_hub]
}

# AVM v0.11.0 was inspected at its exact published tag. Its root and child modules
# require only approved providers: Azure/azapi (~>2.12), hashicorp/time (~>0.13)
# in table_service, and hashicorp/random (~>3.6) in the pinned avm-utl-interfaces
# role-assignment utility. This stack does not enable tables; all are allowlisted.
# Shared keys stay off. The ARM/AzAPI path creates queues without account keys.
module "storage" {
  source  = "Azure/avm-res-storage-storageaccount/azurerm"
  version = "0.11.0"

  name                             = var.settings.storage_account_name
  parent_id                        = azurerm_resource_group.workload.id
  location                         = azurerm_resource_group.workload.location
  enable_telemetry                 = false
  account_kind                     = "StorageV2"
  account_sku_name                 = "Standard_${var.settings.storage_replication_type}"
  shared_access_key_enabled        = false
  default_to_oauth_authentication  = true
  public_network_access_enabled    = false
  https_traffic_only_enabled       = true
  min_tls_version                  = "TLS1_2"
  allow_nested_items_to_be_public  = false
  cross_tenant_replication_enabled = false
  network_rules = {
    default_action = "Deny"
    bypass         = ["None"]
  }
  # Versioning helps recover from accidental overwrite/deletion. No lifecycle
  # expiry or legal retention period is configured until Records Management approves it.
  blob_properties = { versioning_enabled = true }
  containers = {
    inputs  = { name = "inputs", public_access = "None" }
    results = { name = "results", public_access = "None" }
    pending = { name = "pending", public_access = "None" }
  }
  queues = {
    work   = { name = "work" }
    poison = { name = "poison" }
  }
  private_endpoints = {
    blob = {
      name                          = "${var.settings.name_prefix}-storage-blob-pe"
      subnet_resource_id            = azurerm_subnet.private_endpoints.id
      subresource_name              = "blob"
      private_dns_zone_resource_ids = [var.settings.private_dns_zones.blob.id]
      tags                          = local.tags
    }
    queue = {
      name                          = "${var.settings.name_prefix}-storage-queue-pe"
      subnet_resource_id            = azurerm_subnet.private_endpoints.id
      subresource_name              = "queue"
      private_dns_zone_resource_ids = [var.settings.private_dns_zones.queue.id]
      tags                          = local.tags
    }
  }
  tags       = local.tags
  depends_on = [azapi_resource.private_dns_link]
}

resource "azurerm_user_assigned_identity" "worker" {
  name                = "${var.settings.name_prefix}-worker-mi"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  tags                = local.tags
}
resource "azurerm_user_assigned_identity" "scaler" {
  name                = "${var.settings.name_prefix}-scaler-mi"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  tags                = local.tags
}
resource "azurerm_user_assigned_identity" "image_pull" {
  name                = "${var.settings.name_prefix}-image-pull-mi"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  tags                = local.tags
}
resource "azurerm_user_assigned_identity" "diagnostic" {
  count               = local.diagnostic_enabled ? 1 : 0
  name                = "${var.settings.name_prefix}-diagnostic-mi"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  tags                = local.tags
}
resource "azurerm_user_assigned_identity" "queue_monitor" {
  count               = local.app_enabled ? 1 : 0
  name                = "${var.settings.name_prefix}-queue-monitor-mi"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  tags                = local.tags
}

# ACR AVM v0.8.0 requires AzureRM >= 4.81 and azure/modtm. This evaluated
# graph is pinned to AzureRM 4.72.0 and an explicit provider allowlist.
# The stable registry ARM schema exposes both settings missing from that
# AzureRM schema: ARM-token authentication and explicit legacy RBAC mode.
resource "azapi_resource" "acr" {
  type      = "Microsoft.ContainerRegistry/registries@2025-11-01"
  name      = var.settings.acr_name
  parent_id = azurerm_resource_group.workload.id
  location  = azurerm_resource_group.workload.location
  body = {
    sku = { name = "Premium" }
    properties = {
      adminUserEnabled         = false
      anonymousPullEnabled     = false
      publicNetworkAccess      = "Disabled"
      networkRuleBypassOptions = "None"
      roleAssignmentMode       = "LegacyRegistryPermissions"
      networkRuleSet           = { defaultAction = "Deny" }
      policies = {
        azureADAuthenticationAsArmPolicy = { status = "enabled" }
      }
    }
  }
  response_export_values = ["properties.loginServer"]
  tags                   = local.tags
}

resource "azurerm_cognitive_account" "openai" {
  name                          = var.settings.openai_name
  resource_group_name           = azurerm_resource_group.workload.name
  location                      = azurerm_resource_group.workload.location
  kind                          = "OpenAI"
  sku_name                      = "S0"
  custom_subdomain_name         = var.settings.openai_name
  public_network_access_enabled = false
  local_auth_enabled            = false
  tags                          = local.tags
}

resource "azurerm_cognitive_deployment" "approved" {
  name                 = var.settings.model.deployment_name
  cognitive_account_id = azurerm_cognitive_account.openai.id
  model {
    format  = "OpenAI"
    name    = var.settings.model.model_name
    version = var.settings.model.model_version
  }
  sku {
    name     = "Standard"
    capacity = var.settings.model.capacity
  }
  version_upgrade_option = "NoAutoUpgrade"
}

resource "azurerm_private_endpoint" "acr" {
  name                = "${var.settings.name_prefix}-acr-pe"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  subnet_id           = azurerm_subnet.private_endpoints.id
  private_service_connection {
    name                           = "${var.settings.name_prefix}-acr-connection"
    private_connection_resource_id = azapi_resource.acr.id
    subresource_names              = ["registry"]
    is_manual_connection           = false
  }
  private_dns_zone_group {
    name                 = "private-dns"
    private_dns_zone_ids = [var.settings.private_dns_zones.acr.id]
  }
  depends_on = [azapi_resource.private_dns_link]
  tags       = local.tags
}
resource "azurerm_private_endpoint" "openai" {
  name                = "${var.settings.name_prefix}-openai-pe"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  subnet_id           = azurerm_subnet.private_endpoints.id
  private_service_connection {
    name                           = "${var.settings.name_prefix}-openai-connection"
    private_connection_resource_id = azurerm_cognitive_account.openai.id
    subresource_names              = ["account"]
    is_manual_connection           = false
  }
  private_dns_zone_group {
    name                 = "private-dns"
    private_dns_zone_ids = [var.settings.private_dns_zones.openai.id]
  }
  depends_on = [azapi_resource.private_dns_link]
  tags       = local.tags
}

# Support VM is isolated from workload data. Existing Bastion reaches TCP/22 only from its subnet.
resource "azurerm_network_security_group" "support" {
  name                = "${var.settings.name_prefix}-support-nsg"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  security_rule {
    name                       = "Allow-SSH-from-Existing-Bastion"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "22"
    source_address_prefix      = var.settings.support_vm.bastion_subnet_cidr
    destination_address_prefix = "*"
  }
  # Override Azure's default AllowVnetInBound rule, including peered VNets.
  security_rule {
    name                       = "Deny-Other-Inbound"
    priority                   = 110
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = "*"
    destination_address_prefix = "*"
  }
  tags = local.tags
}
resource "azurerm_subnet_network_security_group_association" "support" {
  subnet_id                 = azurerm_subnet.support.id
  network_security_group_id = azurerm_network_security_group.support.id
}
resource "azurerm_network_interface" "support" {
  name                = "${var.settings.name_prefix}-support-nic"
  location            = azurerm_resource_group.workload.location
  resource_group_name = azurerm_resource_group.workload.name
  ip_configuration {
    name                          = "private"
    subnet_id                     = azurerm_subnet.support.id
    private_ip_address_allocation = "Dynamic"
  }
  tags = local.tags
}
resource "azurerm_linux_virtual_machine" "support" {
  name                            = "${var.settings.name_prefix}-support-vm"
  location                        = azurerm_resource_group.workload.location
  resource_group_name             = azurerm_resource_group.workload.name
  size                            = var.settings.support_vm.size
  admin_username                  = var.settings.support_vm.admin_username
  network_interface_ids           = [azurerm_network_interface.support.id]
  source_image_id                 = var.settings.support_vm.image_id
  disable_password_authentication = true
  encryption_at_host_enabled      = true
  secure_boot_enabled             = true
  vtpm_enabled                    = true
  identity { type = "SystemAssigned" } # Required by Entra SSH; receives no data role.
  admin_ssh_key {
    username   = var.settings.support_vm.admin_username
    public_key = var.settings.support_vm.admin_ssh_public_key
  }
  os_disk {
    name                 = "${var.settings.name_prefix}-support-os"
    caching              = "ReadWrite"
    storage_account_type = "Standard_LRS"
  }
  tags = local.tags
}
resource "azurerm_virtual_machine_extension" "entra_ssh" {
  name                       = "AADSSHLoginForLinux"
  virtual_machine_id         = azurerm_linux_virtual_machine.support.id
  publisher                  = "Microsoft.Azure.ActiveDirectory"
  type                       = "AADSSHLoginForLinux"
  type_handler_version       = "1.0"
  auto_upgrade_minor_version = true
  automatic_upgrade_enabled  = true
  settings                   = jsonencode({})
  tags                       = local.tags
}

locals {
  custom_role_assignments = {
    for name, grant in local.assignments : name => grant
    if try(grant.role_key, null) != null
  }
  built_in_role_assignments = {
    for name, grant in local.assignments : name => grant
    if try(grant.built_in_role, null) != null
  }
  custom_role_specs_by_key = {
    for name, spec in local.custom_roles : name => spec
  }
}

resource "azurerm_role_definition" "data" {
  for_each    = local.custom_roles
  name        = "${var.settings.name_prefix}-${each.key}"
  scope       = local.sub_scope
  description = each.value.description
  permissions {
    actions          = each.value.actions
    not_actions      = []
    data_actions     = each.value.data_actions
    not_data_actions = []
  }
  assignable_scopes = [local.sub_scope]
}

resource "azurerm_role_assignment" "custom_data" {
  for_each                         = local.custom_role_assignments
  scope                            = each.value.scope
  role_definition_id               = azurerm_role_definition.data[each.value.role_key].role_definition_resource_id
  principal_id                     = each.value.principal_id
  principal_type                   = each.value.principal_type
  skip_service_principal_aad_check = each.value.principal_type == "ServicePrincipal"

  # Blob List is a suboperation of blobs/read, not a separate data action.
  condition_version = contains(["blob_read", "blob_analyst_read", "pending_list"], each.value.role_key) ? "2.0" : null
  condition = (
    each.value.role_key == "pending_list"
    ? "(ActionMatches{'Microsoft.Storage/storageAccounts/blobServices/containers/blobs/read'} AND SubOperationMatches{'Blob.List'})"
    : contains(["blob_read", "blob_analyst_read"], each.value.role_key)
    ? "!(ActionMatches{'Microsoft.Storage/storageAccounts/blobServices/containers/blobs/read'} AND SubOperationMatches{'Blob.List'})"
    : null
  )
}

resource "azurerm_role_assignment" "built_in" {
  for_each                         = local.built_in_role_assignments
  scope                            = each.value.scope
  role_definition_id               = each.value.built_in_role
  principal_id                     = each.value.principal_id
  principal_type                   = each.value.principal_type
  skip_service_principal_aad_check = each.value.principal_type == "ServicePrincipal"
}

resource "azurerm_role_assignment" "support_login" {
  for_each           = var.settings.support_vm.login_group_object_ids
  scope              = azurerm_linux_virtual_machine.support.id
  role_definition_id = "/subscriptions/${var.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/fb879df8-f326-4884-b1cf-06f3ad86be52" # Virtual Machine User Login
  principal_id       = each.value
  principal_type     = "Group"
}

resource "azurerm_monitor_scheduled_query_rules_alert_v2" "worker_events" {
  name                = "${var.settings.name_prefix}-worker-critical-events"
  resource_group_name = azurerm_resource_group.workload.name
  location            = azurerm_resource_group.workload.location
  description         = "Signals a queue age/SLO breach, poison transfer, model/worker failure, or staged private-path probe failure. No evidence content is queried."
  enabled             = true
  # The console table is created by first log ingestion; prove query behavior in the authorized smoke test.
  skip_query_validation = true
  # Azure 1-minute log rules require table data before creation. Keep bootstrap independent of first ingestion.
  evaluation_frequency = "PT5M"
  window_duration      = "PT5M"
  scopes               = [azurerm_log_analytics_workspace.ops.id]
  severity             = 2
  criteria {
    query                   = <<-KQL
      ContainerAppConsoleLogs_CL
      | where TimeGenerated > ago(5m)
      | extend evt = parse_json(Log_s)
      | where tostring(evt.event) in ("message_age_over_300", "poison_transferred", "poison_transfer_failed", "retry_deferred", "worker_failure", "pending_evidence_unknown", "pending_cleanup_failed", "queue_ack_failed", "poison_ack_failed")
    KQL
    time_aggregation_method = "Count"
    threshold               = 0
    operator                = "GreaterThan"
    failing_periods {
      minimum_failing_periods_to_trigger_alert = 1
      number_of_evaluation_periods             = 1
    }
  }
  action { action_groups = [var.settings.alert_action_group_id] }
  tags = local.tags
}

# Missing monitor evidence must alert even when no worker runs and the queue is empty.
resource "azurerm_monitor_scheduled_query_rules_alert_v2" "pending_monitor_missing" {
  count                 = local.app_enabled ? 1 : 0
  name                  = "${var.settings.name_prefix}-pending-monitor-missing"
  resource_group_name   = azurerm_resource_group.workload.name
  location              = azurerm_resource_group.workload.location
  description           = "No complete pending-work observation in five minutes; investigate observer or ingestion failure."
  enabled               = true
  skip_query_validation = true
  # Azure 1-minute log rules require table data before creation. Keep bootstrap independent of first ingestion.
  evaluation_frequency = "PT5M"
  window_duration      = "PT5M"
  scopes               = [azurerm_log_analytics_workspace.ops.id]
  severity             = 2
  criteria {
    query                   = <<-KQL
      ContainerAppConsoleLogs_CL
      | where TimeGenerated > ago(5m)
      | extend evt = parse_json(Log_s)
      | where tostring(evt.event) == "queue_observed"
      | summarize beats = count()
      | where beats == 0
    KQL
    time_aggregation_method = "Count"
    threshold               = 0
    operator                = "GreaterThan"
    failing_periods {
      minimum_failing_periods_to_trigger_alert = 1
      number_of_evaluation_periods             = 1
    }
  }
  action { action_groups = [var.settings.alert_action_group_id] }
  tags = local.tags
}

resource "azurerm_monitor_scheduled_query_rules_alert_v2" "queue_growth" {
  name                = "${var.settings.name_prefix}-queue-growth"
  resource_group_name = azurerm_resource_group.workload.name
  location            = azurerm_resource_group.workload.location
  description         = "Alerts when the private queue observer reports work depth at or above the approved threshold."
  enabled             = true
  # The console table is created by first log ingestion; prove query behavior in the authorized smoke test.
  skip_query_validation = true
  evaluation_frequency  = "PT5M"
  window_duration       = "PT5M"
  scopes                = [azurerm_log_analytics_workspace.ops.id]
  severity              = 2
  criteria {
    query                   = <<-KQL
      ContainerAppConsoleLogs_CL
      | where TimeGenerated > ago(5m)
      | extend evt = parse_json(Log_s)
      | where tostring(evt.event) == "queue_observed"
      | extend depth = tolong(evt.queue_depth)
      | where depth >= ${var.settings.queue_growth_alert_threshold}
    KQL
    time_aggregation_method = "Count"
    threshold               = 0
    operator                = "GreaterThan"
    failing_periods {
      minimum_failing_periods_to_trigger_alert = 1
      number_of_evaluation_periods             = 1
    }
  }
  action { action_groups = [var.settings.alert_action_group_id] }
  tags = local.tags
}

# Jobs are created by explicit stage only after image digests are published. A manual
# synthetic diagnostic stage runs through the private environment, pulls a digest-pinned
# image, resolves private endpoints, acquires a scoped model token and makes a static probe.
resource "azapi_resource" "diagnostic_job" {
  count     = local.diagnostic_enabled ? 1 : 0
  type      = "Microsoft.App/jobs@2025-07-01"
  name      = "${var.settings.name_prefix}-private-path-diagnostic"
  parent_id = azurerm_resource_group.workload.id
  location  = azurerm_resource_group.workload.location
  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.diagnostic[0].id, azurerm_user_assigned_identity.image_pull.id]
  }
  body = {
    properties = {
      environmentId       = azurerm_container_app_environment.jobs.id
      workloadProfileName = var.settings.workload_profile.name
      configuration = {
        triggerType         = "Manual"
        replicaTimeout      = 600
        replicaRetryLimit   = 0
        manualTriggerConfig = { parallelism = 1, replicaCompletionCount = 1 }
        registries          = [{ server = azapi_resource.acr.output.properties.loginServer, identity = azurerm_user_assigned_identity.image_pull.id }]
        identitySettings = [
          { identity = azurerm_user_assigned_identity.diagnostic[0].id, lifecycle = "Main" },
          { identity = azurerm_user_assigned_identity.image_pull.id, lifecycle = "None" },
        ]
      }
      template = {
        containers = [{
          name      = "diagnostic"
          image     = "${azapi_resource.acr.output.properties.loginServer}/${var.settings.worker_image_repository}@${var.settings.diagnostic_image_digest}"
          resources = { cpu = 0.5, memory = "1Gi" }
          env = [
            { name = "RUN_MODE", value = "diagnostic" },
            { name = "DIAGNOSTIC_IDENTITY_CLIENT_ID", value = azurerm_user_assigned_identity.diagnostic[0].client_id },
            { name = "BLOB_HOST", value = module.storage.fqdn.blob },
            { name = "QUEUE_HOST", value = module.storage.fqdn.queue },
            { name = "ACR_LOGIN_SERVER", value = azapi_resource.acr.output.properties.loginServer },
            { name = "AZURE_OPENAI_ENDPOINT", value = azurerm_cognitive_account.openai.endpoint },
            { name = "AZURE_OPENAI_DEPLOYMENT", value = azurerm_cognitive_deployment.approved.name },
            { name = "PRIVATE_ENDPOINT_SUBNET_CIDR", value = var.settings.subnet_cidrs.private_endpoints },
            { name = "TELEMETRY_HOSTS", value = join(",", sort(tolist(var.settings.telemetry_dns_hosts))) },
          ]
        }]
      }
    }
  }
  tags = local.tags
  depends_on = [
    azurerm_private_endpoint.acr,
    azurerm_private_endpoint.openai,
    azurerm_role_assignment.built_in,
    azurerm_role_assignment.custom_data,
  ]
}

resource "azapi_resource" "worker_job" {
  count     = local.app_enabled ? 1 : 0
  type      = "Microsoft.App/jobs@2025-07-01"
  name      = "${var.settings.name_prefix}-evidence-worker"
  parent_id = azurerm_resource_group.workload.id
  location  = azurerm_resource_group.workload.location
  identity {
    type = "UserAssigned"
    identity_ids = [
      azurerm_user_assigned_identity.worker.id,
      azurerm_user_assigned_identity.scaler.id,
      azurerm_user_assigned_identity.image_pull.id,
    ]
  }
  body = {
    properties = {
      environmentId       = azurerm_container_app_environment.jobs.id
      workloadProfileName = var.settings.workload_profile.name
      configuration = {
        triggerType       = "Event"
        replicaTimeout    = 600
        replicaRetryLimit = 0
        eventTriggerConfig = {
          parallelism            = 1
          replicaCompletionCount = 1
          scale = {
            pollingInterval = 30
            minExecutions   = 0
            maxExecutions   = 20
            rules = [{
              name     = "work-queue"
              type     = "azure-queue"
              identity = azurerm_user_assigned_identity.scaler.id
              metadata = {
                accountName = var.settings.storage_account_name
                queueName   = "work"
                queueLength = "1"
              }
            }]
          }
        }
        registries = [{ server = azapi_resource.acr.output.properties.loginServer, identity = azurerm_user_assigned_identity.image_pull.id }]
        identitySettings = [
          { identity = azurerm_user_assigned_identity.worker.id, lifecycle = "Main" },
          { identity = azurerm_user_assigned_identity.scaler.id, lifecycle = "None" },
          { identity = azurerm_user_assigned_identity.image_pull.id, lifecycle = "None" },
        ]
      }
      template = {
        containers = [{
          name      = "worker"
          image     = "${azapi_resource.acr.output.properties.loginServer}/${var.settings.worker_image_repository}@${var.settings.worker_image_digest}"
          resources = { cpu = 1, memory = "2Gi" }
          env = [
            { name = "RUN_MODE", value = "worker" },
            { name = "WORKER_IDENTITY_CLIENT_ID", value = azurerm_user_assigned_identity.worker.client_id },
            { name = "BLOB_ENDPOINT", value = "https://${module.storage.fqdn.blob}/" },
            { name = "QUEUE_ENDPOINT", value = "https://${module.storage.fqdn.queue}/" },
            { name = "INPUT_CONTAINER", value = "inputs" },
            { name = "OUTPUT_CONTAINER", value = "results" },
            { name = "PENDING_CONTAINER", value = "pending" },
            { name = "WORK_QUEUE_NAME", value = "work" },
            { name = "POISON_QUEUE_NAME", value = "poison" },
            { name = "AZURE_OPENAI_ENDPOINT", value = azurerm_cognitive_account.openai.endpoint },
            { name = "AZURE_OPENAI_DEPLOYMENT", value = azurerm_cognitive_deployment.approved.name },
          ]
        }]
      }
    }
  }
  tags = local.tags
  depends_on = [
    azurerm_private_endpoint.acr,
    azurerm_private_endpoint.openai,
    azurerm_role_assignment.built_in,
    azurerm_role_assignment.custom_data,
  ]
}

resource "azapi_resource" "queue_monitor_job" {
  count     = local.app_enabled ? 1 : 0
  type      = "Microsoft.App/jobs@2025-07-01"
  name      = "${var.settings.name_prefix}-queue-monitor"
  parent_id = azurerm_resource_group.workload.id
  location  = azurerm_resource_group.workload.location
  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.queue_monitor[0].id, azurerm_user_assigned_identity.image_pull.id]
  }
  body = {
    properties = {
      environmentId       = azurerm_container_app_environment.jobs.id
      workloadProfileName = var.settings.workload_profile.name
      configuration = {
        triggerType       = "Schedule"
        replicaTimeout    = 120
        replicaRetryLimit = 0
        scheduleTriggerConfig = {
          cronExpression         = "* * * * *"
          parallelism            = 1
          replicaCompletionCount = 1
        }
        registries = [{ server = azapi_resource.acr.output.properties.loginServer, identity = azurerm_user_assigned_identity.image_pull.id }]
        identitySettings = [
          { identity = azurerm_user_assigned_identity.queue_monitor[0].id, lifecycle = "Main" },
          { identity = azurerm_user_assigned_identity.image_pull.id, lifecycle = "None" },
        ]
      }
      template = {
        containers = [{
          name      = "monitor"
          image     = "${azapi_resource.acr.output.properties.loginServer}/${var.settings.worker_image_repository}@${var.settings.worker_image_digest}"
          resources = { cpu = 0.25, memory = "0.5Gi" }
          env = [
            { name = "RUN_MODE", value = "monitor" },
            { name = "QUEUE_MONITOR_IDENTITY_CLIENT_ID", value = azurerm_user_assigned_identity.queue_monitor[0].client_id },
            { name = "BLOB_ENDPOINT", value = "https://${module.storage.fqdn.blob}/" },
            { name = "PENDING_CONTAINER", value = "pending" },
            { name = "QUEUE_ENDPOINT", value = "https://${module.storage.fqdn.queue}/" },
            { name = "WORK_QUEUE_NAME", value = "work" },
          ]
        }]
      }
    }
  }
  tags = local.tags
  depends_on = [
    azurerm_private_endpoint.acr,
    azurerm_role_assignment.built_in,
    azurerm_role_assignment.custom_data,
  ]
}

resource "azurerm_consumption_budget_resource_group" "monthly" {
  name              = "${var.settings.name_prefix}-monthly-budget"
  resource_group_id = azurerm_resource_group.workload.id
  amount            = var.settings.monthly_budget_gbp
  time_grain        = "Monthly"
  time_period { start_date = var.settings.budget_start_date }
  notification {
    enabled        = true
    threshold      = 80
    operator       = "GreaterThan"
    contact_groups = [var.settings.alert_action_group_id]
  }
  notification {
    enabled        = true
    threshold      = 100
    operator       = "GreaterThan"
    contact_groups = [var.settings.alert_action_group_id]
  }
}

output "deployment_stage" { value = var.settings.application_stage }
output "resource_group_id" { value = azurerm_resource_group.workload.id }
output "spoke_vnet_id" { value = azurerm_virtual_network.spoke.id }
output "aca_subnet_id" { value = azurerm_subnet.aca.id }
output "private_endpoint_subnet_id" { value = azurerm_subnet.private_endpoints.id }
output "support_vm_id" { value = azurerm_linux_virtual_machine.support.id }
output "storage_account_id" { value = module.storage.resource_id }
output "storage_blob_endpoint" { value = "https://${module.storage.fqdn.blob}/" }
output "storage_queue_endpoint" { value = "https://${module.storage.fqdn.queue}/" }
output "acr_id" { value = azapi_resource.acr.id }
output "acr_login_server" { value = azapi_resource.acr.output.properties.loginServer }
output "openai_endpoint" { value = azurerm_cognitive_account.openai.endpoint }
output "openai_deployment_name" { value = azurerm_cognitive_deployment.approved.name }
output "diagnostic_job_id" { value = local.diagnostic_enabled ? azapi_resource.diagnostic_job[0].id : null }
output "worker_job_id" { value = local.app_enabled ? azapi_resource.worker_job[0].id : null }
output "queue_monitor_job_id" { value = local.app_enabled ? azapi_resource.queue_monitor_job[0].id : null }
