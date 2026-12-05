"""Fail-closed tests for the operator-attested deployment receipt checker.

All artifacts in this module are synthetic fixtures. They must never qualify
as actual sandbox evidence; these tests verify that the checker keeps them out.
"""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import enterprise_readiness as tool


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class EnterpriseReadinessTests(unittest.TestCase):
    def evidence(self, name: str, *, basis: str = "fixture") -> dict:
        return {
            "path": f"evidence/fixtures/{name}.json",
            "sha256": digest(name),
            "note": "Synthetic fixture used only by unit tests",
            "basis": basis,
        }

    def status(self, name: str, *, value: str = "pass", basis: str = "fixture") -> dict:
        return {"status": value, "evidence": [self.evidence(name, basis=basis)]}

    def receipt(self) -> dict:
        commit = "a" * 40
        artifact = digest("candidate-artifact")
        target = {
            "target_id": "210987654321",
            "region": "eu-west-2",
            "fingerprint_sha256": digest("sandbox-target-fingerprint"),
            "target_confirmed": True,
        }
        plan_hash = digest("saved-plan")
        local_names = list(tool.LOCAL_CHECKS)
        return {
            "schema_version": 1,
            "scope": "sandbox-only",
            "case_id": "aws-private-worker",
            "brief_sha256": digest("synthetic-hld-brief"),
            "candidate": {
                "repository": "JayCommit/jstack",
                "commit_sha": commit,
                "artifact_sha256": artifact,
            },
            "reviewer": {
                "id": "independent-reviewer",
                "independent": True,
                "candidate_author": False,
                "reviewed_brief_sha256": digest("synthetic-hld-brief"),
                "reviewed_commit_sha": commit,
                "reviewed_artifact_sha256": artifact,
            },
            "targets": {"aws": target},
            "local_checks": {
                "aws": {
                    "brief_sha256": digest("synthetic-hld-brief"),
                    "candidate_commit_sha": commit,
                    "candidate_artifact_sha256": artifact,
                    "runner_id": "local-ci-runner-01",
                    "checks": {name: self.status(f"local-{name}") for name in local_names},
                }
            },
            "sandbox": {
                "aws": {
                    **target,
                    "brief_sha256": digest("synthetic-hld-brief"),
                    "candidate_commit_sha": commit,
                    "candidate_artifact_sha256": artifact,
                    "plan": {
                        "status": "pass",
                        "plan_sha256": plan_hash,
                        "brief_sha256": digest("synthetic-hld-brief"),
                        "candidate_commit_sha": commit,
                        "candidate_artifact_sha256": artifact,
                        **target,
                        "approval_id": "approval-sandbox-001",
                        "approved_by": "platform-approver",
                        "runner_id": "isolated-runner-01",
                        "evidence": [self.evidence("saved-plan")],
                    },
                    "apply": {
                        "status": "pass",
                        "plan_sha256": plan_hash,
                        "brief_sha256": digest("synthetic-hld-brief"),
                        "candidate_commit_sha": commit,
                        **target,
                        "approval_id": "approval-sandbox-001",
                        "actor_id": "sandbox-operator",
                        "runner_id": "isolated-runner-01",
                        "evidence": [self.evidence("sandbox-apply")],
                    },
                    "probes": {name: self.status(f"probe-{name}") for name in tool.PROBE_CHECKS},
                    "recovery": {name: self.status(f"recovery-{name}") for name in tool.RECOVERY_CHECKS},
                    "cleanup": {
                        "status": "pass",
                        "outcome": "removed",
                        "owner": "platform-operator",
                        "cleanup_approval_id": "approval-cleanup-001",
                        "teardown_plan_sha256": digest("teardown-plan"),
                        "state_readback_sha256": digest("post-cleanup-readback"),
                        "disposition_approval_id": None,
                        "disposition_approval_sha256": None,
                        "evidence": [self.evidence("teardown-plan"),
                                     self.evidence("post-cleanup-readback")],
                    },
                }
            },
        }

    def test_catalog_dual_requires_both_provider_roots(self):
        receipt = self.receipt()
        receipt["case_id"] = "dual-resilience-export"
        with self.assertRaisesRegex(tool.ReceiptError, "catalog case"):
            tool.validate_receipt(receipt)

    def test_catalog_brief_hash_must_match_the_checkout(self):
        receipt = self.receipt()
        receipt["case_id"] = "aws-media-archive"
        result = tool.validate_receipt(receipt)
        self.assertIn("brief_sha256 does not match the checked-out catalog brief", result["blockers"])

    def test_plan_must_cite_bound_digest(self):
        receipt = self.receipt()
        record = receipt["sandbox"]["aws"]["plan"]
        record["evidence"] = [self.evidence("unrelated", basis="operator-observed")]
        with self.assertRaisesRegex(tool.ReceiptError, "exact saved plan digest"):
            tool.validate_receipt(receipt)

    def test_fixture_only_receipt_can_never_qualify_as_complete(self):
        result = tool.validate_receipt(self.receipt())
        self.assertEqual(result["evidence_completeness"], "incomplete")
        self.assertTrue(any("cannot qualify" in item for item in result["blockers"]))
        self.assertEqual(result["production_readiness"], "not-assessed")
        self.assertFalse(result["production_approval"])
        self.assertFalse(result["evidence_authenticity_cryptographically_verified"])
        self.assertFalse(result["cloud_state_independently_read_back_by_this_tool"])
        self.assertFalse(result["candidate_source_read_by_this_tool"])
        self.assertFalse(result["evidence_references_read_by_this_tool"])
        self.assertFalse(result["cloud_mutations_performed_by_this_tool"])
        # The public summary must not reveal an account/subscription ID.
        serialized = json.dumps(result)
        self.assertNotIn("210987654321", serialized)
        self.assertEqual(result["target_fingerprints_sha256"]["aws"],
                         self.receipt()["targets"]["aws"]["fingerprint_sha256"])

    def test_missing_required_local_gate_is_malformed(self):
        receipt = self.receipt()
        del receipt["local_checks"]["aws"]["checks"]["image_build"]
        with self.assertRaisesRegex(tool.ReceiptError, "local_checks.aws.checks must contain exactly"):
            tool.validate_receipt(receipt)

    def test_blocked_not_run_and_failed_checks_are_incomplete(self):
        for state in ("blocked", "not-run", "fail"):
            with self.subTest(state=state):
                receipt = self.receipt()
                receipt["local_checks"]["aws"]["checks"]["iac_policy_scan"] = self.status(
                    "policy-scan", value=state
                )
                result = tool.validate_receipt(receipt)
                self.assertEqual(result["evidence_completeness"], "incomplete")
                self.assertTrue(any(f"iac_policy_scan={state}" in b for b in result["blockers"]))

    def test_observed_local_mock_test_is_allowed_but_fixture_deployment_evidence_is_not(self):
        receipt = self.receipt()
        receipt["local_checks"]["aws"]["checks"]["mock_tests"] = {
            "status": "pass",
            "evidence": [{
                "path": "runs/mocks/terraform-test.json",
                "sha256": digest("observed-mock-run"),
                "note": "Operator observed a Terraform test run using provider mocks",
                "basis": "operator-observed",
            }],
        }
        result = tool.validate_receipt(receipt)
        self.assertEqual(result["local_checks"]["aws"]["mock_tests"], "pass")
        self.assertFalse(any("local_checks.aws.checks.mock_tests" in item for item in result["blockers"]))

        receipt["sandbox"]["aws"]["plan"]["evidence"] = [self.evidence("mock-plan", basis="mock")]
        result = tool.validate_receipt(receipt)
        self.assertTrue(any("sandbox.aws.plan: non-observed" in item for item in result["blockers"]))
        self.assertEqual(result["evidence_completeness"], "incomplete")

    def test_plan_apply_must_use_same_saved_plan_approval_target_and_runner(self):
        mutations = (
            ("plan hash", lambda r: r["sandbox"]["aws"]["apply"].update(plan_sha256=digest("other-plan"))),
            ("approval", lambda r: r["sandbox"]["aws"]["apply"].update(approval_id="other-approval")),
            ("runner", lambda r: r["sandbox"]["aws"]["apply"].update(runner_id="other-runner")),
            ("target", lambda r: r["sandbox"]["aws"]["apply"].update(target_id="999999999999")),
            ("commit", lambda r: r["sandbox"]["aws"]["apply"].update(candidate_commit_sha="b" * 40)),
        )
        for label, mutate in mutations:
            with self.subTest(label=label):
                receipt = self.receipt()
                mutate(receipt)
                with self.assertRaises(tool.ReceiptError):
                    tool.validate_receipt(receipt)

    def test_plan_is_bound_to_exact_candidate_artifact_and_target(self):
        for key, value in (("brief_sha256", digest("other-brief")),
                           ("candidate_artifact_sha256", digest("other-artifact")),
                           ("fingerprint_sha256", digest("other-target"))):
            with self.subTest(key=key):
                receipt = self.receipt()
                receipt["sandbox"]["aws"]["plan"][key] = value
                with self.assertRaises(tool.ReceiptError):
                    tool.validate_receipt(receipt)

    def test_cleanup_must_be_explicitly_observed_or_retained_with_approval(self):
        receipt = self.receipt()
        receipt["sandbox"]["aws"]["cleanup"].update(outcome="retained-approved")
        with self.assertRaisesRegex(tool.ReceiptError, "disposition_approval_id"):
            tool.validate_receipt(receipt)
        receipt = self.receipt()
        receipt["sandbox"]["aws"]["cleanup"].update(status="not-run", outcome=None)
        result = tool.validate_receipt(receipt)
        self.assertEqual(result["evidence_completeness"], "incomplete")
        self.assertTrue(any("cleanup=not-run" in item for item in result["blockers"]))

    def test_cleanup_requires_separate_approval_and_plan_plus_readback_evidence(self):
        receipt = self.receipt()
        receipt["sandbox"]["aws"]["cleanup"]["cleanup_approval_id"] = "approval-sandbox-001"
        with self.assertRaisesRegex(tool.ReceiptError, "separate from apply"):
            tool.validate_receipt(receipt)

        receipt = self.receipt()
        receipt["sandbox"]["aws"]["cleanup"]["evidence"] = [self.evidence("teardown-only")]
        with self.assertRaisesRegex(tool.ReceiptError, "teardown plan and post-cleanup"):
            tool.validate_receipt(receipt)

        receipt = self.receipt()
        cleanup = receipt["sandbox"]["aws"]["cleanup"]
        cleanup.update(outcome="retained-approved",
                       disposition_approval_id="approval-disposition-001",
                       disposition_approval_sha256=digest("retained-resource-disposition"))
        cleanup["evidence"].append(self.evidence("retained-resource-disposition"))
        result = tool.validate_receipt(receipt)
        self.assertEqual(result["evidence_completeness"], "incomplete")
        cleanup["disposition_approval_id"] = cleanup["cleanup_approval_id"]
        with self.assertRaisesRegex(tool.ReceiptError, "separate approval"):
            tool.validate_receipt(receipt)

    def test_independence_and_nonplaceholder_target_are_required(self):
        receipt = self.receipt()
        receipt["reviewer"]["candidate_author"] = True
        result = tool.validate_receipt(receipt)
        self.assertEqual(result["evidence_completeness"], "incomplete")
        self.assertTrue(any("independent, non-author" in item for item in result["blockers"]))
        receipt = self.receipt()
        receipt["targets"]["aws"]["target_id"] = "111111111111"
        receipt["sandbox"]["aws"]["target_id"] = "111111111111"
        receipt["sandbox"]["aws"]["plan"]["target_id"] = "111111111111"
        receipt["sandbox"]["aws"]["apply"]["target_id"] = "111111111111"
        with self.assertRaisesRegex(tool.ReceiptError, "non-placeholder"):
            tool.validate_receipt(receipt)

        receipt = self.receipt()
        for node in (receipt["targets"]["aws"], receipt["sandbox"]["aws"],
                     receipt["sandbox"]["aws"]["plan"], receipt["sandbox"]["aws"]["apply"]):
            node["target_confirmed"] = False
        result = tool.validate_receipt(receipt)
        self.assertEqual(result["evidence_completeness"], "incomplete")
        self.assertTrue(any("target identity is not confirmed" in item for item in result["blockers"]))

        receipt = self.receipt()
        for node in (receipt["targets"]["aws"], receipt["sandbox"]["aws"],
                     receipt["sandbox"]["aws"]["plan"], receipt["sandbox"]["aws"]["apply"]):
            node["target_id"] = "123456789012"
        result = tool.validate_receipt(receipt)
        self.assertTrue(any("example account ID" in item for item in result["blockers"]))

    def test_local_and_sandbox_evidence_bind_to_exact_brief_and_candidate(self):
        receipt = self.receipt()
        receipt["local_checks"]["aws"]["candidate_artifact_sha256"] = digest("old-artifact")
        with self.assertRaisesRegex(tool.ReceiptError, "local_checks.aws must bind"):
            tool.validate_receipt(receipt)
        receipt = self.receipt()
        receipt["sandbox"]["aws"]["brief_sha256"] = digest("old-brief")
        with self.assertRaisesRegex(tool.ReceiptError, "sandbox.aws must bind"):
            tool.validate_receipt(receipt)

    def test_reviewer_and_plan_must_bind_to_exact_brief_revision(self):
        receipt = self.receipt()
        receipt["reviewer"]["reviewed_brief_sha256"] = digest("other-brief")
        with self.assertRaisesRegex(tool.ReceiptError, "exact brief"):
            tool.validate_receipt(receipt)
        receipt = self.receipt()
        receipt["sandbox"]["aws"]["apply"]["brief_sha256"] = digest("other-brief")
        with self.assertRaisesRegex(tool.ReceiptError, "brief mismatch"):
            tool.validate_receipt(receipt)

    def test_evidence_paths_are_relative_and_traversal_free(self):
        receipt = self.receipt()
        receipt["local_checks"]["aws"]["checks"]["fmt"]["evidence"][0]["path"] = "../escape.json"
        with self.assertRaisesRegex(tool.ReceiptError, "traversal-free"):
            tool.validate_receipt(receipt)

    def test_cli_uses_exit_1_for_fixture_evidence_and_2_for_malformed_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt_path = Path(tmp) / "receipt.json"
            receipt_path.write_text(json.dumps(self.receipt()), encoding="utf-8")
            command = [sys.executable, str(ROOT / "tools" / "enterprise_readiness.py"),
                       "check", "--receipt", str(receipt_path)]
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 1, result.stderr)
            summary = json.loads(result.stdout)
            self.assertEqual(summary["evidence_completeness"], "incomplete")
            self.assertEqual(summary["production_readiness"], "not-assessed")
            self.assertNotIn("210987654321", result.stdout)

            malformed = Path(tmp) / "malformed.json"
            malformed.write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
            result = subprocess.run([*command[:-1], str(malformed)], capture_output=True,
                                    text=True, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertIn("duplicate JSON key", result.stderr)

    def test_cli_refuses_to_overwrite_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "receipt.json"
            receipt.write_text(json.dumps(self.receipt()), encoding="utf-8")
            report = Path(tmp) / "report.json"
            report.write_text("keep", encoding="utf-8")
            result = subprocess.run([
                sys.executable, str(ROOT / "tools" / "enterprise_readiness.py"),
                "check", "--receipt", str(receipt), "--out", str(report),
            ], capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(report.read_text(encoding="utf-8"), "keep")

    def test_cli_template_is_deliberately_incomplete(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "starter.json"
            created = subprocess.run([
                sys.executable, str(ROOT / "tools" / "enterprise_readiness.py"),
                "template", "--case-id", "aws-private-worker", "--clouds", "aws",
                "--out", str(path),
            ], capture_output=True, text=True, check=False)
            self.assertEqual(created.returncode, 0, created.stderr)
            template = json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(template["targets"]["aws"]["target_confirmed"])
            self.assertFalse(template["reviewer"]["independent"])
            self.assertTrue(all(row["status"] == "not-run"
                                for row in template["local_checks"]["aws"]["checks"].values()))
            checked = subprocess.run([
                sys.executable, str(ROOT / "tools" / "enterprise_readiness.py"),
                "check", "--receipt", str(path),
            ], capture_output=True, text=True, check=False)
            self.assertEqual(checked.returncode, 1, checked.stderr)
            self.assertEqual(json.loads(checked.stdout)["evidence_completeness"], "incomplete")


if __name__ == "__main__":
    unittest.main()
