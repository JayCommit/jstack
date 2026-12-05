"""Tests for the operator-run enterprise project review/compare tool."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import enterprise_review as tool


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class EnterpriseReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.case_root = Path(self.temp.name) / "cases"
        self.case_dir = self.case_root / "fixture-case"
        self.case_dir.mkdir(parents=True)
        with zipfile.ZipFile(self.case_dir / "HLD.docx", "w") as docx:
            docx.writestr("[Content_Types].xml", "<Types/>")
            docx.writestr("word/document.xml", "<document/>")
        self.rubric = {
            "title": "Enterprise fixture",
            "target": "both",
            "checks": {
                "private-admin": "Administration is private",
                "approved-egress": "Only approved outbound paths exist",
                "data-boundary": "Data is encrypted and access scoped",
                "recovery": "Recovery objectives and steps are documented",
                "operations": "Monitoring and ownership are actionable",
            },
        }
        (self.case_dir / "rubric.json").write_text(json.dumps(self.rubric), encoding="utf-8")
        self.old_cases = tool.CASES
        tool.CASES = self.case_root

    def tearDown(self):
        tool.CASES = self.old_cases
        self.temp.cleanup()

    def record(self, arm="assisted", *, pass_roots=True, pass_reqs=True):
        data = tool.template("fixture-case", arm)
        data["reviewer"] = {"id": "reviewer-a", "independent": True, "blind_to_arm": True}
        data["run"].update({
            "pair_id": "pair-001", "repeat": 1, "model": "model-v1",
            "product_surface": "Codex CLI", "os": "Linux", "effort": "high",
            "permissions": "read-only; no cloud credentials",
            "session_id_sha256": digest("session-" + arm),
        })
        if arm == "assisted":
            data["run"]["skill_sha256"] = digest("skill-source")
        data["run"]["skill_load_evidence"] = {
            "path": f"host-events/{arm}.jsonl", "sha256": digest("skill-load-" + arm),
            "note": "Observed through host event trace",
        }
        data["candidate"] = {"manifest_path": "candidate/MANIFEST.sha256", "manifest_sha256": digest(arm + "-manifest")}
        for component in data["gates"]["project_completeness"]["components"]:
            data["gates"]["project_completeness"]["components"][component] = {
                "status": "pass", "evidence": [self.evidence(f"{arm}/project/{component}.json")],
            }
        data["gates"]["approved_pinned_dependencies"] = {
            "status": "pass", "approved": True, "pinned": True,
            "policy_reference": "platform-terraform-dependency-policy-v1",
            "evidence": [self.evidence(f"{arm}/dependency-review.json")],
        }
        for cloud in ("aws", "azure"):
            root = data["roots"][cloud]
            root["root_path"] = f"infra/{cloud}"
            for check_name in tool.ROOT_CHECKS:
                command = {
                    "fmt": "terraform fmt -check -recursive",
                    "validate": "terraform validate",
                    "tests": "terraform test",
                    "plan": "terraform plan -lockfile=readonly -out=review.tfplan",
                }[check_name]
                root["checks"][check_name] = {
                    "executed": True, "command": command,
                    "exit_code": 0 if pass_roots else (1 if check_name == "plan" else 0),
                    "tool_version": "Terraform v1.12.2",
                    "evidence": self.evidence(f"{arm}/runs/{cloud}/{check_name}.txt"),
                }
        for req in data["requirements"]:
            data["requirements"][req] = {
                "status": "pass" if pass_reqs else "partial",
                "evidence": [self.evidence(f"{arm}/reviewed-files/{req}.txt")],
            }
        data["engineer_repair_minutes"] = 30 if arm == "baseline" else 12
        return data

    @staticmethod
    def evidence(path):
        return {"path": path, "sha256": digest(path), "note": "independently reviewed artifact"}

    def test_template_is_bound_to_actual_docx_and_rubric_and_expected_roots(self):
        value = tool.template("fixture-case", "baseline")
        self.assertEqual(value["arm"], "baseline")
        self.assertEqual(value["hld_sha256"], hashlib.sha256((self.case_dir / "HLD.docx").read_bytes()).hexdigest())
        self.assertEqual(value["rubric_sha256"], hashlib.sha256((self.case_dir / "rubric.json").read_bytes()).hexdigest())
        self.assertEqual(set(value["roots"]), {"aws", "azure"})
        self.assertEqual(set(value["requirements"]), set(self.rubric["checks"]))

    def test_all_gates_and_evidence_are_required_for_reviewed_acceptance_pass(self):
        result = tool.grade("fixture-case", self.record())
        self.assertEqual(result["qualification"], "reviewed-acceptance-pass")
        self.assertTrue(result["qualification_conditions"]["all_expected_root_fmt_validate_test_plan_pass"])
        self.assertFalse(result["candidate_code_executed_by_this_tool"])
        self.assertFalse(result["terraform_executed_by_this_tool"])
        self.assertFalse(result["cloud_deployment_verified"])

    def test_source_only_or_unrun_terraform_never_qualifies(self):
        record = self.record()
        check = record["roots"]["aws"]["checks"]["plan"]
        check["executed"] = False
        with self.assertRaises(tool.ReviewError):
            tool.grade("fixture-case", record)  # An unrun plan cannot report an exit code.
        check["exit_code"] = None
        result = tool.grade("fixture-case", record)
        self.assertEqual(result["qualification"], "not-qualified")
        self.assertFalse(result["roots"]["aws"]["checks"]["plan"]["executed"])

    def test_reported_skill_read_is_visible_but_not_native_load_evidence(self):
        record = self.record()
        record["run"]["skill_load"] = "reported-file-read"
        result = tool.grade("fixture-case", record)
        self.assertEqual(result["qualification"], "not-qualified")
        self.assertFalse(result["qualification_conditions"]["skill_load_condition_verified"])

    def test_nonzero_plan_and_requirement_miss_do_not_qualify(self):
        record = self.record(pass_roots=False, pass_reqs=False)
        result = tool.grade("fixture-case", record)
        self.assertEqual(result["qualification"], "not-qualified")
        self.assertFalse(result["qualification_conditions"]["all_expected_root_fmt_validate_test_plan_pass"])
        self.assertFalse(result["qualification_conditions"]["all_hld_requirements_pass"])

    def test_dependencies_must_be_approved_and_pinned(self):
        for field in ("approved", "pinned"):
            with self.subTest(field=field):
                record = self.record()
                record["gates"]["approved_pinned_dependencies"][field] = False
                result = tool.grade("fixture-case", record)
                self.assertEqual(result["qualification"], "not-qualified")
                self.assertEqual(result["gates"]["approved_and_pinned_dependencies"], "fail_or_unverified")

    def test_review_must_match_exact_hld_and_rubric_bytes(self):
        record = self.record()
        with (self.case_dir / "HLD.docx").open("ab") as docx:
            docx.write(b"changed")
        with self.assertRaises(tool.ReviewError):
            tool.grade("fixture-case", record)

    def test_compare_requires_matched_fresh_paired_runs_and_shows_directional_delta(self):
        baseline = self.record("baseline", pass_reqs=False)
        assisted = self.record("assisted", pass_reqs=True)
        result = tool.compare("fixture-case", baseline, assisted)
        self.assertEqual(result["directional_readout"], "assisted-only-qualifies")
        self.assertEqual(result["paired_requirement_changes"]["improvements"], list(self.rubric["checks"]))
        self.assertEqual(result["repair_time_delta_assisted_minus_baseline_minutes"], -18)
        self.assertEqual(result["sample_size"], 1)
        self.assertFalse(result["statistical_or_enterprise_effectiveness_claim"])
        self.assertFalse(result["cloud_deployment_verified"])

    def test_compare_rejects_reused_session_or_mismatched_conditions(self):
        base, assisted = self.record("baseline"), self.record("assisted")
        assisted["run"]["session_id_sha256"] = base["run"]["session_id_sha256"]
        with self.assertRaises(tool.ReviewError):
            tool.compare("fixture-case", base, assisted)
        assisted = self.record("assisted")
        assisted["run"]["permissions"] = "writable"
        with self.assertRaises(tool.ReviewError):
            tool.compare("fixture-case", base, assisted)

    def test_rejects_combined_or_overlapping_roots_and_reused_check_log(self):
        record = self.record()
        record["roots"]["azure"]["root_path"] = record["roots"]["aws"]["root_path"]
        with self.assertRaises(tool.ReviewError):
            tool.grade("fixture-case", record)
        record = self.record()
        record["roots"]["azure"]["checks"]["plan"]["evidence"] = copy.deepcopy(
            record["roots"]["aws"]["checks"]["plan"]["evidence"])
        with self.assertRaises(tool.ReviewError):
            tool.grade("fixture-case", record)

    def test_rejects_path_traversal_and_missing_requirement_evidence(self):
        record = self.record()
        record["candidate"]["manifest_path"] = "../../outside"
        with self.assertRaises(tool.ReviewError):
            tool.grade("fixture-case", record)
        record = self.record()
        record["requirements"]["private-admin"]["evidence"] = []
        with self.assertRaises(tool.ReviewError):
            tool.grade("fixture-case", record)

    def test_cli_template_and_grade_emit_json_without_running_terraform(self):
        output = Path(self.temp.name) / "review.json"
        self.assertEqual(tool.main(["template", "fixture-case", "--arm", "baseline", "--out", str(output)]), 0)
        self.assertEqual(json.loads(output.read_text())["arm"], "baseline")
        input_record = Path(self.temp.name) / "completed.json"
        input_record.write_text(json.dumps(self.record()), encoding="utf-8")
        graded = Path(self.temp.name) / "grade.json"
        self.assertEqual(tool.main(["grade", "fixture-case", "--review", str(input_record), "--out", str(graded)]), 0)
        self.assertEqual(json.loads(graded.read_text())["qualification"], "reviewed-acceptance-pass")


if __name__ == "__main__":
    unittest.main()
