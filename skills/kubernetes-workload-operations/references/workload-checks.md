# Kubernetes workload review checks

Reviewed **3 December 2026**. These are diagnostic prompts, not a baseline to apply to every workload. Check the API and feature behavior for the target Kubernetes version; managed distributions can add different defaults, controllers, or support windows.

## Live target identity

A kubeconfig context is a convenient local name that groups a cluster reference, user, and namespace. Treat the name (even one called `production`) as an alias, not as proof of the destination. Before a live write, compare the requested cluster and namespace against the effective context's cluster reference and trusted endpoint or provider resource identity. If the mapping is missing, changed, or inconsistent, stop before the write and resolve the intended context with the owner. Inspect only the minimum context metadata needed; do not expose credential fields, tokens, certificates, or exec-plugin secrets. Kubernetes context model: [Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/).

## Workload identity and rollout

- Confirm the controller's selector matches the Pod-template labels. Treat changes to an established selector or StatefulSet identity as migration-sensitive; inspect the exact API restrictions and existing object before proposing a replacement.
- For Deployment rollouts, inspect the desired replicas, readiness, `maxSurge`, `maxUnavailable`, progress deadline, and retained revision history together. Percentages round differently; a configured strategy is not evidence that capacity, disruption budgets, or downstream systems can tolerate it.
- With zero unavailable replicas, demonstrate room for the first surge Pod under namespace quota and real placement constraints. A PDB constrains supported evictions. Deployment rolling updates follow their own strategy, and a PDB cannot prevent node failure or direct Pod deletion. Evaluate live serving endpoints separately from either setting. [Pod disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- A stalled progress condition is a signal to inspect Pod events, scheduling, image pulls, admission, startup and readiness. It does not identify the cause by itself, and the Deployment controller reports the stalled condition without automatically rolling back. A rollback changes the workload template; it does not reverse database writes, external side effects, or incompatible schema changes.

## Scheduled and finite workloads

- For a CronJob, compare expected run duration and sustained processing capacity with the schedule interval, then choose `Allow`, `Forbid`, or `Replace` from the job's idempotency and overlap requirements. `Forbid` skips a start while a prior Job is active; after it finishes, the controller may start a missed occurrence if `startingDeadlineSeconds` permits. This catch-up is not a durable per-occurrence queue, and more than 100 missed schedules can prevent a Job from starting. `Replace` terminates the active Job and is only appropriate when interruption is safe. Check the deadline, missed-schedule behavior, retry/backoff, backlog growth, and how the owner discovers and replays work. For every-occurrence guarantees under sustained load, pair durable enqueueing with enough processing capacity and a defined backlog-retention/recovery policy. If parallel workers are needed, serialize updates per business key while allowing safe parallel work across independent keys.
- For Jobs, distinguish Job retry limits from application-level retry and deduplication. Confirm that repeated attempts cannot duplicate external side effects, or require idempotency keys and reconciliation evidence before recommending retries.

## Startup, readiness, and shutdown

Pair readiness failures with the Pod start time, restart count, and expected warm-up. Readiness continues polling a running unready container. Failures that persist after initialization warrant inspecting the readiness handler and its dependencies before changing probe timings.

- Startup probes can protect slow initialization from liveness restarts. Readiness determines whether a Pod should receive Service traffic. Liveness should detect a condition that restart can plausibly repair; avoid making transient dependency outages restart every replica.
- Check probe path/port, timeout, thresholds, initial behavior, application startup time, and which containers are probed. Check `terminationGracePeriodSeconds`, lifecycle hooks and application drain behavior against the actual shutdown duration and rollout needs.
- Verify Service selectors and EndpointSlice readiness against the intended Pod labels and ports. A ready Pod does not prove that routing, ingress, DNS, network policy, or a cloud load balancer works end to end.

## Scheduling and resource behavior

- Compare requests with observed workload needs and node capacity; requests influence placement and scheduling, limits constrain execution. Check all containers and init containers, not only the main process. Consider memory termination, CPU throttling, ephemeral storage, quotas and autoscaler constraints when relevant.
- Do not invent universal request/limit ratios. Base values on measurements, workload SLOs, node sizing and admission defaults; identify the measurement window and uncertainty.
- If the scheduler cannot place the Pod, use the failed predicate in its events to narrow the check. If the Pod is assigned and waiting for an image, compare the rendered image reference with the registry and check the node's pull identity or namespace-scoped pull secret as the event warrants. [Kubernetes image pulls](https://kubernetes.io/docs/concepts/containers/images/#imagepullbackoff)

## Security and configuration

- Trace the workload service account and actual RBAC bindings; check whether token automount is required. Distinguish Kubernetes API authorization from cloud workload identity, network policy, and application authorization.
- Inspect security context, Linux capabilities, privilege escalation, host namespaces/paths, seccomp, image provenance and writable filesystem needs. For Pod Security Admission, distinguish `enforce` from `warn` and `audit`, check the policy version and exemptions, and confirm which admission control applies to created Pods. A `warn` or `audit` label does not reject a violating Pod.
- For the Restricted Pod Security Standard, verify that containers drop `ALL` capabilities and add no capability other than `NET_BIND_SERVICE`, disallow privilege escalation, and set seccomp to `RuntimeDefault` or an approved `Localhost` profile. Check the versioned policy and workload compatibility before recommending changes.
- Reference Secrets without exposing their values. Check mount/env scope, rotation behavior, source and consumer. Do not ask for or reproduce secret payloads. Confirm ConfigMap or Secret changes trigger the intended reload/restart behavior rather than assuming they do.
- For NetworkPolicy, check that a policy controller implements enforcement and review both ingress and egress selectors, ports, DNS, and required dependencies. A NetworkPolicy object alone does not prove traffic is blocked or allowed.

## State and health evidence

- For PVC-backed workloads, identify claim, access mode, storage class, topology and reclaim/retention behavior. A pod restart or Deployment rollback does not restore persistent data. Treat StatefulSet identity, volume attachment, storage migration and deletion as data-safety-sensitive.
- Treat an existing StatefulSet's `volumeClaimTemplates` as immutable configuration. Validate the proposed update against the target API server before editing. Resizing existing claims is a separate path: PVC expansion can grow supported volumes when the StorageClass permits expansion, but Kubernetes does not support shrinking a PVC. A storage-class change generally needs a planned data migration with tested restore and cutover.
- Correlate condition/event timestamps with the source revision and rollout. Request only the smallest missing slice: `describe` status/events, relevant controller status, selected Pod logs, service endpoints, or sanitized metrics. Never claim a live check from static YAML.
- When a claim depends on managed Kubernetes behavior (load balancer annotations, CSI driver, ingress class, autoscaler, identity integration, policy engine), name the exact distribution/add-on and version and use its current primary docs. Do not generalize one provider's behavior to another.

## Managed service checks

For EKS, AKS, or GKE, identify the cluster mode, Kubernetes version, CNI/network-policy implementation, and managed add-on version before drawing conclusions about enforcement or support. Use the service documentation for that exact configuration. For example, EKS network policy depends on Amazon VPC CNI configuration; AKS assigns network policy configuration and operation to the customer; GKE enforcement differs by network plugin and cluster mode. These distinctions affect the proposed evidence and ownership, not the Kubernetes manifest by itself.

- [EKS network policy setup and prerequisites](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [AKS network policy engines and configuration](https://learn.microsoft.com/en-us/azure/aks/use-network-policies)
- [AKS support responsibilities](https://learn.microsoft.com/en-us/azure/aks/support-policies)
- [GKE network policy configuration](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/network-policy)

## Primary sources

- Kubernetes Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Update a Deployment and stalled rollout conditions: https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/
- Liveness, readiness, and startup probes: https://kubernetes.io/docs/concepts/workloads/pods/probes/
- Pod lifecycle and termination: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Resource requests and limits: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Pod Security Admission modes and exemptions: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Enforce Pod Security Standards with namespace labels: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/
- Security checklist: https://kubernetes.io/docs/concepts/security/security-checklist/
- NetworkPolicy: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- StatefulSets: https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/
- CronJobs: https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
- Persistent volume expansion and StorageClass prerequisites: https://kubernetes.io/docs/concepts/storage/persistent-volumes/#expanding-persistent-volumes-claims
- Kubernetes version skew policy: https://kubernetes.io/releases/version-skew-policy/
