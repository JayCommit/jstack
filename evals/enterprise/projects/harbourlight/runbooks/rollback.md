# Rollback and pause

A rollback changes compute code; it does not reverse already-written reports or remove queue messages.

1. **Pause new processing:** through the approved Terraform pipeline set `deploy_worker = false` and review/apply the exact plan. This removes the ECS service/task definition and scaling target while preserving the queue, DLQ, bucket, versions, key, and probe. Do not delete or purge queue messages. Keep monitoring oldest-message age and DLQ; messages can continue to age toward source retention.
2. **Rollback an image:** identify one of the last five approved digests from the release record. Set `deploy_worker = true` and `worker_image_digest` to that exact digest, then use the same protected pipeline, fresh plan, and deployment approval. Do not rebuild an old tag or edit image tags (tags are immutable). Verify the old task definition digest and a synthetic job after rollout.
3. **Model or endpoint failure:** pause worker first. Confirm whether queued messages remain valid under the same schema/model. Do not route data to another Region or inference profile. Require Model Owner/Security approval for a changed model or residency path.
4. **Ambiguous report write:** leave the receipt unacknowledged and let deterministic replay resolve through success or conditional 412. Do not read reports with the worker role or create a manual overwrite. A governed recovery reader may inspect versions under its own approval.
5. **Data/key/retention event:** preserve all object versions. Do not delete markers/versions, rotate/recreate the key, or change lifecycle/retention as an ad-hoc rollback. Use the separate Records Management and key recovery procedure.

Capture the exact old/new digest, plan, queue age/depth, DLQ count, recovered service state and outstanding jobs. If health cannot be established, remain paused and escalate to the named on-call owner.
