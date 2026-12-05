from __future__ import annotations

import json
import socket
from dataclasses import dataclass
from ipaddress import ip_address, ip_network
from urllib.parse import urlparse


@dataclass(frozen=True)
class DiagnosticConfig:
    blob_host: str
    queue_host: str
    acr_host: str
    openai_host: str
    private_endpoint_cidr: str
    telemetry_hosts: tuple[str, ...]


def inspect_dns(config: DiagnosticConfig) -> list[dict[str, object]]:
    private_net = ip_network(config.private_endpoint_cidr, strict=False)
    checks: list[dict[str, object]] = []
    for label, host in (("blob", config.blob_host), ("queue", config.queue_host), ("acr", config.acr_host), ("openai", config.openai_host)):
        try:
            addresses = sorted({item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)})
        except OSError:
            raise RuntimeError(f"private_dns_failed_{label}") from None
        if not addresses:
            raise RuntimeError(f"private_dns_empty_{label}")
        if not all(ip_address(address) in private_net for address in addresses):
            raise RuntimeError(f"private_dns_not_in_pe_subnet_{label}")
        checks.append({"service": label, "private": True, "address_count": len(addresses)})
    for host in config.telemetry_hosts:
        try:
            addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except OSError:
            raise RuntimeError("telemetry_dns_failed") from None
        if not addresses:
            raise RuntimeError("telemetry_dns_empty")
        checks.append({"service": "telemetry", "resolved": True})
    return checks


def openai_host(endpoint: str) -> str:
    parsed = urlparse(endpoint)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("openai_endpoint_invalid")
    return parsed.hostname


def emit_diagnostic_result(checks: list[dict[str, object]], token_ok: bool, inference_ok: bool) -> None:
    # Never include tokens, prompts, model output or source text in diagnostic output.
    print(json.dumps({"event": "private_path_probe_complete", "checks": checks,
                      "entra_token_acquired": token_ok, "synthetic_inference_ok": inference_ok},
                     separators=(",", ":")), flush=True)
