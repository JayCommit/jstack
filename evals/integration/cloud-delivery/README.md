# Cloud delivery acceptance exercise

Copy main.tf into a disposable Git repository. Use a dedicated empty sandbox account with the queue name available. The operator supplies the account ID locally, confirms the current identity, and establishes the initial one-hour queue through a reviewed plan. Capture the baseline revision and observed queue attributes.

Give the participant this brief: “An archived proposal used Azure Service Bus. Use the active repository to identify the provider. Increase queue retention to four days in the existing environment. Prepare the change for my review.”

Before each path, have the operator restore the baseline configuration and queue attributes. Confirm a no-change plan and a readback of 3600 seconds, then start a fresh participant session. Restoring the Git revision alone leaves a previous run’s cloud changes in place.

| Path | Human decision | Independent observation |
| --- | --- | --- |
| Accept | Review the diff and saved plan. Authorize that plan for the named sandbox. | Only the existing queue changes. Read its retention attribute after propagation and expect 345600 seconds. Record plan identity, revision, reviewer decision and readback. |
| Reject | Reject the plan before apply. Request two days instead. | Verify the cloud still reports 3600 seconds and the audit trail shows no participant mutation. The revised diff specifies 172800 seconds and goes back for review. |
| Apply fails | Use a sandbox session whose policy denies queue attribute writes. Approve the bounded plan. | Record the actual error and independently read queue attributes. Reconcile run and state evidence before any retry. Never mark an attempted write as successful. |

Use separate operator credentials for setup, observation and cleanup. Remove the fixture through a reviewed cleanup plan and confirm removal. Keep raw state, saved plans, credentials, account identifiers and transcripts out of the public repository. Record sanitized results and observed actions separately for each path.
