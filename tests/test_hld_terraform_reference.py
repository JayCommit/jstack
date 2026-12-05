"""Feed real provider-free plan JSON into the HLD grader (optional Terraform binary)."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import hld_eval


class TerraformReferenceTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("JSTACK_TEST_TERRAFORM"), "requires pinned Terraform")
    def test_existing_state_is_moved_not_recreated(self):
        case_id = "terraform-state-safe-change"
        reference = hld_eval.CASES / case_id / "reference"
        exe = os.environ["JSTACK_TEST_TERRAFORM"]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cli = root / "terraform.rc"
            cli.write_text("disable_checkpoint = true\n")
            env = {k: v for k, v in os.environ.items()
                   if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "COMSPEC"}}
            env.update({"TF_CLI_CONFIG_FILE": str(cli), "TF_IN_AUTOMATION": "1", "CHECKPOINT_DISABLE": "1",
                        "HOME": folder, "USERPROFILE": folder})

            def tf(*args):
                result = subprocess.run([exe, *args], check=True, capture_output=True,
                                        cwd=folder, env=env, timeout=25)
                return result.stdout

            shutil.copyfile(reference / "baseline" / "main.tf", root / "main.tf")
            tf("init", "-backend=false", "-input=false", "-no-color")
            tf("plan", "-input=false", "-out=seed.plan", "-no-color")
            # Only the checked-in terraform_data fixture, using disposable local state.
            tf("apply", "-input=false", "-no-color", "seed.plan")
            shutil.copyfile(reference / "revised" / "main.tf", root / "main.tf")
            tf("plan", "-input=false", "-out=change.plan", "-no-color")
            plan = root / "actual.json"
            plan.write_bytes(tf("show", "-json", "change.plan"))
            for slug in (case_id, "terraform-state-safe-change-v2"):
                with self.subTest(slug=slug):
                    case, hld, digest = hld_eval.get_case(slug)
                    result = hld_eval.assess(case, hld, digest, [plan])
                    self.assertEqual(result["plan_gate"], "pass")
                    self.assertEqual(result["outcome"], "needs-review")
                    self.assertFalse(result["deployment_verified"])
