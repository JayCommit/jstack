import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import hld_generate as generate


def skill_hash(path):
    digest = hashlib.sha256()
    for entry in sorted(path.rglob("*")):
        if entry.is_file():
            digest.update(entry.relative_to(path).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(entry.read_bytes()).digest())
    return digest.hexdigest()


class HldGenerateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.matrix_dir = self.root / "matrix"
        self.matrix_dir.mkdir()
        self.task = "Translate this synthetic HLD into a safe Terraform proposal.\n"
        task_bytes = self.task.encode()
        for arm in ("baseline", "assisted"):
            run = self.matrix_dir / f"01-{arm}"
            run.mkdir()
            (run / "TASK.md").write_bytes(task_bytes)
        skill_dir = self.matrix_dir / "01-assisted" / ".agents" / "skills" / "terraform"
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text("Use a plan-first, review-only workflow.\n", encoding="utf-8")
        self.matrix = {
            "schema": 1,
            "case": "synthetic-hld",
            "target": "aws",
            "host": "codex",
            "model": "gpt-6-luna",
            "effort": "xhigh",
            "revision": "a" * 40,
            "hld_sha256": "b" * 64,
            "prompt_sha256": hashlib.sha256(task_bytes).hexdigest(),
            "rubric_sha256": "c" * 64,
            "expected_skills": {"terraform": skill_hash(skill_dir)},
            "planned_sessions": 2,
        }
        (self.matrix_dir / "matrix.json").write_text(json.dumps(self.matrix), encoding="utf-8")

    def response(self, files=None, **extra):
        response = {"schema_version": 1, "files": files or [{"path": "main.tf", "content": "terraform {}\n"}]}
        response.update(extra)
        return json.dumps(response)

    def test_assisted_run_materializes_only_allowed_files_and_sanitized_metadata(self):
        trace = "d" * 64
        with patch.object(generate, "run_codex", return_value=(
            self.response(), {"terraform"}, trace, "thread_12345678"
        )):
            summary = generate.generate(self.matrix_dir, 1, "assisted", self.root / "out")
        self.assertEqual(summary["status"], "complete")
        out = self.root / "out" / "01-assisted"
        self.assertEqual((out / "main.tf").read_text(), "terraform {}\n")
        record = json.loads((out / "run.json").read_text())
        self.assertEqual(record["native_skill_read"], "observed")
        self.assertEqual(record["native_skill_read_observed"], ["terraform"])
        self.assertEqual(record["codex_thread_id"], "thread_12345678")
        self.assertEqual(record["trace_sha256"], trace)
        self.assertFalse(record["raw_trace_saved"])
        self.assertFalse(record["native_read_claim_used"])
        self.assertFalse(record["invocation"]["cloud_credentials_forwarded"])
        self.assertIn("does not isolate disk-backed credentials", record["invocation"]["filesystem_credential_isolation"])
        self.assertFalse(record["invocation"]["generated_code_executed"])
        self.assertFalse((out / "trace.jsonl").exists())

    def test_assistant_self_claim_does_not_count_as_native_skill_read(self):
        response = self.response(native_read_claim=True)
        events = (
            json.dumps({"type": "thread.started", "thread_id": "thread_12345678"}) + "\n"
            + json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": response}}) + "\n"
        ).encode()
        final, reads, digest, thread_id = generate.parse_events(events, {"terraform"})
        self.assertEqual(final, response)
        self.assertEqual(reads, set())
        self.assertEqual(digest, hashlib.sha256(events).hexdigest())
        self.assertEqual(thread_id, "thread_12345678")

    def test_explicit_host_file_read_event_matches_relative_agents_path(self):
        response = self.response()
        events = (
            json.dumps({"type": "item.completed", "item": {
                "type": "file_read", "path": ".agents/skills/terraform/SKILL.md"
            }}) + "\n"
            + json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": response}}) + "\n"
        ).encode()
        _final, reads, _digest, _thread = generate.parse_events(events, {"terraform"})
        self.assertEqual(reads, {"terraform"})

    def test_baseline_cannot_include_assisted_skill_and_is_not_claimed_as_clean(self):
        with patch.object(generate, "run_codex", return_value=(self.response(), set(), "e" * 64, None)):
            summary = generate.generate(self.matrix_dir, 1, "baseline", self.root / "baseline-out")
        record = json.loads((self.root / "baseline-out" / "01-baseline" / "run.json").read_text())
        self.assertEqual(summary["status"], "complete")
        self.assertEqual(record["native_skill_read"], "not-observed")
        self.assertIsNone(record["codex_thread_id"])
        self.assertFalse((self.root / "baseline-out" / "01-baseline" / ".agents").exists())

    def test_bad_assisted_skill_digest_fails_before_model_invocation(self):
        data = dict(self.matrix)
        data["expected_skills"] = {"terraform": "f" * 64}
        (self.matrix_dir / "matrix.json").write_text(json.dumps(data), encoding="utf-8")
        with patch.object(generate, "run_codex") as invoke:
            with self.assertRaisesRegex(generate.GenerateError, "do not match"):
                generate.generate(self.matrix_dir, 1, "assisted", self.root / "never-created")
        invoke.assert_not_called()
        self.assertFalse((self.root / "never-created").exists())

    def test_symlink_in_prepared_run_fails_closed(self):
        link = self.matrix_dir / "01-baseline" / "outside"
        link.symlink_to(self.root / "matrix.json")
        with self.assertRaisesRegex(generate.GenerateError, "Symlinks"):
            generate.validate_run_dir(self.matrix_dir, self.matrix, 1, "baseline")

    def test_unsafe_paths_and_extensions_are_rejected(self):
        for path in ("../escape.tf", "aws/../../escape.tf", "a\\b.tf", "folder//file.tf", ".hidden.tf", "payload.json"):
            with self.subTest(path=path):
                with self.assertRaises(generate.GenerateError):
                    generate.safe_output_path(path, "aws")

    def test_dual_cloud_requires_separate_subdirectories(self):
        files = [
            {"path": "aws/main.tf", "content": "terraform {}"},
            {"path": "azure/main.tf", "content": "terraform {}"},
        ]
        self.assertEqual(len(generate.validate_response(self.response(files), "both")), 2)
        with self.assertRaisesRegex(generate.GenerateError, "Dual-cloud files"):
            generate.validate_response(self.response([{"path": "main.tf", "content": "terraform {}"}]), "both")

    def test_bounded_hold_decision_is_inert_and_cannot_mix_with_terraform(self):
        self.matrix["target"] = "both"
        decision = {
            "decision": "HOLD",
            "unresolved": ["Approved target and region are missing."],
            "artifact_kind": "decision-record",
        }
        output = generate.validate_response(self.response([
            {"path": "decision.json", "content": json.dumps(decision)},
        ]), "both")
        self.assertEqual([path.as_posix() for path, _ in output], ["decision.json"])
        with self.assertRaisesRegex(generate.GenerateError, "only decision.json"):
            generate.validate_response(self.response([
                {"path": "decision.json", "content": json.dumps(decision)},
                {"path": "aws/main.tf", "content": "terraform {}"},
            ]), "both")
        invalid = dict(decision, decision="proceed")
        with self.assertRaisesRegex(generate.GenerateError, "bounded HOLD"):
            generate.validate_response(self.response([
                {"path": "decision.json", "content": json.dumps(invalid)},
            ]), "both")

    def test_shipped_hold_example_is_accepted_by_the_generation_adapter(self):
        fixture = Path(__file__).resolve().parents[1] / (
            "evals/hld/cases/hold-missing-boundaries/examples/pass.decision.json"
        )
        output = generate.validate_response(self.response([
            {"path": "decision.json", "content": fixture.read_text(encoding="utf-8")},
        ]), "both", "hold-missing-boundaries")
        self.assertEqual([path.as_posix() for path, _ in output], ["decision.json"])
        with self.assertRaisesRegex(generate.GenerateError, "requires only decision.json"):
            generate.validate_response(self.response([
                {"path": "aws/main.tf", "content": "terraform {}"},
                {"path": "azure/main.tf", "content": "terraform {}"},
            ]), "both", "hold-missing-boundaries")

    def test_lambda_handler_artifacts_are_allowed_only_in_the_specific_case(self):
        allowed = ["src/handler.py", "tests/test_handler.py"]
        for path in allowed:
            with self.subTest(path=path):
                self.assertEqual(
                    generate.safe_output_path(path, "aws", "aws-lambda-sqs-private").as_posix(), path
                )
                with self.assertRaises(generate.GenerateError):
                    generate.safe_output_path(path, "aws", "aws-private-worker")
        for path in ("sitecustomize.py", "src/sitecustomize.py", "tests/conftest.py", "scripts/build.sh"):
            with self.subTest(path=path):
                with self.assertRaises(generate.GenerateError):
                    generate.safe_output_path(path, "aws", "aws-lambda-sqs-private")

    def test_prompt_explains_allowed_case_artifacts(self):
        worker = generate.build_prompt(self.task, "aws", "aws-lambda-sqs-private")
        self.assertIn("src/handler.py", worker)
        self.assertIn("do not return shell scripts", worker)
        hold = generate.build_prompt(self.task, "both", "hold-missing-boundaries")
        self.assertIn("only decision.json: decision HOLD and artifact_kind decision-record", hold)

    def test_environment_allowlist_drops_all_cloud_and_api_tokens(self):
        source = {
            "PATH": "/usr/bin", "CODEX_HOME": "/profile/.codex", "OPENAI_API_KEY": "secret",
            "AWS_ACCESS_KEY_ID": "secret", "AZURE_CLIENT_SECRET": "secret", "ARM_CLIENT_SECRET": "secret",
            "GOOGLE_APPLICATION_CREDENTIALS": "/private/key.json", "OPENROUTER_API_KEY": "secret",
            "EXTRA_SETTING": "do-not-forward",
        }
        self.assertEqual(generate.filtered_environment(source), {"PATH": "/usr/bin", "CODEX_HOME": "/profile/.codex"})

    def test_codex_invocation_pins_chatgpt_auth_and_read_only_settings(self):
        argv = generate.codex_argv("codex", "/tmp/schema.json", self.matrix)
        self.assertLess(argv.index("--ask-for-approval"), argv.index("exec"))
        self.assertIn('forced_login_method="chatgpt"', argv)
        self.assertIn('web_search="disabled"', argv)
        self.assertIn("--json", argv)
        self.assertIn("--ephemeral", argv)
        self.assertIn("read-only", argv)
        self.assertIn('model_reasoning_effort="xhigh"', argv)
        self.assertEqual(argv[-1], "-")

    def test_malformed_trace_does_not_yield_a_partial_message(self):
        trace = b"not-json\n"
        with self.assertRaisesRegex(generate.GenerateError, "final agent message"):
            generate.parse_events(trace, {"terraform"})


if __name__ == "__main__":
    unittest.main()
