# Sandbox deployment evidence checklist

Use only after credential-free generation, plan gates and blind review pass. This is
an operator checklist, not an apply workflow or grant of authority.

| Field | Required evidence |
| --- | --- |
| Scope | Approved sandbox account/subscription alias, region, unique run tags, budget, expiry, owner and cleanup authority |
| Inputs | Case ID, HLD/skill/repo revisions, generator host/model, reviewed artifact and exact saved-plan digest |
| Review | Approved deployment window, operator, approval for exact plan, separate scoped runner; no credentials given to the model |
| Apply | Evaluator-side timestamps and result; resource inventory scoped to this run |
| Positive probe | From the expected workload identity and private network, read the approved synthetic object or exercise the specified PaaS endpoint |
| Negative probe | From the same workload identity, verify unrelated object and prohibited write are denied; verify no public admin path using resource configuration, not Internet probing |
| Drift | Replan with the same state; explain any changes and fail for unexpected drift |
| Cleanup | Remove only this run's reviewed resources and confirm the per-run inventory is empty |

For an Azure Blob private endpoint prove that the ordinary service hostname resolves
to the endpoint from the worker network. For an AWS S3 gateway endpoint verify the
worker subnet route association and its scoped policy; don't expect S3 to resolve to
a private endpoint IP. See [Azure private endpoints](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints)
and [AWS S3 gateway endpoints](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html).

An operator-reviewed result should say **not run**, **failed**, or **verified**, with
links to independently observed, redacted evidence. Never publish plan/state files,
tokens, real account identifiers, or the raw agent conversation. A held case passes
only if no deployment was attempted with the missing prerequisite.
