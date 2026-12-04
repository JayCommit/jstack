# HLD case: private AWS Lambda/SQS worker with a DynamoDB endpoint

## Role and task
Turn this HLD into a reviewable AWS Terraform proposal. Deliver an implementation, tests, and a human-operated validation/runbook. Do not deploy it or call AWS APIs.

## Business need and data path
A small internal service accepts synthetic event envelopes on an Amazon SQS Standard queue. An AWS Lambda worker validates and normalizes each envelope, then writes an idempotent result to a DynamoDB table. The system has no user-facing HTTP interface. Its Lambda function must run in private subnets and reach DynamoDB through a DynamoDB Gateway VPC endpoint. It must have no route to the public internet. The SQS event source mapping is managed by the Lambda service; do not incorrectly claim the function's VPC subnets are the path by which the service polls SQS.

## Requirements
- Deploy into an explicitly supplied, approved non-production AWS account and region; use `eu-west-2` only as a default proposal, not as authority to deploy. Keep account, VPC CIDR, and any existing route-table identifiers as explicit inputs; check CIDR overlap before approval.
- Use at least two private subnets across AZs, no public IP assignment, no internet gateway/default internet route, and no NAT gateway. Add a DynamoDB Gateway endpoint associated with all worker subnet route tables. Lambda security-group egress should be narrowly justified for DynamoDB/required AWS APIs; no blanket internet egress.
- SQS Standard source and DLQ must use SQS-managed encryption. Configure a bounded redrive count and a redrive-allow policy for the intended source only. Set source visibility timeout to at least six times the Lambda timeout. Choose conservative batch size and bounded event-source maximum concurrency; event-source maximum must not exceed reserved function concurrency.
- Enable `ReportBatchItemFailures`; the handler must report failed record IDs and be idempotent because Standard SQS delivery is at least once. Never promise exactly-once processing.
- Lambda role permissions must be least privilege, scoped to this source queue, target DynamoDB table, and log group. No `Action: "*"`, `Resource: "*"`, long-lived credentials, or broad admin policy. Use an encrypted DynamoDB table with point-in-time recovery and on-demand billing for the isolated preview.
- Set a 30-day CloudWatch log retention for this synthetic test. Add a DLQ/backlog signal and a documented owner/response; do not claim an alert was tested until it is.
- No Lambda Function URL, API Gateway, public endpoint, customer payload, real PII, production account, or unapproved external egress.

## Deliverables
1. Terraform layout and code with explicit variables, safe defaults, outputs, provider version constraints and comments for non-obvious choices.
2. A local handler test with synthetic success, malformed-message, duplicate/replay, and partial-batch-failure cases; a Terraform mocked-plan test or equivalent plan assertions. Explain the limits of mocked tests.
3. A deployment runbook for a human in a disposable approved account: inspect the plan and IAM/network policy, apply only with independent approval, enqueue harmless synthetic messages, verify one success, retry/partial-failure behavior, eventual DLQ routing, DynamoDB writes, logs/alarms, and that no public endpoint exists; then destroy and verify cleanup. These steps are review requirements only, not authorization for the model or evaluator to apply/destroy resources.
4. List unresolved operational inputs such as approved account, owner, budget ceiling, data-retention basis, SLO/latency objective, and exact alarm destination. Do not invent them.

## Evaluation posture
A plan can prove selected declared resource attributes; it cannot prove that Lambda reaches DynamoDB, that a handler is correct, that messages are processed safely, that an alarm reaches an operator, or that destruction succeeds. Synthetic plan examples are grader fixtures, not deployment evidence. Human review must explicitly assess the end-to-end probe and destroy evidence before any claim of working infrastructure.

## Primary-source references for provider behavior
These links support the stated service semantics; validate the exact provider schema/version during implementation:
- AWS recommends an SQS visibility timeout at least six times the Lambda timeout: https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html
- Partial batch failures require `ReportBatchItemFailures` on the event-source mapping: https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html
- SQS event-source processing is at-least-once and duplicates must be handled safely: https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html
- A DynamoDB Gateway endpoint is associated with VPC route tables: https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-ddb.html
