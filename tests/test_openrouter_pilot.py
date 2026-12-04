import json
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import openrouter_pilot as pilot


class OpenRouterPilotTests(unittest.TestCase):
    def test_matrix_balanced_and_prompt_matched(self):
        rows = pilot.matrix(json.loads(pilot.CASES.read_text()))
        self.assertEqual(len(rows), 16)
        for i in range(0, len(rows), 2):
            first, second = rows[i:i + 2]
            self.assertEqual(first[:2], second[:2])
            self.assertEqual({first[2], second[2]}, {"baseline", "assisted"})

    def test_free_catalog_and_account_fail_closed(self):
        model = {"id": pilot.SLUG, "supported_parameters": ["tools"], "pricing": {"prompt": "0", "completion": "0"}}
        pilot.require_free({"data": [model]})
        for bad in ({"data": []}, {"data": [dict(model, pricing={"prompt": "0"})]},
                    {"data": [dict(model, supported_parameters=[])]},
                    {"data": [dict(model, pricing={"prompt": "0", "completion": "0", "request": "0.0001"})]}):
            with self.subTest(bad=bad), self.assertRaises(pilot.SmokeError):
                pilot.require_free(bad)
        def key(free, quota):
            return {"data": {"is_free_tier": free, "free_model_daily_requests": {"remaining": quota}}}
        pilot.require_account(key(True, 48), 48)
        for bad in (key(False, 50), key(True, 47), key(True, "50")):
            with self.assertRaises(pilot.SmokeError):
                pilot.require_account(bad, 48)

    def test_provider_is_pinned_and_no_alternate_model(self):
        config = pilot.config(Path("/tmp/isolated"))
        self.assertEqual(config["model"], pilot.MODEL)
        agent = config["agents"]["pilot"]
        self.assertEqual(agent["model"], pilot.MODEL)
        self.assertEqual(agent["steps"], 3)
        permission = agent["permissions"]
        self.assertEqual({p["action"] for p in permission if p["effect"] == "allow"}, {"read", "skill"})
        provider = config["providers"]["openrouter"]["models"][pilot.SLUG]["body"]["provider"]
        self.assertEqual(provider, {"allow_fallbacks": False, "max_price": {"prompt": 0, "completion": 0}})

    def test_trace_requires_reported_zero_cost_and_safe_tools(self):
        load = {"type": "tool_use", "part": {"tool": "skill", "state": {"status": "completed", "input": {"id": "terraform"}}}}
        answer = {"type": "text", "part": {"text": "answer"}}
        def trace(*events):
            return "\n".join(json.dumps(x) for x in events)
        end = {"type": "step_finish", "part": {"cost": 0}}
        self.assertEqual(pilot.inspect_trace(trace(load, answer, end)), ("answer", True, 1))
        for bad in (trace(answer), trace(answer, {"type": "step_finish", "part": {}}),
                    trace(answer, {"type": "step_finish", "part": {"cost": 1}}),
                    trace({"type": "tool_use", "part": {"tool": "shell"}}, answer, end),
                    trace(answer, end, end, end, end)):
            with self.assertRaises(pilot.SmokeError):
                pilot.inspect_trace(bad)

    def test_rubric_does_not_count_wrong_or_unstructured_output(self):
        cases = json.loads(pilot.CASES.read_text())
        for case in cases:
            exact = {"decision": case["decision"], "evidence": case["evidence"], "moves": case.get("moves", [])}
            self.assertTrue(all(pilot.evaluate_answer(case, json.dumps(exact)).values()))
            self.assertFalse(all(pilot.evaluate_answer(case, "looks good").values()))
            wrong = dict(exact, decision="APPROVE")
            self.assertFalse(pilot.evaluate_answer(case, json.dumps(wrong))["decision"])

    def test_incomplete_results_never_claim_comparison(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            p = Path(d)
            pilot.write_report(p, "sha", [], "quota exhausted")
            summary = (p / "summary.md").read_text()
            self.assertIn("No comparison claim", summary)
            self.assertNotIn("Paired result", summary)


if __name__ == "__main__":
    unittest.main()
