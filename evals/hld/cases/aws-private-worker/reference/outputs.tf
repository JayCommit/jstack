output "worker_instance_ids" {
  description = "Synthetic plan output only; no instance is created by this case."
  value       = { for az, instance in aws_instance.worker : az => instance.id }
}

output "worker_bucket_arn" {
  description = "Dedicated artifact bucket ARN."
  value       = aws_s3_bucket.worker.arn
}
