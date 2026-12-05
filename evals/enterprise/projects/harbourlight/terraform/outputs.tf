output "bucket_name" {
  description = "Synthetic-only versioned object bucket."
  value       = aws_s3_bucket.data.bucket
}

output "work_queue_url" {
  description = "Publisher queue endpoint; publisher receives no queue read permission."
  value       = aws_sqs_queue.work.url
}

output "dead_letter_queue_arn" {
  description = "DLQ ARN; use only with the external governed recovery role."
  value       = aws_sqs_queue.dlq.arn
}

output "ecr_repository_url" {
  description = "Immutable-tag worker repository; approved CI publishes here from outside the runtime VPC."
  value       = aws_ecr_repository.worker.repository_url
}

output "worker_service_name" {
  description = "Null until phase 2 deploy_worker=true."
  value       = var.deploy_worker ? aws_ecs_service.worker[0].name : null
}

output "support_probe_instance_id" {
  description = "Private probe; SSM session path still requires a verified live test."
  value       = aws_instance.probe.id
}

output "s3_vpc_endpoint_id" {
  description = "Workload-owned or supplied shared S3 endpoint used by the bucket's explicit source-endpoint deny."
  value       = local.s3_endpoint_id
}
