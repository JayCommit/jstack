variable "subscription_id" {
  description = "Explicit target subscription GUID. Synthetic values below are not deployment authorization."
  type        = string
  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$", var.subscription_id))
    error_message = "subscription_id must be a GUID."
  }
}

variable "tenant_id" {
  description = "Explicit Entra tenant GUID for the selected environment."
  type        = string
  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$", var.tenant_id))
    error_message = "tenant_id must be a GUID."
  }
}

variable "settings" {
  description = "Stable, non-secret environment interface shared by the non-production and production roots."
  type = object({
    environment                  = string
    location                     = string
    resource_group_name          = string
    name_prefix                  = string
    storage_account_name         = string
    storage_replication_type     = string
    acr_name                     = string
    openai_name                  = string
    log_analytics_workspace_name = string
    log_retention_days           = number
    vnet_address_space           = string
    subnet_cidrs                 = object({ aca = string, private_endpoints = string, support = string })
    hub_vnet_id                  = string
    hub_vnet_name                = string
    hub_resource_group_name      = string
    aca_route_table_id           = string
    support_route_table_id       = string
    private_dns_zones = object({
      acr    = object({ id = string, name = string, resource_group_name = string })
      blob   = object({ id = string, name = string, resource_group_name = string })
      queue  = object({ id = string, name = string, resource_group_name = string })
      openai = object({ id = string, name = string, resource_group_name = string })
    })
    workload_profile = object({ name = string, type = string, minimum_count = number, maximum_count = number })
    model            = object({ deployment_name = string, model_name = string, model_version = string, capacity = number })
    support_vm = object({
      size                   = string
      image_id               = string
      admin_username         = string
      admin_ssh_public_key   = string
      bastion_subnet_cidr    = string
      login_group_object_ids = set(string)
    })
    submitter_principal_id       = string
    image_publisher_principal_id = string
    analyst_group_object_ids     = set(string)
    alert_action_group_id        = string
    monthly_budget_gbp           = number
    budget_start_date            = string
    telemetry_dns_hosts          = set(string)
    queue_growth_alert_threshold = number
    application_stage            = string
    diagnostic_image_digest      = string
    worker_image_digest          = string
    worker_image_repository      = string
    tags                         = map(string)
  })

  validation {
    condition     = var.settings.environment == "nonprod"
    error_message = "The nonprod root accepts only nonprod settings."
  }
  validation {
    condition     = var.settings.location == "uksouth"
    error_message = "This HLD is UK South only; do not deploy another region or add regional fallback."
  }
  validation {
    condition     = contains(["LRS", "ZRS"], var.settings.storage_replication_type)
    error_message = "Only local or zone-redundant storage replication is allowed; cross-region replication is not designed here."
  }
  validation {
    condition     = contains(["foundation", "diagnostic", "application"], var.settings.application_stage)
    error_message = "application_stage must be foundation, diagnostic, or application."
  }
  validation {
    condition     = var.settings.application_stage != "diagnostic" || can(regex("^sha256:[0-9a-f]{64}$", var.settings.diagnostic_image_digest))
    error_message = "Diagnostic stage requires an immutable sha256 image digest."
  }
  validation {
    condition     = var.settings.application_stage != "application" || can(regex("^sha256:[0-9a-f]{64}$", var.settings.worker_image_digest))
    error_message = "Application stage requires an immutable sha256 worker image digest."
  }
  validation {
    condition     = can(regex("^[a-z0-9]{3,24}$", var.settings.storage_account_name)) && can(regex("^[a-z0-9]{5,50}$", var.settings.acr_name))
    error_message = "Storage and ACR names must satisfy Azure's lowercase naming rules."
  }
  validation {
    condition = (
      var.settings.workload_profile.maximum_count >= var.settings.workload_profile.minimum_count &&
      var.settings.workload_profile.maximum_count >= 1 &&
      var.settings.log_retention_days >= 30 && var.settings.log_retention_days <= 365 &&
      var.settings.monthly_budget_gbp > 0 &&
      var.settings.queue_growth_alert_threshold >= 1 &&
      floor(var.settings.queue_growth_alert_threshold) == var.settings.queue_growth_alert_threshold
    )
    error_message = "Profile counts, log retention, and positive monthly budget must be owner-approved bounded values."
  }
  validation {
    condition = (
      can(formatdate("YYYY-MM-DD", var.settings.budget_start_date)) &&
      can(regex("^[0-9]{4}-[0-9]{2}-01T00:00:00Z$", var.settings.budget_start_date)) &&
      length(var.settings.telemetry_dns_hosts) > 0 &&
      alltrue([for host in var.settings.telemetry_dns_hosts : can(regex("^[a-zA-Z0-9.-]+$", host))])
    )
    error_message = "Provide a first-of-month UTC budget date and DNS host names from the approved telemetry path."
  }
  validation {
    condition = (
      var.settings.private_dns_zones.acr.name == "privatelink.azurecr.io" &&
      var.settings.private_dns_zones.blob.name == "privatelink.blob.core.windows.net" &&
      var.settings.private_dns_zones.queue.name == "privatelink.queue.core.windows.net" &&
      var.settings.private_dns_zones.openai.name == "privatelink.openai.azure.com"
    )
    error_message = "Provide the exact owner-approved Azure Private DNS zones for ACR, Blob, Queue, and Azure OpenAI."
  }
}
