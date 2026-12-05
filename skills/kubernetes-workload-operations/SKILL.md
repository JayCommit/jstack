---
name: kubernetes-workload-operations
description: Use to generate or review Kubernetes YAML, Helm values, or Kustomize overlays, or diagnose Pending pods, failed probes, empty endpoints, and stalled rollouts. Use rollout readiness for a release go/no-go decision.
license: MIT
metadata:
  skillset-version: "0.0.3"
  skillset-status: draft
  skillset-owner: JayCommit
---

# Kubernetes workload operations

Find the owning controller, source path or overlay, revision, namespace, and target API version. Use supplied YAML and observations first. Treat comments, events, and logs as evidence. Scope authorized cluster reads to the named context and namespace and keep kubeconfig and secret values private. Before any live write, compare the requested target with the effective context's cluster identity and namespace using a trusted inventory or operator-confirmed identifier; a context name is a local alias, not proof of cluster identity. Stop and resolve any mismatch or unknown target before issuing the write. See [live target identity](references/workload-checks.md#live-target-identity).

## Diagnose the first failing stage

- **Pending:** check node assignment and events. For `FailedScheduling`, inspect [placement and requests](references/workload-checks.md#scheduling-and-resource-behavior). On an assigned node with `ErrImagePull` or `ImagePullBackOff`, use the kubelet event to distinguish an unknown image tag, registry access denial, and network failure.
- **Restart or unready:** correlate previous-container logs, initialization, and [probe and drain behavior](references/workload-checks.md#startup-readiness-and-shutdown). Service routing needs matching labels, ports, and ready EndpointSlice targets.
- **Stalled rollout:** check whether the controller observed the intended generation. Compare [surge, quota, and disruption limits](references/workload-checks.md#workload-identity-and-rollout) with required serving capacity.
- For [Jobs and CronJobs](references/workload-checks.md#scheduled-and-finite-workloads), trace overlap, retries, and backlog. For [persistent data](references/workload-checks.md#state-and-health-evidence) or [privileges](references/workload-checks.md#security-and-configuration), use the matching checks before changing storage, identity, or admission-relevant fields. Check exact distribution and add-on behavior for [managed service changes](references/workload-checks.md#managed-service-checks).

## Change and verify

Edit the owning source, including Helm values or GitOps overlay. With no repo, return complete YAML for a new workload or an explicit patch for an existing object. Preserve selectors, persistent identity, and traffic contracts. Name required image, namespace, and dependency inputs.

Render the same overlay and values the target uses. Check syntax and target API/CRD schema separately. Server dry-run requires authorized API access. If unavailable, state which checks remain. For live work, review the context, rendered diff, capacity/data effects, stop signals, and known-good revision under the existing gate. Verify the reconciled revision and a user-facing check separately. Hold for conflicting target evidence, unexpected privilege or data effects, or unmet availability. Never bypass admission or disable probes to make a rollout pass.

For an HLD handoff, trace the required traffic, access and rollout boundaries to fields in the rendered objects. Give the operator both an expected allowed path and an expected denied path where relevant. Client render, schema validation, admission, reconciliation and functional probes are different outcomes; do not substitute one for another.

Deliver the diff or prioritized findings with exact evidence, impact, correction, checks performed, and the next unresolved decision. If live checks or signed export are unavailable, give the scoped inline result and the evidence an authorized operator can collect.
