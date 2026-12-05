"""Runs the independent probe in its own isolated interpreter."""
from pathlib import Path
import subprocess
import sys
import unittest


class RealEntrypointTests(unittest.TestCase):
    def test_worker_entrypoint_and_forbidden_report_head_regression(self):
        probe = Path(__file__).resolve().parents[1] / "probe_worker.py"
        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(probe), "--prove-regression"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("5 offline entry-point scenarios passed", process.stdout)
        self.assertIn("historical output HeadObject regression was caught", process.stdout)
        self.assertIn("six shutdown checkpoints and immutable redelivery", process.stdout)
        self.assertIn("shutdown regression was caught", process.stdout)
