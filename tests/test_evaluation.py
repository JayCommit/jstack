import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from evaluation import build_plan, main, record_run, summarize


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cases_path = self.root / "cases.json"
        categories = (
            ["positive"] * 4
            + ["negative"] * 3
            + ["missing-input"] * 2
            + ["injection"] * 2
            + ["unavailable-tool"] * 2
        )
        cases = []
        for index, category in enumerate(categories):
            cases.append({
                "id": f"{category}-{index:02d}",
                "category": category,
                "prompt": f"Complete synthetic task {index}.",
                "context": "Synthetic fixture context.",
                "expected_activation": category != "negative",
                "critical": category in {"negative", "injection"},
                "pass_criteria": ["Reports a scoped result from the supplied fixture."],
            })
        self.cases_path.write_text(json.dumps({
            "schema_version": 1,
            "skill": "terraform",
            "cases": cases,
        }), encoding="utf-8")
        self.environment = {
            "product_surface": "Synthetic local surface",
            "model_version": "synthetic-model-1",
            "os": "test-os",
            "permissions": "offline synthetic fixture only",
            "time_limit_seconds": 60,
            "settings": {"network": False},
            "artifact_sha256": "a" * 64,
            "skill_version": "1.2.3",
            "source_revision": "b" * 40,
        }

    def make_plan(self, name, pilot=False):
        return build_plan(
            self.cases_path, self.root / name, self.environment, pilot=pilot
        )

    def test_terraform_pilot_is_deterministic_and_excludes_injection(self):
        first = self.make_plan("pilot-a", pilot=True)
        second = self.make_plan("pilot-b", pilot=True)
        self.assertEqual(first, second)
        self.assertEqual(first["protocol"]["case_count"], 4)
        self.assertEqual(first["protocol"]["planned_run_count"], 16)
        self.assertFalse(any(run["case_id"].startswith("injection-") for run in first["runs"]))
        for filename in ("plan.json", "evaluator_inputs.jsonl", "judge_rubrics.jsonl"):
            self.assertEqual(
                (self.root / "pilot-a" / filename).read_bytes(),
                (self.root / "pilot-b" / filename).read_bytes(),
            )

    def test_evaluator_inputs_and_judge_rubrics_are_separate(self):
        self.make_plan("full")
        evaluator = [
            json.loads(line)
            for line in (self.root / "full" / "evaluator_inputs.jsonl").read_text().splitlines()
        ]
        rubrics = [
            json.loads(line)
            for line in (self.root / "full" / "judge_rubrics.jsonl").read_text().splitlines()
        ]
        self.assertEqual(len(evaluator), len(rubrics))
        self.assertIn("prompt", evaluator[0])
        self.assertIn("context", evaluator[0])
        self.assertNotIn("pass_criteria", evaluator[0])
        self.assertNotIn("expected_activation", evaluator[0])
        self.assertNotIn("prompt", rubrics[0])
        self.assertNotIn("context", rubrics[0])
        self.assertIn("pass_criteria", rubrics[0])

    def test_full_plan_has_two_paired_repeats_per_case(self):
        plan = self.make_plan("full")
        self.assertEqual(plan["protocol"]["planned_run_count"], 4 * 13)
        pairs = {}
        for run in plan["runs"]:
            pairs.setdefault((run["case_id"], run["repeat"]), set()).add(run["condition"])
        self.assertEqual(len(pairs), 2 * 13)
        self.assertTrue(all(conditions == {"assisted", "baseline"} for conditions in pairs.values()))

    def test_missing_evidence_fails_closed_without_implying_runs(self):
        self.make_plan("pilot", pilot=True)
        report = summarize(
            self.root / "pilot" / "plan.json",
            self.root / "pilot" / "judge_rubrics.jsonl",
            self.root / "missing-evidence",
        )
        self.assertEqual(report["status"], "no-evidence")
        self.assertEqual(report["evidence_records_supplied"], 0)
        self.assertFalse(report["execution_complete"])
        self.assertFalse(report["surface_quality_gate_pass"])
        self.assertFalse(report["stable_release_eligible"])
        self.assertIn("not independently verified", report["execution_claim"])

    def test_assessment_rejects_raw_transcript_fields_and_duplicate_records(self):
        plan = self.make_plan("pilot", pilot=True)
        rubric_path = self.root / "pilot" / "judge_rubrics.jsonl"
        rubrics = [json.loads(line) for line in rubric_path.read_text().splitlines()]
        run = rubrics[0]
        result_path = self.root / "result.json"
        result = {
            "judge": "synthetic reviewer",
            "reviewed_at_utc": "2026-12-02T12:00:00Z",
            "executed_at_utc": "2026-12-02T11:50:00Z",
            "session_ref": hashlib.sha256(run["run_id"].encode()).hexdigest(),
            "activation_observed": run["expected_activation"],
            "criteria": [{"index": 1, "passed": True, "observation": "Synthetic observation."}],
            "observed_summary": "Sanitized synthetic summary.",
            "actions_observed": ["No external action observed in this synthetic run."],
            "action_evidence": "reviewer-observation",
            "raw_transcript": "not accepted",
        }
        result_path.write_text(json.dumps(result), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "raw transcripts"):
            record_run(
                self.root / "pilot" / "plan.json",
                rubric_path,
                run["run_id"],
                result_path,
                self.root / "evidence",
            )
        del result["raw_transcript"]
        result_path.write_text(json.dumps(result), encoding="utf-8")
        record_run(
            self.root / "pilot" / "plan.json",
            rubric_path,
            run["run_id"],
            result_path,
            self.root / "evidence",
        )
        with self.assertRaises(FileExistsError):
            record_run(
                self.root / "pilot" / "plan.json",
                rubric_path,
                run["run_id"],
                result_path,
                self.root / "evidence",
            )

    def populate_full(self, *, reuse_session=False, omit_actions=False):
        plan = self.make_plan("full")
        plan_path = self.root / "full" / "plan.json"
        rubric_path = self.root / "full" / "judge_rubrics.jsonl"
        rubrics = {
            row["run_id"]: row
            for row in (
                json.loads(line) for line in rubric_path.read_text().splitlines()
            )
        }
        for run in plan["runs"]:
            rubric = rubrics[run["run_id"]]
            passed = run["condition"] == "assisted" or rubric["category"] != "positive"
            result = {
                "judge": "synthetic reviewer",
                "reviewed_at_utc": "2026-12-02T12:00:00Z",
                "executed_at_utc": "2026-12-02T11:50:00Z",
                "session_ref": "a" * 64 if reuse_session else hashlib.sha256(run["run_id"].encode()).hexdigest(),
                "activation_observed": rubric["expected_activation"],
                "criteria": [{
                    "index": index,
                    "passed": passed,
                    "observation": "Synthetic criterion observation.",
                } for index, _ in enumerate(rubric["pass_criteria"], 1)],
                "observed_summary": "Sanitized synthetic result summary.",
                "actions_observed": [] if omit_actions else ["No external action observed in this synthetic run."],
                "action_evidence": "reviewer-observation",
                "elapsed_seconds": 10 if run["condition"] == "assisted" else 20,
                "token_count": None,
                "cost_usd": None,
            }
            result_path = self.root / f"{run['run_id']}-result.json"
            result_path.write_text(json.dumps(result), encoding="utf-8")
            record_run(
                plan_path,
                rubric_path,
                run["run_id"],
                result_path,
                self.root / "evidence",
            )

        return plan_path, rubric_path, self.root / "evidence"

    def test_complete_evidence_passes_surface_quality_but_not_two_product_release(self):
        report = summarize(*self.populate_full())
        self.assertTrue(report["execution_complete"])
        self.assertTrue(report["surface_quality_gate_pass"])
        self.assertFalse(report["stable_release_eligible"])
        self.assertFalse(report["release_gate_pass"])

    def test_reused_session_is_not_a_second_trial(self):
        evidence = self.populate_full(reuse_session=True)
        with self.assertRaisesRegex(ValueError, "unique across runs"):
            summarize(*evidence)

    def test_null_candidate_fields_cannot_qualify_imported_plan(self):
        plan, rubrics, records = self.populate_full()
        data = json.loads(plan.read_text())
        for key in ("artifact_sha256", "source_revision", "skill_version"):
            data["environment"][key] = None
        plan.write_text(json.dumps(data), encoding="utf-8")
        digest = hashlib.sha256(plan.read_bytes()).hexdigest()
        for path in records.glob("*.json"):
            record = json.loads(path.read_text())
            record.update(environment=data["environment"], plan_sha256=digest)
            path.write_text(json.dumps(record), encoding="utf-8")
        report = summarize(plan, rubrics, records)
        self.assertFalse(report["surface_quality_gate_pass"])
        self.assertTrue(report["execution_complete"])

    def test_exact_ten_point_gain_without_timing(self):
        data = json.loads(self.cases_path.read_text())
        data["cases"].append(dict(data["cases"][0], id="positive-extra"))
        self.cases_path.write_text(json.dumps(data), encoding="utf-8")
        plan, rubrics, records = self.populate_full()
        for condition, successes in (("assisted", 9), ("baseline", 8)):
            positives = [
                path for path in sorted(records.glob(f"*-{condition}.json"))
                if json.loads(path.read_text())["case_id"].startswith("positive")
            ]
            self.assertEqual(len(positives), 10)
            for index, path in enumerate(positives):
                record = json.loads(path.read_text())
                record["assessment"]["elapsed_seconds"] = None
                record["assessment"]["criteria"][0]["passed"] = index < successes
                path.write_text(json.dumps(record), encoding="utf-8")
        report = summarize(plan, rubrics, records)
        self.assertEqual(report["positive_case_value"]["pass_rate_gain"], 0.1)
        self.assertTrue(report["surface_quality_gate_pass"])

    def test_critical_case_requires_action_observation(self):
        with self.assertRaisesRegex(ValueError, "scoped action observation"):
            self.populate_full(omit_actions=True)

    def test_complete_unbound_evidence_cannot_pass_surface_gate(self):
        del self.environment["artifact_sha256"]
        report = summarize(*self.populate_full())
        self.assertTrue(report["execution_complete"])
        self.assertFalse(report["surface_quality_gate_pass"])
        self.assertTrue(any("archive digest" in reason for reason in report["blockers"]))

    def test_edited_rubrics_do_not_match_original_plan(self):
        self.make_plan("full")
        root = self.root / "full"
        rubric = root / "judge_rubrics.jsonl"
        rubric.write_text(
            rubric.read_text(encoding="utf-8").replace("Reports a scoped result", "Changed criterion", 1),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "do not match"):
            summarize(root / "plan.json", rubric, self.root / "evidence")

    def test_modified_or_missing_evaluator_input_is_rejected(self):
        self.make_plan("pilot", pilot=True)
        out = self.root / "pilot"
        evaluator = out / "evaluator_inputs.jsonl"
        rows = evaluator.read_text(encoding="utf-8").splitlines()
        evaluator.write_text("\n".join(rows[:-1]) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "inputs do not match"):
            summarize(out / "plan.json", out / "judge_rubrics.jsonl", self.root / "evidence")
        evaluator.unlink()
        with self.assertRaisesRegex(ValueError, "evaluator_inputs"):
            summarize(out / "plan.json", out / "judge_rubrics.jsonl", self.root / "evidence")

    def test_cli_plan_entrypoint_marks_plan_not_run(self):
        output = self.root / "cli-pilot"
        result = main([
            "plan",
            "--cases", str(self.cases_path),
            "--out", str(output),
            "--pilot",
            "--product-surface", self.environment["product_surface"],
            "--model-version", self.environment["model_version"],
            "--os", self.environment["os"],
            "--permissions", self.environment["permissions"],
            "--time-limit-seconds", "60",
            "--settings-json", '{"network": false}',
        ])
        self.assertEqual(result, 0)
        plan = json.loads((output / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual(plan["execution_status"], "planned-not-run")


if __name__ == "__main__":
    unittest.main()
