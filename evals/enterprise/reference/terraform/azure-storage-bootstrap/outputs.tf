output "application_subnet_id" {
  description = "Pass this existing workload subnet to the application module; Private Endpoints use private_endpoint_subnet_id instead."
  value       = var.app_subnet_id
}

output "queue_arm_id" {
  description = "ARM resource ID for the provisioned queue."
  value       = azapi_resource.queue.id
}

output "blob_container_arm_id" {
  description = "ARM resource ID for the private blob container."
  value       = azapi_resource.blob_container.id
}
