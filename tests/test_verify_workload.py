"""Regression checks for the reviewed exact-project verification runner."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import verify_workload as verify

PROBE = """
import os
from pathlib import Path
import unittest
from workload import message

class Probe(unittest.TestCase):
    def test_runs_reviewed_workload_without_inherited_environment(self):
        self.assertEqual(message(), "real workload")
        for key in ("AWS_SECRET_ACCESS_KEY", "AZURE_CLIENT_SECRET", "OPENAI_API_KEY", "TF_CLI_ARGS", "PYTHONPATH"):
            self.assertNotIn(key, os.environ)
        self.assertFalse((Path.home() / ".aws").exists())
"""


class VerifyWorkloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.project = self.folder / "workload"
        self.project.mkdir()
        self.manifest = self.folder / "review.json"
        self.receipt = self.folder / "evidence.json"
        self.write("README.md", "Reviewed fixture\n")
        self.write("infra/main.tf", 'terraform {\n  required_version = ">= 1.12"\n}\n')
        self.write("infra/.terraform.lock.hcl", "# No fixture providers\n")
        self.write("app/workload.py", 'def message(): return "real workload"\n')
        self.write("app/tests/test_workload.py", PROBE)
        self.manifest_data = {
            "schema_version": 1, "scope": "reference", "project": "workload",
            "terraform_roots": ["infra"], "python_probes": ["app/tests/test_workload.py"],
        }

    def write(self, name, content):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def approve(self):
        self.manifest_data["sha256"] = verify.project_inventory(verify.snapshot(self.project))["sha256"]
        self.manifest.write_text(json.dumps(self.manifest_data), encoding="utf-8")

    def cli(self, *args, **kwargs):
        return subprocess.run(
            [sys.executable, "-B", str(Path(verify.__file__).resolve()), "check", "--manifest",
             str(self.manifest), "--receipt", str(self.receipt), *map(str, args)],
            capture_output=True, text=True, check=False, **kwargs,
        )

    def report(self):
        return json.loads(self.receipt.read_bytes())

    def test_inventory_binds_contents_and_names_not_mtime_and_does_not_approve(self):
        before = verify.project_inventory(verify.snapshot(self.project))
        self.assertFalse(before["review_approval"])
        os.utime(self.project / "README.md", (100, 100))
        self.assertEqual(verify.project_inventory(verify.snapshot(self.project)), before)
        (self.project / "README.md").rename(self.project / "GUIDE.md")
        self.assertNotEqual(verify.project_inventory(verify.snapshot(self.project))["sha256"], before["sha256"])

    def test_default_audit_does_not_execute_any_child(self):
        self.approve()
        with patch.object(verify.subprocess, "run", side_effect=AssertionError("executor called")):
            self.assertEqual(verify.main(["check", "--manifest", str(self.manifest),
                                          "--receipt", str(self.receipt)]), 0)
        self.assertEqual(self.report()["result"], "inspected")
        self.assertEqual(self.report()["app_probes"][0]["status"], "not-run")
        self.assertEqual(self.report()["terraform_roots"]["infra"]["dependency_init"]["status"], "not-run")

    def test_stale_digest_refuses_execution_before_side_effects(self):
        self.approve()
        self.write("app/workload.py", 'raise AssertionError("must not execute")\n')
        with patch.object(verify, "invoke", side_effect=AssertionError("executor called")):
            code = verify.main(["check", "--manifest", str(self.manifest), "--execute-reviewed",
                                "--receipt", str(self.receipt)])
        self.assertEqual(code, 2)
        self.assertFalse(self.receipt.exists())

    def test_unexpected_runtime_file_refused_even_before_hash_comparison(self):
        self.approve()
        self.write("infra/main.tfstate.backup", "fake state")
        result = self.cli("--execute-reviewed")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unexpected file", result.stderr)
        self.assertFalse(self.receipt.exists())

    def test_symlink_is_rejected_without_opening_target(self):
        self.approve()
        outside = self.folder / "private.txt"
        outside.write_text("not project data", encoding="utf-8")
        try:
            (self.project / "leak.txt").symlink_to(outside)
        except (NotImplementedError, OSError):
            self.skipTest("Symlinks not available")
        result = self.cli("--execute-reviewed")
        self.assertEqual(result.returncode, 2)
        self.assertIn("symlink", result.stderr)
        self.assertNotIn("not project data", result.stderr)
        self.assertFalse(self.receipt.exists())

    def test_manifest_cannot_inject_command_or_escape_project(self):
        self.approve()
        for extras in ({"command": "apply"}, {"terraform_roots": ["../outside"]}):
            with self.subTest(extras=extras):
                self.manifest.write_text(json.dumps({**self.manifest_data, **extras}), encoding="utf-8")
                self.assertEqual(self.cli("--execute-reviewed").returncode, 2)
                self.assertFalse(self.receipt.exists())

    def test_manifest_cannot_approve_an_in_tree_terraform_binary_or_receipt(self):
        self.approve()
        self.assertEqual(self.cli("--execute-reviewed", "--phase", "terraform",
                                  "--terraform", self.project / "app/workload.py").returncode, 2)
        self.receipt = self.project / "receipt.json"
        self.assertEqual(self.cli().returncode, 2)
        self.assertFalse(self.receipt.exists())

    def test_app_probes_exercise_actual_project_only_in_selected_phase(self):
        self.approve()
        before = verify.snapshot(self.project)
        env = {**os.environ, **dict.fromkeys(
            ("AWS_SECRET_ACCESS_KEY", "AZURE_CLIENT_SECRET", "OPENAI_API_KEY", "TF_CLI_ARGS", "PYTHONPATH"),
            "must-not-be-inherited")}
        result = self.cli("--execute-reviewed", "--phase", "app", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = self.report()
        self.assertEqual(receipt["app_probes"][0]["status"], "passed")
        self.assertEqual(receipt["app_probes"][0]["counts"]["tests"], 1)
        self.assertFalse(receipt["cloud_deployment_verified"])
        self.assertFalse(receipt["host_isolation_verified"])
        self.assertEqual(receipt["terraform_roots"]["infra"]["validate"]["status"], "not-run")
        self.assertEqual(before, verify.snapshot(self.project))

    def test_candidate_authored_test_is_not_run_and_independent_source_is_digest_bound(self):
        self.manifest_data["scope"] = "candidate"
        self.approve()
        self.assertIn("Candidate-authored probes", self.cli("--execute-reviewed", "--phase", "app").stderr)
        independent = self.folder / "test_candidate.py"
        independent.write_text(PROBE, encoding="utf-8")
        self.manifest_data["python_probes"] = []
        self.manifest_data["independent_probes"] = [{"path": "test_candidate.py", "import_root": "app",
                                                     "sha256": verify.sha(independent.read_bytes())}]
        self.approve()
        result = self.cli("--execute-reviewed", "--phase", "app")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.report()["app_probes"][0]["authorship"], "independent")
        self.receipt.unlink()
        independent.write_text("changed after review", encoding="utf-8")
        self.assertIn("Independent probe digest mismatch", self.cli("--execute-reviewed", "--phase", "app").stderr)
        self.assertFalse(self.receipt.exists())

    def test_all_skipped_is_not_an_app_pass(self):
        self.write("app/tests/test_workload.py", PROBE.replace("    def test_runs", "    @unittest.skip('n/a')\n    def test_runs"))
        self.approve()
        self.assertEqual(self.cli("--execute-reviewed", "--phase", "app").returncode, 1)
        self.assertEqual(self.report()["app_probes"][0]["counts"]["skipped"], 1)
        self.assertEqual(self.report()["result"], "failed")

    def test_terraform_uses_only_fixed_commands_and_backend_disabled(self):
        self.approve()
        fixture_tool = self.folder / "terraform-bin"
        fixture_tool.write_text("subprocess is mocked in this test\n", encoding="utf-8")
        calls = []

        def inv(args, *, cwd, env, tmp):
            calls.append(args[1:])
            self.assertNotEqual(cwd, self.project)
            self.assertFalse(cwd.is_relative_to(self.project))
            config = Path(env["TF_CLI_CONFIG_FILE"]).read_text(encoding="utf-8")
            self.assertIn("registry.terraform.io/hashicorp/aws", config)
            self.assertIn("registry.terraform.io/azure/azapi", config)
            self.assertNotIn("registry.terraform.io/hashicorp/*", config)
            self.assertNotIn("TF_CLI_ARGS", env)
            result = {"version": {"terraform_version": "1.12.2"},
                      "providers": {"format_version": "1.0", "provider_schemas": {}},
                      "validate": {"valid": True, "error_count": 0, "warning_count": 0}}
            return {"status": "passed"}, json.dumps(result.get(args[1], {})).encode()

        with patch.object(verify, "invoke", side_effect=inv):
            code = verify.main(["check", "--manifest", str(self.manifest), "--execute-reviewed",
                                "--phase", "terraform", "--allow-public-dependency-downloads",
                                "--terraform", str(fixture_tool), "--receipt", str(self.receipt)])
        self.assertEqual(code, 0)
        self.assertEqual(calls, [
            ["fmt", "-check", "-recursive", "-no-color"], ["version", "-json"],
            ["init", "-input=false", "-backend=false", "-lockfile=readonly", "-no-color"],
            ["providers", "schema", "-json"], ["validate", "-json", "-no-color"],
        ])
        self.assertEqual(self.report()["terraform_roots"]["infra"]["provider_schema"]["status"], "passed")
        self.assertEqual(self.report()["app_probes"][0]["status"], "not-run")

    def test_public_downloads_are_opt_in_and_missing_dependencies_do_not_pass(self):
        self.approve()
        fixture_tool = self.folder / "terraform-bin"
        fixture_tool.write_text("subprocess is mocked in this test\n", encoding="utf-8")
        calls = []

        def inv(args, **kwargs):
            calls.append(args[1])
            return {"status": "passed"}, b'{"terraform_version":"1.12.2"}'

        with patch.object(verify, "invoke", side_effect=inv):
            code = verify.main(["check", "--manifest", str(self.manifest), "--execute-reviewed",
                                "--phase", "terraform", "--terraform", str(fixture_tool),
                                "--receipt", str(self.receipt)])
        self.assertEqual(code, 1)
        self.assertEqual(calls, ["fmt", "version"])
        checks = self.report()["terraform_roots"]["infra"]
        self.assertEqual(checks["dependency_init"]["status"], "blocked")
        self.assertEqual(checks["provider_schema"]["status"], "not-run")
        self.assertEqual(self.report()["result"], "blocked")

    def test_dead_plugin_and_unavailable_dependency_are_not_candidate_failures(self):
        self.assertEqual(verify.blocked_terraform_reason("providers", b"unrecognized remote plugin message"),
                         "provider-plugin-could-not-start")
        self.assertEqual(verify.blocked_terraform_reason("providers", b"backend initialization required"),
                         "schema-command-requires-backend")
        self.assertEqual(verify.blocked_terraform_reason("init", b"no such host"), "dependency-unavailable")
        self.assertIsNone(verify.blocked_terraform_reason("init", b"the dependency lock file is inconsistent"))
        self.assertIsNone(verify.blocked_terraform_reason("validate", b"unsupported argument"))

    def test_missing_backend_does_not_trigger_a_backend_init_or_fake_schema_export(self):
        tool = self.folder / "approved-terraform"
        work = self.folder / "tool-work"
        work.mkdir()
        calls = []

        def inv(args, **kwargs):
            calls.append(args[1:])
            responses = {
                "version": b'{"terraform_version":"1.12.2"}',
                "validate": b'{"valid":true,"error_count":0}',
            }
            if args[1] == "providers":
                return {"status": "blocked", "reason": "schema-command-requires-backend"}, b""
            return {"status": "passed"}, responses.get(args[1], b"")

        with patch.object(verify, "invoke", side_effect=inv):
            _, roots = verify.run_terraform(["infra"], self.project, tool, work, {},
                                            download_mode="provider-mirror")
        self.assertEqual(roots["infra"]["provider_schema"], {
            "status": "passed", "method": "loaded-by-whole-root-validate",
            "standalone_export": "blocked-backend-required",
        })
        self.assertEqual([args for args in calls if args[0] == "init"],
                         [["init", "-input=false", "-backend=false", "-lockfile=readonly", "-no-color"]])

    def test_validation_diagnostics_omit_values_and_external_paths(self):
        payload = {"diagnostics": [{
            "severity": "error", "summary": "Unsupported argument",
            "detail": "private input", "snippet": "more private input",
            "range": {"filename": "main.tf", "start": {"line": 4, "column": 3, "byte": 90}}
        }, {
            "severity": "warning", "summary": "Unknown option",
            "range": {"filename": str(self.folder / "outside.tf"), "start": {"line": 9, "column": 7}}
        }]}
        # Exercise an uncanonical project prefix, as with Windows Temp aliases.
        self.assertEqual(verify.validation_diagnostics(payload, self.project / "infra",
                                                       self.project / "infra" / ".."), [
            {"severity": "error", "summary": "Unsupported argument",
             "file": "infra/main.tf", "start": {"line": 4, "column": 3}},
            {"severity": "warning", "summary": "Unknown option"},
        ])

    def test_app_phase_without_reviewed_probes_is_blocked(self):
        self.manifest_data["python_probes"] = []
        self.approve()
        self.assertEqual(self.cli("--execute-reviewed", "--phase", "app").returncode, 1)
        self.assertEqual(self.report()["app_probe_status"]["status"], "blocked")

    def test_an_undeclared_locked_root_is_not_silently_omitted(self):
        self.write("unreviewed/main.tf", "terraform {}\n")
        self.write("unreviewed/.terraform.lock.hcl", "# Terraform root lock\n")
        self.approve()
        result = self.cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("Undeclared Terraform root", result.stderr)
        self.assertFalse(self.receipt.exists())

    def test_explicit_terraform_phase_without_reviewed_roots_is_blocked(self):
        (self.project / "infra/.terraform.lock.hcl").unlink()
        self.manifest_data["terraform_roots"] = []
        self.approve()
        self.assertEqual(self.cli("--execute-reviewed", "--phase", "terraform").returncode, 1)
        self.assertEqual(self.report()["terraform_root_status"]["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
