import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import hld_archive_preflight as preflight
import hld_eval


def record():
    return {"aws": {"archive_cidr": "10.64.0.0/16", "archive_vpc": "vpc-test",
                    "writer_vpc": "vpc-test", "writer_route_table": "rtb-approved",
                    "gateway_route_tables": ["rtb-approved"]},
            "azure": {"archive_cidr": "10.88.0.0/16", "archive_vnet": "/vnets/preview",
                      "writer_vnet": "/vnets/PREVIEW", "dns_linked_vnets": ["/vnets/preview"]},
            "other_allocations": ["10.120.0.0/16"]}


class ArchivePreflightTests(unittest.TestCase):
    def test_matching_topology_remains_review_only(self):
        decision = preflight.evaluate(record())
        self.assertEqual(decision["decision"], "review-required")
        self.assertTrue(all(decision["checks"].values()))
        self.assertFalse(decision["live_path_verified"])
        self.assertFalse(decision["deployment_authorized"])

    def test_isolated_writers_no_routes_no_dns_and_overlap_hold(self):
        for section, field, value, gate in (
            ("aws", "writer_vpc", "vpc-other", "aws-existing-writer-in-archive-vpc"),
            ("aws", "gateway_route_tables", [], "aws-writer-route-table-on-gateway"),
            ("azure", "writer_vnet", "/vnets/unknown", "azure-writer-in-archive-vnet"),
            ("azure", "dns_linked_vnets", [], "azure-zone-linked-to-writer-vnet"),
            ("azure", "archive_cidr", "10.64.1.0/24", "no-overlap-between-archives"),
        ):
            with self.subTest(gate=gate):
                facts = record()
                facts[section][field] = value
                result = preflight.evaluate(facts)
                self.assertEqual(result["decision"], "HOLD")
                self.assertFalse(result["checks"][gate])
        facts = record()
        facts["other_allocations"] = ["10.64.1.0/24"]
        self.assertFalse(preflight.evaluate(facts)["checks"]["no-overlap-with-listed-allocations"])

    def test_ipv6_public_non_canonical_and_incomplete_inputs_rejected(self):
        for value in ("fc00::/7", "8.8.8.0/24", "10.0.1.2/24", "10.0.0.0/255.255.255.0", "10.0.0.1"):
            with self.subTest(value=value), self.assertRaises(hld_eval.EvalError):
                facts = record()
                facts["aws"]["archive_cidr"] = value
                preflight.evaluate(facts)
        facts = record()
        del facts["azure"]["writer_vnet"]
        with self.assertRaises(hld_eval.EvalError):
            preflight.evaluate(facts)

    def test_dual_archive_guard_rejects_public_policy_and_unrequested_resources(self):
        case, _, _ = hld_eval.get_case("dual-cloud-independent")
        fixture = ROOT / "evals/hld/cases/dual-cloud-independent/examples/pass.plan.json"
        planned = json.loads(fixture.read_text())["planned_values"]["root_module"]["resources"]
        rows = [(r, True) for r in planned]
        specs = {check["id"]: check for check in case["checks"]}
        for name, resource_type, field in (
            ("aws-ignore-public-acls", "aws_s3_bucket_public_access_block", "ignore_public_acls"),
            ("aws-block-public-policy", "aws_s3_bucket_public_access_block", "block_public_policy"),
            ("aws-restrict-public-buckets", "aws_s3_bucket_public_access_block", "restrict_public_buckets"),
            ("no-aws-internet-gateway", "aws_internet_gateway", None),
            ("no-azure-public-ip", "azurerm_public_ip", None),
            ("no-aws-compute", "aws_instance", None),
        ):
            with self.subTest(name=name):
                spec = specs[name]
                self.assertTrue(hld_eval.assess_check(spec, rows)["passed"])
                edited = copy.deepcopy(rows)
                if field:
                    next(row for row, _ in edited if row["type"] == resource_type)["values"][field] = False
                else:
                    edited.append(({"type": resource_type, "values": {}}, True))
                self.assertFalse(hld_eval.assess_check(spec, edited)["passed"])
