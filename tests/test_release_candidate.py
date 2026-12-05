import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from release_candidate import create


@unittest.skipUnless(shutil.which("git"), "requires local Git")
class CandidateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / "source"
        self.src.mkdir()
        self.git("init", "-q")
        for directory in ("evals/terraform", "skills/terraform"):
            target = self.src / directory
            target.parent.mkdir(exist_ok=True)
            shutil.copytree(ROOT / directory, target)
        shutil.copy2(ROOT / "LICENSE", self.src / "LICENSE")
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "fixture")
        self.rev = self.git("rev-parse", "HEAD")
        self.version = "0.0.3"

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.src), *args]).decode().strip()

    def test_candidate_uses_actual_commit_and_is_reproducible(self):
        path = self.src / "skills/terraform/SKILL.md"
        path.write_text(path.read_text(encoding="utf-8") + "\nLocal edit, not part of commit.\n",
                        encoding="utf-8")
        first, second = self.root / "one", self.root / "two"
        record = create(self.src, self.rev, self.version, first)
        create(self.src, self.rev, self.version, second)
        self.assertEqual(record["source_commit"], self.rev)
        self.assertEqual(record["source_tree"], self.git("rev-parse", "HEAD^{tree}"))
        self.assertEqual(record["checks"]["native_skill_activation"], "not-run")
        self.assertEqual(record["checks"]["signature"], "not-created")
        self.assertEqual(json.loads((first / "CANDIDATE.json").read_text()), record)
        for output in first.iterdir():
            self.assertEqual(output.read_bytes(), (second / output.name).read_bytes())
        with ZipFile(first / f"terraform-{self.version}.zip") as zip_file:
            self.assertNotIn(b"Local edit", zip_file.read("terraform/SKILL.md"))
        with self.assertRaisesRegex(ValueError, "new output"):
            create(self.src, self.rev, self.version, first)

    def test_rejects_moving_ref_and_version_mismatch_without_deliverables(self):
        output = self.root / "candidate"
        with self.assertRaisesRegex(ValueError, "commit SHA"):
            create(self.src, "HEAD", self.version, output)
        with self.assertRaisesRegex(ValueError, "does not match"):
            create(self.src, self.rev, "9.9.9", output)
        self.assertFalse(output.exists())
