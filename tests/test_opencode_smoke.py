"""Regression checks for pricing and skill evidence without hosted inference."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from opencode_smoke import SmokeError, _require_zero_prices, extract_evidence


class OpenCodeSmokeTests(unittest.TestCase):
    def test_prices_fail_closed(self):
        def model(input_price=0, output_price=0, cache=None):
            input_rate = {"price": input_price}
            if cache is not None:
                input_rate["cache"] = cache
            return {"cost": {"text": {"input": input_rate, "output": {"price": output_price}}}}

        _require_zero_prices(model(cache={"read": 0}))
        for invalid in ({}, model(False), model(output_price=0.01), model(cache={"write": 1})):
            with self.subTest(model=invalid), self.assertRaises(SmokeError):
                _require_zero_prices(invalid)

    def test_answer_requires_separate_tool_evidence(self):
        answer = json.dumps({"type": "text", "part": {"text": "I loaded Terraform."}})
        use = {"type": "tool_use", "part": {"tool": "skill", "state": {
            "input": {"id": "terraform"}, "status": "completed",
        }}}
        self.assertEqual(extract_evidence(answer, "terraform"), ("I loaded Terraform.", False))
        trace = json.dumps(use) + "\n" + answer
        self.assertTrue(extract_evidence(trace, "terraform")[1])
        self.assertFalse(extract_evidence(trace, "aws-workload-design")[1])

    def test_provider_error_or_nonzero_cost_invalidates_answer(self):
        answer = json.dumps({"type": "text", "part": {"text": "Partial answer"}})
        for event in ({"type": "error"}, {"type": "step_finish", "part": {"cost": 0.01}}):
            with self.subTest(event=event), self.assertRaises(SmokeError):
                extract_evidence(answer + "\n" + json.dumps(event), "terraform")
