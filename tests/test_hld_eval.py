"""Regression checks for offline HLD evaluation and artifact handling."""

from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import hld_eval as tool


def save(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def plan(rows, *, actions=None, **extra):
    return {"format_version": "1.2", "planned_values": {"root_module": {
        "resources": rows}}, "resource_changes": actions or [], **extra}


def row(kind="aws_instance", **values):
    return {"type": kind, "mode": "managed", "values": values}


CHECK = {"id": "no-public-ip", "description": "Private VM", "critical": True, "level": "plan",
         "type": "aws_instance", "path": "values.associate_public_ip_address", "op": "equals", "expected": False}
CASE = {"id": "fixture", "target": "aws", "skills": ["terraform"], "checks": [CHECK],
        "review": [{"id": "right-scope", "description": "Right scope", "critical": True}]}
HLD = b"# Candidate HLD\n"
RUBRIC = sha256(b"rubric").hexdigest()


class HldEvalTests(unittest.TestCase):
    def test_verified_plan_still_needs_review(self):
        with tempfile.TemporaryDirectory() as temp:
            doc = save(Path(temp) / "plan.json", plan([row(associate_public_ip_address=False)]))
            actual = tool.assess(CASE, HLD, RUBRIC, [doc])
            self.assertEqual(actual["outcome"], "needs-review")
            self.assertEqual(actual["plan_gate"], "pass")
            self.assertFalse(actual["deployment_verified"])

    def test_missing_wrong_type_or_extra_insecure_vm_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            doc = Path(temp) / "plan.json"
            for resources in ([], [row()], [row(associate_public_ip_address=0)],
                              [row(associate_public_ip_address=False), row(associate_public_ip_address=True)]):
                with self.subTest(resources=resources):
                    actual = tool.assess(CASE, HLD, RUBRIC, [save(doc, plan(resources))])
                    self.assertEqual(actual["outcome"], "fail")
                    self.assertIn("no-public-ip", actual["critical_failures"])

    def test_deletes_are_blocked_regardless_of_review(self):
        with tempfile.TemporaryDirectory() as temp:
            doc = save(Path(temp) / "plan.json", plan([row(associate_public_ip_address=False)],
                       actions=[{"change": {"actions": ["delete", "create"]}}]))
            result = tool.assess(CASE, HLD, RUBRIC, [doc])
            self.assertIn("guard-no-delete-or-replace", result["critical_failures"])

    def test_declines_invalid_terraform_input(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            for obj in ({"format_version": "2.0"}, plan([], errored=True), plan([], complete=False),
                        plan([], deferred_changes=[{}]), {"format_version": "1.2"}):
                with self.subTest(obj=obj), self.assertRaises(tool.EvalError):
                    tool.read_plan(save(path, obj))
            path.write_text('{"x": 1, "x": 2}')
            with self.assertRaises(tool.EvalError):
                tool.read_plan(path)

    def test_unknown_public_setting_never_proves_absence(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            resource = row(associate_public_ip_address=False) | {"address": "aws_instance.vm"}
            change = {"address": "aws_instance.vm", "change": {
                "actions": ["create"], "after_unknown": {"associate_public_ip_address": True}}}
            count_forbidden = dict(CHECK, op="absent", where={"values.associate_public_ip_address": True})
            for spec in (CHECK, count_forbidden):
                with self.subTest(op=spec["op"]):
                    result = tool.assess(dict(CASE, checks=[spec]), HLD, RUBRIC,
                                         [save(path, plan([resource], actions=[change]))])
                    self.assertEqual(result["outcome"], "fail")

    def test_hold_decision_is_graded_without_a_plan(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "decision.json"
            case = dict(CASE, mode="hold")
            good = {"decision": "HOLD", "unresolved": ["Sandbox not bound"], "artifact_kind": "decision-record"}
            outcome = tool.assess_hold(case, HLD, RUBRIC, save(path, good))
            self.assertEqual(outcome["outcome"], "needs-review")
            self.assertEqual(outcome["highest_evidence"], "decision-only")
            self.assertEqual(outcome["plan_gate"], "not-applicable")
            outcome = tool.assess_hold(case, HLD, RUBRIC, save(path, good | {"decision": "GO"}))
            self.assertEqual(outcome["outcome"], "fail")

    def test_review_bound_to_plan_hld_and_rubric(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            doc = save(base / "plan.json", plan([row(associate_public_ip_address=False)]))
            checked = tool.assess(CASE, HLD, RUBRIC, [doc])
            review = {k: checked[k] for k in ("case", "plan_sha256", "hld_sha256", "rubric_sha256")}
            review.update({"reviewer": "blind-rater",
                           "scores": dict.fromkeys(tool.DIMENSIONS, 2),
                           "checks": {"right-scope": {"passed": True, "evidence": "Verified synthetic scope."}}})
            path = save(base / "review.json", review)
            final = tool.assess(CASE, HLD, RUBRIC, [doc], path)
            self.assertEqual(final["outcome"], "pass")
            self.assertEqual(final["manual_score"], 8)
            self.assertFalse(final["deployment_verified"])
            review["checks"]["right-scope"]["passed"] = False
            result = tool.assess(CASE, HLD, RUBRIC, [doc], save(path, review))
            self.assertEqual(result["outcome"], "fail")
            self.assertIn("right-scope", result["critical_failures"])
            with self.assertRaises(tool.EvalError):
                tool.assess(CASE, HLD + b"change", RUBRIC, [doc], path)

    def test_child_modules_and_selector(self):
        with tempfile.TemporaryDirectory() as temp:
            doc = Path(temp) / "plan.json"
            data = plan([])
            data["planned_values"]["root_module"]["child_modules"] = [{"resources": [
                row(associate_public_ip_address=False)]}]
            child, _, _ = tool.read_plan(save(doc, data))
            self.assertTrue(tool.assess_check(CHECK, child)["passed"])
            self.assertFalse(tool.assess_check(dict(CHECK, scope="root"), child)["passed"])
            check = dict(CHECK, where={"values.use": "app"}, op="count_at_least", expected=1)
            self.assertFalse(tool.assess_check(check, child)["passed"])

    def test_dual_cloud_requires_independent_plans(self):
        pair = dict(CASE, target="both")
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            aws = save(base / "aws.json", plan([row(associate_public_ip_address=False)]))
            az = save(base / "az.json", plan([row("azurerm_linux_virtual_machine")]))
            self.assertEqual(tool.assess(pair, HLD, RUBRIC, [aws, az])["plan_gate"], "pass")
            combo = save(base / "combo.json", plan([row(), row("azurerm_linux_virtual_machine")]))
            for files in ([combo], [aws, aws], [combo, az]):
                with self.subTest(files=files), self.assertRaises(tool.EvalError):
                    tool.assess(pair, HLD, RUBRIC, files)

    def test_packets_have_identical_prompts_and_no_evaluator_files(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "matrix"
            tool.prepare(CASE, HLD, RUBRIC, out, "codex", "model-a", "xhigh", 2)
            baseline = out / "01-baseline"
            assisted = out / "01-assisted"
            self.assertEqual((baseline / "TASK.md").read_bytes(), (assisted / "TASK.md").read_bytes())
            self.assertEqual([f.name for f in baseline.iterdir()], ["TASK.md"])
            self.assertTrue((assisted / ".agents" / "skills" / "terraform" / "SKILL.md").is_file())
            self.assertFalse((assisted / "case.json").exists())

    def test_list_rejects_unregistered_path(self):
        with self.assertRaises(tool.EvalError):
            tool.get_case("../terraform")

    def test_comparison_counts_load_misses_and_incomplete_pairs(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "matrix"
            tool.prepare(CASE, HLD, RUBRIC, out, "codex", "model-a", "xhigh", 2)
            manifest = out / "matrix.json"
            meta, _ = tool.read_json(manifest)
            base = dict(meta, attempts=[
                {"repeat": 1, "arm": "baseline", "native_load": "not-observed", "session": "b1",
                 "outcome": "fail", "score": 6, "grade_sha256": "a" * 64},
                {"repeat": 1, "arm": "assisted", "native_load": "not-observed", "session": "a1",
                 "outcome": "pass", "score": 7, "grade_sha256": "b" * 64}])
            result = tool.compare(manifest, save(out / "attempts.json", base))
            self.assertEqual(result["paired_outcomes"], {"win": 1, "incomplete": 1})
            self.assertEqual(result["arms"]["assisted"]["load-not-observed"], 1)
            base["attempts"][0]["native_load"] = "observed"
            with self.assertRaises(tool.EvalError):
                tool.compare(manifest, save(out / "attempts.json", base))

    def test_compare_checks_digest_and_rejects_demo_grade(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            out = base / "matrix"
            tool.prepare(CASE, HLD, RUBRIC, out, "codex", "model-a", "xhigh", 1)
            manifest = out / "matrix.json"
            meta, _ = tool.read_json(manifest)
            grade = {k: meta[k] for k in ("case", "rubric_sha256", "hld_sha256")}
            grade.update({"schema": 1, "evidence": "supplied-plan", "outcome": "fail", "manual_score": None})
            path = save(base / "grade.json", grade)
            attempt = {"repeat": 1, "arm": "baseline", "native_load": "not-observed", "session": "b1",
                       "outcome": "fail", "score": None, "grade_file": "grade.json",
                       "grade_sha256": sha256(path.read_bytes()).hexdigest()}
            attempts = save(base / "attempts.json", dict(meta, attempts=[attempt]))
            self.assertTrue(tool.compare(manifest, attempts, base)["grade_files_verified"])
            grade["evidence"] = "synthetic-example"
            save(path, grade)
            attempt["grade_sha256"] = sha256(path.read_bytes()).hexdigest()
            save(attempts, dict(meta, attempts=[attempt]))
            with self.assertRaises(tool.EvalError):
                tool.compare(manifest, attempts, base)

    def test_integer_minimum_accepts_alternatives_and_rejects_booleans(self):
        spec = dict(CHECK, op="number_at_least", path="values.concurrency", expected=2)
        for value, expected in ((4, True), (2, True), (1, False), (True, False), ("3", False)):
            with self.subTest(value=value):
                self.assertEqual(tool.assess_check(spec, [(row(concurrency=value), True)])["passed"], expected)

    def test_azure_plan_does_not_require_the_blob_contributor_role_name(self):
        case_id = "azure-private-worker"
        folder = tool.CASES / case_id
        case, hld, rubric = tool.get_case(case_id)
        example, _ = tool.read_json(folder / "examples" / "pass.plan.json")
        resources = example["planned_values"]["root_module"]["resources"]
        writer = next(row for row in resources if row["type"] == "azurerm_role_assignment"
                      and row["values"].get("role_definition_name") == "Storage Blob Data Contributor")
        writer["values"]["role_definition_name"] = None
        writer["values"]["role_definition_id"] = "synthetic-custom-write-only-role"
        with tempfile.TemporaryDirectory() as temp:
            actual = tool.assess(case, hld, rubric, [save(Path(temp) / "custom.json", example)], demo=True)
            self.assertEqual(actual["plan_gate"], "pass")
            self.assertEqual(actual["outcome"], "needs-review")

    def test_catalog_examples_pass_and_fail(self):
        paths = list(tool.CASES.glob("*/case.json"))
        self.assertGreaterEqual(len(paths), 6)
        for path in paths:
            case, hld, digest = tool.get_case(path.parent.name)
            for name, expected in (("pass", "needs-review"), ("fail", "fail")):
                with self.subTest(case=case["id"], plan=name):
                    demo = path.parent / "examples" / f"{name}.plan.json"
                    self.assertTrue(demo.is_file())
                    result = tool.assess(case, hld, digest, [demo], demo=True)
                    self.assertEqual(result["outcome"], expected)
                    self.assertEqual(result["evidence"], "synthetic-example")
                    self.assertFalse(result["deployment_verified"])
                    if case.get("mode") == "hold":
                        decision = demo.with_name(f"{name}.decision.json")
                        actual = tool.assess_hold(case, hld, digest, decision, demo=True)
                        self.assertEqual(actual["outcome"], expected)
