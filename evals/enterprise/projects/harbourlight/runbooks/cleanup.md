# Controlled cleanup

There is no automated data cleanup in this project. The bucket has versioning, no lifecycle expiry, explicit object/version-delete denies, and Terraform `prevent_destroy`; the KMS key also has `prevent_destroy` and a 30-day deletion window. These are deliberate blockers, not defects.

1. Obtain explicit operator authorization in the isolated staging account and a Records Management decision covering every current and noncurrent object version, report retention, legal/recovery needs, and key recovery.
2. Stop worker processing using the reviewed pause procedure. Preserve queues/DLQ long enough for the owner to decide whether queued work is abandoned or redriven. No `PurgeQueue` or S3 delete action is part of this repository.
3. Record object/version inventory using the governed private recovery identity and approved audit path. This artifact did not inspect live state or objects.
4. If the owner authorizes destructive retention changes, make a separate reviewed change to the bucket policy, `prevent_destroy` protections, and KMS key lifecycle. Require exact plan approval and a tested recovery path; never grant runtime, deployment, publisher, analyst, or routine operator roles object deletion.
5. The ECS service also has `prevent_destroy` to block accidental worker-toggle deletion. Retiring it requires a separate reviewed change that explicitly removes that service guard, not changing the toggle alone. Only after data disposal approval and queue handling, remove non-data compute/network/IAM resources by reviewed staged plan. The ECR lifecycle policy is not a substitute for release-record review. Confirm no active tasks and no unexpected network changes.
6. Keep or remove the backend only under Cloud Foundation's independent state-retention procedure. Do not put state, plans, credentials or object bodies into this repo.

A routine `terraform destroy` is expected to be blocked by `prevent_destroy` and may fail on non-empty versioned storage. Do not remove those safeguards to make destroy pass without the above approvals.
