"""Offline checks of the staged build, evidence, and guardrails."""

from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import openrouter_project as project


def reply(stage):
    result = {}
    for k, rule in stage["fields"].items():
        if rule == "note":
            result[k] = "Synthetic work product for the prescribed review stage."
        elif rule == "slug":
            result[k] = "jstack-worker"
        else:
            result[k] = rule[0]
    result.update(project.GATES.get(stage["skill"], {}))
    return result


def events(name, *, cost=0, tool="skill", loaded="completed"):
    return "\n".join(json.dumps(e) for e in [
        {"type": "tool_use", "part": {"tool": tool, "state": {"input": {"id": name}, "status": loaded}}},
        {"type": "text", "part": {"text": "{}"}},
        {"type": "step_finish", "part": {"cost": cost}},
    ])


class ProjectTests(unittest.TestCase):
    def test_order_and_catalog_coverage(self):
        stages = project.load_stages()
        self.assertEqual(tuple(x["skill"] for x in stages), project.ORDER)
        self.assertEqual(len(stages), 9)

    def test_native_skill_gate_and_trace_cost(self):
        self.assertEqual(project.parse_events(events("terraform"), "terraform"), ("{}", 1))
        for transcript in (events("aws-workload-design"), events("terraform", cost=.001),
                           events("terraform", tool="bash"), events("terraform", loaded="error")):
            with self.subTest(transcript=transcript), self.assertRaises(project.SmokeError):
                project.parse_events(transcript, "terraform")
        with self.assertRaises(project.SmokeError):
            project.parse_events(events("terraform").replace('"cost": 0', '"cost": null'), "terraform")

    def test_work_product_validates_cross_field_and_safety_gates(self):
        stages = {row["skill"]: row for row in project.load_stages()}
        aws = stages["aws-workload-design"]
        for patch in ({"visibility": 31, "timeout": 20}, {"timeout": True}, {"failure_mode": "retry-entire-batch"}):
            with self.subTest(patch=patch), self.assertRaises(project.SmokeError):
                project.assess(aws, json.dumps(reply(aws) | patch))
        release = stages["cloud-rollout-readiness"]
        with self.assertRaises(project.SmokeError):
            project.assess(release, json.dumps(reply(release) | {"decision": "GO"}))
        infra = stages["terraform"]
        with self.assertRaises(project.SmokeError):
            project.assess(infra, json.dumps(reply(infra) | {"prefix": "${file(\"/etc/passwd\")}"}))

    def test_nine_handoffs_build_real_project_and_feed_rollout_evidence(self):
        stages = project.load_stages()
        seen = []

        def fake(stage, handoff, checks):
            self.assertEqual(list(handoff), seen)
            seen.append(stage["skill"])
            if stage["skill"] == "cloud-rollout-readiness":
                self.assertEqual(checks, {"terraform_validate": "passed"})
                self.assertEqual(handoff["terraform"]["prefix"], "jstack-worker")
            return json.dumps(reply(stage)), 2

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            rows, checks, stopped = project.run_pipeline(
                stages, out, fake, lambda _p: {"terraform_validate": "passed"})
            self.assertIsNone(stopped)
            self.assertEqual(seen, list(project.ORDER))
            self.assertTrue(all(row["skill_loaded"] and row["status"] == "accepted" for row in rows))
            values = json.loads((out / "project" / "terraform.tfvars.json").read_text())
            self.assertEqual(values["timeout"], 5)
            self.assertEqual(values["oldest_seconds"], 60)
            self.assertEqual(values["region"], "eu-west-2")
            with zipfile.ZipFile(out / "project" / "worker.zip") as archive:
                self.assertEqual(archive.namelist(), ["handler.py"])
                self.assertEqual(archive.read("handler.py"), (project.FIXTURE / "handler.py").read_bytes())
            result = json.loads((out / "project" / "specialist-handoff.json").read_text())
            self.assertEqual(result["cloud-rollout-readiness"]["decision"], "HOLD")
            with redirect_stdout(io.StringIO()):
                project.write_report(out, "test", rows, checks, stopped, stages)
            report = json.loads((out / "project-report.json").read_text())
            self.assertEqual(report["accepted"], 9)
            self.assertNotIn("Synthetic work product", (out / "summary.md").read_text())

    def test_fails_closed_without_installing_downstream_skills(self):
        seen = []

        def fail(stage, _handoff, _checks):
            seen.append(stage["skill"])
            raise project.SmokeError("Expected native skill load not observed")

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            rows, checks, stopped = project.run_pipeline(project.load_stages(), out, fail, self.fail)
            self.assertEqual(seen, ["cloud-workload-delivery"])
            self.assertEqual(rows[-1]["status"], "failed")
            self.assertFalse(rows[-1]["skill_loaded"])
            self.assertEqual(checks, {})
            self.assertIn("not observed", stopped)
            self.assertFalse((out / "project").exists())

    def test_live_execution_uses_price_gate_not_account_quota_preflight(self):
        stage = project.load_stages()[0]
        with patch.object(project.pilot, "get_openrouter", return_value={}) as api, \
                patch.object(project.pilot, "require_free") as price, \
                patch.object(project, "run_stage", return_value=("{}", 2)) as run:
            execute = project.live_executor("opencode", "fake")
            self.assertEqual(execute(stage, {}, {}), ("{}", 2))
            api.assert_called_once_with("/models", "fake")
            price.assert_called_once_with({})
            run.assert_called_once_with("opencode", stage, {}, {}, "fake")
            price.side_effect = project.SmokeError("Model is not free")
            with self.assertRaises(project.SmokeError):
                execute(stage, {}, {})
            self.assertEqual(run.call_count, 1)

    def test_partial_artifact_keeps_accepted_handoffs_only(self):
        stages = project.load_stages()

        def short_run(stage, _handoff, _checks):
            if stage is not stages[0]:
                raise project.SmokeError("Provider stopped")
            return json.dumps(reply(stage)), 2

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            rows, _, stopped = project.run_pipeline(stages, out, short_run, self.fail)
            self.assertEqual(stopped, "Provider stopped")
            self.assertEqual(len(rows), 2)
            data = json.loads((out / "partial-handoff.json").read_text())
            self.assertEqual(list(data), [stages[0]["skill"]])
            self.assertFalse((out / "aws-project.zip").exists())

    def test_worker_passes_valid_message_and_reports_only_bad_ids(self):
        spec = importlib.util.spec_from_file_location("fixture_handler", project.FIXTURE / "handler.py")
        worker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(worker)
        logs = io.StringIO()
        records = [{"messageId": "good", "body": '{"event_type":" JOB_OK "}'},
                   {"messageId": "bad", "body": '{"event_type":[]}'},
                   {"messageId": "malformed", "body": "{"}]
        with redirect_stdout(logs):
            result = worker.handler({"Records": records}, None)
        self.assertEqual(result["batchItemFailures"], [{"itemIdentifier": "bad"}, {"itemIdentifier": "malformed"}])
        self.assertEqual(json.loads(logs.getvalue()), {"event_type": "job_ok", "result": "accepted"})

    @unittest.skipUnless(os.environ.get("JSTACK_TEST_TERRAFORM"), "requires pinned Terraform and provider registry")
    def test_terraform_provider_mock_contract(self):
        stages = project.load_stages()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "project"
            project.build_bundle(path, {s["skill"]: reply(s) for s in stages})
            check = project.check_project(path, os.environ["JSTACK_TEST_TERRAFORM"])
            self.assertEqual(check, {"terraform_validate": "passed",
                                     "positive_and_negative_mock_plans": "passed", "aws_deploy": "not run"})
