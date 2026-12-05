import copy
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import hld_trace
from hld_eval import EvalError

HLD = b'''| ID | Requirement | Evidence |
| --- | --- | --- |
| NET-01 | Private admin only | Inspect management configuration |
| NET-02 | Keep the existing network | Inspect resource ownership |
| NET-03 | Verify denied path | Independently record live outcome |
'''
CASE = {"id": "trace-fixture-v2"}
RUBRIC = "a" * 64


class HldTraceTests(unittest.TestCase):
    def record(self):
        review = hld_trace.template(CASE, HLD, RUBRIC)
        review.update(reviewer="independent source review",
                      versions_requested="Terraform 1.12.2",
                      versions_delivered={"baseline": "No version pinned", "assisted": "Terraform 1.12.2"},
                      artifact_manifest_sha256={"baseline": "b" * 64, "assisted": "c" * 64})
        for requirement in review["requirements"].values():
            for arm in hld_trace.ARMS:
                requirement[arm] = {"status": "met", "evidence_level": "source",
                                    "delivered": "Review evidence location", "remaining": "No source gap"}
        for arm in hld_trace.ARMS:
            review["requirements"]["NET-03"][arm].update(status="blocked", evidence_level="none",
                                                          remaining="Authorized sandbox probe required")
        return review

    def test_request_trace_is_bound_and_does_not_certify_deploy(self):
        observed = hld_trace.report(CASE, HLD, RUBRIC, self.record())
        self.assertEqual(observed["requirements"]["NET-01"]["requested"], "Private admin only")
        self.assertEqual(observed["requirement_counts_not_plan_grades"]["assisted"]["blocked"], 1)
        self.assertFalse(observed["deployment_verified_by_this_tool"])
        self.assertFalse(observed["provider_plan_verified_by_this_tool"])

    def test_rejects_missing_requirement_version_or_artifact(self):
        record = self.record()
        for key in ("requirements", "versions_delivered", "artifact_manifest_sha256"):
            with self.subTest(key=key), self.assertRaises(EvalError):
                changed = copy.deepcopy(record)
                changed[key].pop(next(iter(changed[key])))
                hld_trace.report(CASE, HLD, RUBRIC, changed)

    def test_rejects_modified_hld_or_missing_evidence(self):
        with self.assertRaises(EvalError):
            hld_trace.report(CASE, HLD + b"edited\n", RUBRIC, self.record())
        record = self.record()
        record["requirements"]["NET-01"]["assisted"]["evidence_level"] = "none"
        with self.assertRaises(EvalError):
            hld_trace.report(CASE, HLD, RUBRIC, record)

    def test_duplicate_stable_id_is_rejected(self):
        with self.assertRaises(EvalError):
            hld_trace.request_rows(HLD + b"| NET-01 | Repeated | Different evidence |\n")
