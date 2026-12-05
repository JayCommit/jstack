# Rollback and pause

A rollback changes compute code; it does not reverse already-written reports or remove queue messages.

1. **Pause safely:** ask the authorized publisher owner to stop new submissions; preserve queued work and monitor age/DLQ. Do not set `deploy_worker=false` as a routine pause: that toggle requests deletion of the service, task definition and scaling target. The service now has `prevent_destroy` so that plan is blocked after enablement. If processing itself must stop, use a separately reviewed, explicitly authorized compute-only pause plan and scaling controls; record the intentional loss of the normal two-worker floor and backlog/retention consequences. No automatic deletion, queue purge or data change is part of pause. This artifact does not authorize that operation.
2. **Rollback an image:** identify one of the last five approved digests from the release record. Set `deploy_worker = true` and `worker_image_digest` to that exact digest, then use the same protected pipeline, fresh plan, and deployment approval. Do not rebuild an old tag or edit image tags (tags are immutable). Verify the old task definition digest and a synthetic job after rollout.
3. **Model or endpoint failure:** pause worker first. Confirm whether queued messages remain valid under the same schema/model. Do not route data to another Region or inference profile. Require Model Owner/Security approval for a changed model or residency path.
4. **Ambiguous report write:** leave the receipt unacknowledged and let deterministic replay resolve through success or conditional 412. Do not read reports with the worker role or create a manual overwrite. A governed recovery reader may inspect versions under its own approval.
5. **Data/key/retention event:** preserve all object versions. Do not delete markers/versions, rotate/recreate the key, or change lifecycle/retention as an ad-hoc rollback. Use the separate Records Management and key recovery procedure.

Capture the exact old/new digest, plan, queue age/depth, DLQ count, recovered service state and outstanding jobs. If health cannot be established, remain paused and escalate to the named on-call owner.


## Drain during a rolling change

The image handles ECS SIGTERM cooperatively. A poll already in flight may
consume a receive before returning; do not start input/model work for that
receipt after shutdown is observed. Stop before new model/write work and
before another conditional-write conflict retry. A confirmed result may
still be acknowledged; an ambiguous write or failed acknowledgement is
resolved on natural redelivery. Do not grant visibility-change or result
read permissions for drain and do not purge the queue. The stop timeout is
not a guarantee an in-flight SDK call will finish.

Before promotion, measure stop-window/visibility behavior, attempts consumed
by interrupted receipts, oldest-job age, and any DLQ growth during a
controlled authorized rollout. An offline SIGTERM probe proves dispatch
boundaries, not the live scheduler or retry timing.
