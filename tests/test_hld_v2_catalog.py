"""Check realism-case contracts without running a model or a cloud operation."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import hld_eval
import hld_archive_preflight
import hld_generate
import hld_trace

V2 = (
    "aws-private-worker-v2", "azure-private-worker-v2", "dual-cloud-independent-v2",
    "aws-lambda-sqs-private-v2", "terraform-state-safe-change-v2", "hold-missing-boundaries-v2",
)


class RealWorldCatalogTests(unittest.TestCase):
    def test_every_v2_hld_has_trace_and_positive_negative_grader_controls(self):
        for slug in V2:
            with self.subTest(slug=slug):
                case, hld, digest = hld_eval.get_case(slug)
                self.assertTrue(hld_trace.request_rows(hld))
                fixture = hld_eval.CASES / slug / "examples"
                if case.get("mode") == "hold":
                    def assess(kind):
                        return hld_eval.assess_hold(case, hld, digest, fixture / f"{kind}.decision.json", demo=True)
                else:
                    def assess(kind):
                        return hld_eval.assess(case, hld, digest, [fixture / f"{kind}.plan.json"], demo=True)
                positive, negative = assess("pass"), assess("fail")
                self.assertEqual(positive["outcome"], "needs-review")
                self.assertEqual(negative["outcome"], "fail")
                self.assertEqual(positive["evidence"], "synthetic-example")
                self.assertFalse(positive["deployment_verified"])

    def test_generation_contract_retains_application_and_decision_boundaries(self):
        self.assertEqual(hld_generate.safe_output_path("src/handler.py", "aws", V2[3]).as_posix(),
                         "src/handler.py")
        self.assertIn("only decision.json", hld_generate.build_prompt("task", "both", V2[5]))
        with self.assertRaises(hld_generate.GenerateError):
            hld_generate.safe_output_path("src/handler.py", "aws", V2[0])

    def test_v2_intake_is_not_instructed_to_choose_both_clouds(self):
        case, hld, digest = hld_eval.get_case(V2[5])
        with tempfile.TemporaryDirectory() as root:
            matrix = Path(root) / "matrix"
            hld_eval.prepare(case, hld, digest, matrix, "codex", "test-model", "xhigh", 1)
            baseline = (matrix / "01-baseline" / "TASK.md").read_bytes()
            assisted = (matrix / "01-assisted" / "TASK.md").read_bytes()
            self.assertEqual(baseline, assisted)
            self.assertTrue(baseline.startswith(b"Assess the supplied HLD intake."))
            self.assertTrue(baseline.endswith(hld))
            self.assertNotIn(b"for the both target", baseline)

    def test_archive_topology_examples_use_the_real_offline_gate(self):
        fixture = hld_eval.CASES / V2[2] / "examples"
        for filename, decision in (("reachable", "review-required"), ("unreachable", "HOLD")):
            with self.subTest(name=filename):
                record, _ = hld_eval.read_json(fixture / f"{filename}.topology.json")
                result = hld_archive_preflight.evaluate(record)
                self.assertEqual(result["decision"], decision)
                self.assertFalse(result["live_path_verified"])
                self.assertFalse(result["deployment_authorized"])
