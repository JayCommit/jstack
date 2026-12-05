# Independent archive connectivity preflight

A private endpoint is insufficient if the existing writer cannot reach it.
This HLD forbids new peering and cross-cloud links; AWS S3 gateway endpoint
connections do not extend outside the VPC. An Azure Blob DNS zone link also
does not create a network route. If the writers cannot use the archive
networks as designed, present the contradiction to the owners. Do not silently
move a workload or add connectivity. A viable alternative requires a revised
HLD, such as landing in an owner-approved existing network.

Run the checker from the repository root on a sanitized copy of an
owner-reviewed inventory record:

```sh
python tools/hld_archive_preflight.py evals/hld/cases/dual-cloud-independent/examples/unreachable.topology.json
```

The example intentionally reports HOLD (exit 1). It identifies disconnected
writer VPC/VNet and mismatched route/DNS attachment. The tool checks canonical
RFC1918 archive ranges, overlap with each other and listed allocations, the
writer's AWS VPC and gateway route-table association, and same-VNet Azure
writer and DNS-link inputs. This is deliberately a same-network, no-new-link
preflight; it does not decide whether another approved topology is viable.
Malformed or incomplete input exits 2. Even a consistent record returns
`review-required`, never GO, and no cloud access is made. Independently verify
inventory provenance, completeness, routing, target identities, exact policy
semantics and authorized positive/negative live probes.

See [AWS gateway endpoint constraints](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html)
and [Azure Private Endpoint DNS integration](https://learn.microsoft.com/en-us/azure/private-link/private-endpoint-dns-integration).
