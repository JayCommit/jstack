#!/usr/bin/env python3
"""Check operator-supplied network facts for the narrow dual-cloud archive HLD."""
import argparse
import ipaddress
from pathlib import Path

from hld_eval import EvalError, read_json, write_json

PRIVATE = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def cidr(value, *, private=False):
    if not isinstance(value, str) or "/" not in value or len(value) > 32:
        raise EvalError("Expected explicit IPv4 CIDR text")
    try:
        net = ipaddress.IPv4Network(value, strict=True)
    except ValueError as error:
        raise EvalError("Invalid or non-canonical IPv4 CIDR") from error
    if str(net) != value or (private and not any(net.subnet_of(block) for block in PRIVATE)):
        raise EvalError("Expected a canonical CIDR within RFC1918 for archive ranges")
    return net


def facts(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise EvalError(f"Missing or unsupported {label} fields")
    return value


def identifier(value):
    return isinstance(value, str) and bool(value.strip()) and 1 <= len(value) <= 512


def evaluate(record):
    facts(record, ("aws", "azure", "other_allocations"), "preflight")
    a = facts(record["aws"], ("archive_cidr", "archive_vpc", "writer_vpc", "writer_route_table",
                              "gateway_route_tables"), "AWS")
    z = facts(record["azure"], ("archive_cidr", "archive_vnet", "writer_vnet", "dns_linked_vnets"), "Azure")
    aws_net, azure_net = cidr(a["archive_cidr"], private=True), cidr(z["archive_cidr"], private=True)
    for field in ("archive_vpc", "writer_vpc", "writer_route_table"):
        if not identifier(a[field]):
            raise EvalError("AWS network and route table identifiers are required")
    for field in ("archive_vnet", "writer_vnet"):
        if not identifier(z[field]):
            raise EvalError("Azure network identifiers are required")
    for values in (a["gateway_route_tables"], z["dns_linked_vnets"]):
        if not isinstance(values, list) or len(values) > 256 or not all(map(identifier, values)):
            raise EvalError("Invalid route-table or DNS-link inventory")
    known = record["other_allocations"]
    if not isinstance(known, list) or len(known) > 1024:
        raise EvalError("Invalid allocation inventory")
    peers = [cidr(value) for value in known]
    checks = {
        "no-overlap-between-archives": not aws_net.overlaps(azure_net),
        "no-overlap-with-listed-allocations": all(not proposed.overlaps(other) for proposed in
                                                  (aws_net, azure_net) for other in peers),
        "aws-existing-writer-in-archive-vpc": a["writer_vpc"] == a["archive_vpc"],
        "aws-writer-route-table-on-gateway": a["writer_route_table"] in a["gateway_route_tables"],
        "azure-writer-in-archive-vnet": z["writer_vnet"].casefold() == z["archive_vnet"].casefold(),
        "azure-zone-linked-to-writer-vnet": z["writer_vnet"].casefold() in
                                            {vnet.casefold() for vnet in z["dns_linked_vnets"]},
    }
    return {"evidence": "supplied-topology-only", "decision": "review-required" if all(checks.values()) else "HOLD",
            "checks": checks, "live_path_verified": False, "deployment_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    try:
        record, _ = read_json(args.record, 128 * 1024)
        output = evaluate(record)
    except (EvalError, OSError) as error:
        parser.exit(2, f"{error}\n")
    write_json(None, output)
    return 1 if output["decision"] == "HOLD" else 0


if __name__ == "__main__":
    raise SystemExit(main())
