variable "subscription_id" {
  description = "Target subscription ID. Use only the documented synthetic placeholder in mocked tests."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group already approved for this storage bootstrap."
  type        = string
  default     = "rg-app-storage"
}

variable "location" {
  description = "Azure region for the storage account and private endpoints."
  type        = string
  default     = "uksouth"
}

variable "storage_account_name" {
  description = "Globally unique, lowercase Azure Storage Account name (3-24 letters or digits)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]{3,24}$", var.storage_account_name))
    error_message = "storage_account_name must be 3-24 lowercase letters or digits."
  }
}

variable "queue_name" {
  description = "Queue name; Azure accepts 3-63 lowercase letters, digits, and single internal hyphens."
  type        = string
  default     = "work-items"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.queue_name)) && !strcontains(var.queue_name, "--")
    error_message = "queue_name must be 3-63 lowercase letters/digits with no leading, trailing, or doubled hyphen."
  }
}

variable "blob_container_name" {
  description = "Private Blob container name; lower-case and within Azure's container naming limits."
  type        = string
  default     = "task-output"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.blob_container_name)) && !strcontains(var.blob_container_name, "--")
    error_message = "blob_container_name must be 3-63 lowercase letters/digits with optional internal hyphens."
  }
}

variable "virtual_network_id" {
  description = "Full ARM ID of the existing VNet where application and PE subnets are hosted."
  type        = string
}

variable "app_subnet_id" {
  description = "Full ARM ID of the existing workload subnet. This output contract is for the application module; it is not a Private Endpoint subnet."
  type        = string
}

variable "private_endpoint_subnet_id" {
  description = "Full ARM ID of the dedicated existing Private Endpoint subnet. Only this value is attached to storage Private Endpoints."
  type        = string
}

variable "queue_processor_principal_id" {
  description = "Object ID of the existing worker managed identity allowed to peek, receive, and delete messages in this queue (not administer the queue)."
  type        = string
}

variable "blob_reader_principal_id" {
  description = "Object ID of the existing application managed identity allowed to read the private output container."
  type        = string
}

locals {
  app_subnet_parent_id = split("/subnets/", lower(var.app_subnet_id))[0]
  pe_subnet_parent_id  = split("/subnets/", lower(var.private_endpoint_subnet_id))[0]

  queue_message_processor_role_id = "/subscriptions/${var.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/8a0f0c08-91a1-4084-bc3d-661d67233fed"
  blob_data_reader_role_id        = "/subscriptions/${var.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/2a2b9908-6ea1-4ae2-8e65-a410df84e7d1"
}
