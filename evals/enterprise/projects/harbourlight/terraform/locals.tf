locals {
  common_tags = {
    Project     = "harbourlight-quality"
    Environment = "staging"
    ManagedBy   = "terraform"
    DataClass   = "synthetic-metrics-only"
  }

  queue_name       = "${var.name_prefix}-work"
  dlq_name         = "${var.name_prefix}-dlq"
  log_group_name   = "/harbourlight/${var.name_prefix}/worker"
  repository_name  = "${var.name_prefix}-worker"
  worker_sg_name   = "${var.name_prefix}-worker"
  probe_sg_name    = "${var.name_prefix}-probe"
  endpoint_sg_name = "${var.name_prefix}-endpoints"

  all_endpoint_services = {
    "ecr.api"         = { service = "com.amazonaws.${var.aws_region}.ecr.api", type = "Interface" }
    "ecr.dkr"         = { service = "com.amazonaws.${var.aws_region}.ecr.dkr", type = "Interface" }
    "sqs"             = { service = "com.amazonaws.${var.aws_region}.sqs", type = "Interface" }
    "logs"            = { service = "com.amazonaws.${var.aws_region}.logs", type = "Interface" }
    "bedrock-runtime" = { service = "com.amazonaws.${var.aws_region}.bedrock-runtime", type = "Interface" }
    "ssm"             = { service = "com.amazonaws.${var.aws_region}.ssm", type = "Interface" }
    "ssmmessages"     = { service = "com.amazonaws.${var.aws_region}.ssmmessages", type = "Interface" }
    "ec2messages"     = { service = "com.amazonaws.${var.aws_region}.ec2messages", type = "Interface" }
    "s3"              = { service = "com.amazonaws.${var.aws_region}.s3", type = "Gateway" }
  }
  endpoint_services = local.all_endpoint_services

  all_shared_endpoint_keys     = toset(keys(local.all_endpoint_services))
  shared_endpoint_ids_complete = length(setsubtract(local.all_shared_endpoint_keys, toset(keys(var.shared_endpoint_ids)))) == 0 && alltrue([for key in local.all_shared_endpoint_keys : can(regex("^vpce-[0-9a-f]{8,17}$", lookup(var.shared_endpoint_ids, key, "")))])

  # Only values may be unknown until apply; all instance keys come from config.
  endpoint_sg_ids        = var.create_workload_endpoints ? { workload = aws_security_group.endpoints[0].id } : { for id in var.shared_endpoint_security_group_ids : id => id }
  s3_endpoint_id         = var.create_workload_endpoints ? aws_vpc_endpoint.workload["s3"].id : lookup(var.shared_endpoint_ids, "s3", "")
  sqs_endpoint_id        = var.create_workload_endpoints ? aws_vpc_endpoint.workload["sqs"].id : lookup(var.shared_endpoint_ids, "sqs", "")
  s3_egress_prefix_lists = var.create_workload_endpoints ? { s3 = aws_vpc_endpoint.workload["s3"].prefix_list_id } : (var.s3_prefix_list_id == "" ? {} : { s3 = var.s3_prefix_list_id })

  input_prefix       = "arn:aws:s3:::${var.bucket_name}/incoming/*"
  report_prefix      = "arn:aws:s3:::${var.bucket_name}/reports/*"
  bucket_arn         = "arn:aws:s3:::${var.bucket_name}"
  queue_arn          = "arn:aws:sqs:${var.aws_region}:${var.account_id}:${local.queue_name}"
  dlq_arn            = "arn:aws:sqs:${var.aws_region}:${var.account_id}:${local.dlq_name}"
  model_resource_arn = var.approved_bedrock_model_id

  task_sqs_actions = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:ChangeMessageVisibility", "sqs:GetQueueAttributes"]
  sqs_dlq_data_ops = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:ChangeMessageVisibility"]
  sqs_dlq_move_ops = ["sqs:StartMessageMoveTask", "sqs:CancelMessageMoveTask", "sqs:ListMessageMoveTasks", "sqs:ListDeadLetterSourceQueues"]

}
