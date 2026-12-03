import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "package_skill.py"


class PackageTests(unittest.TestCase):
    def setUp(self):
        handle = tempfile.TemporaryDirectory()
        self.addCleanup(handle.cleanup)
        self.root = Path(handle.name)
        self.archive = self.root / "terraform.zip"
        self.destination = self.root / "skills"
        self.destination.mkdir()

    def cli(self, *args, ok=True):
        if args[0] == "install" and "--sha256" not in args:
            args = (*args, "--local-build")
        result = subprocess.run(
            [sys.executable, "-B", str(CLI), *map(str, args)],
            cwd=self.root, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0 if ok else 1, result.stderr)
        return result

    def build(self):
        self.cli("build", "terraform", self.archive)

    def test_deterministic_build_verify_and_lifecycle(self):
        self.build()
        second = self.root / "second.zip"
        self.cli("build", "terraform", second)
        self.assertEqual(self.archive.read_bytes(), second.read_bytes())
        self.cli("verify", self.archive)
        with ZipFile(self.archive) as z:
            self.assertIn("terraform/LICENSE", z.namelist())
            self.assertIn("terraform/agents/openai.yaml", z.namelist())
            self.assertNotIn("terraform/cases.json", z.namelist())
        self.cli("install", self.archive, self.destination)
        self.cli("install", self.archive, self.destination, ok=False)
        installed = self.destination / "terraform"
        self.assertTrue((installed / "SKILL.md").is_file())
        backup = self.root / "backup"
        self.cli("deactivate", self.archive, self.destination, backup)
        self.assertFalse(installed.exists())
        self.assertTrue((backup / "terraform" / "SKILL.md").is_file())
        self.cli("install", second, self.destination)
        self.assertTrue(installed.is_dir())

    def test_rollback_restores_previous_version(self):
        self.build()
        previous_root = self.root / "previous-source"
        shutil.copytree(ROOT / "skills" / "terraform", previous_root / "skills" / "terraform")
        shutil.copytree(ROOT / "evals" / "terraform", previous_root / "evals" / "terraform")
        shutil.copy2(ROOT / "LICENSE", previous_root)
        previous_skill = previous_root / "skills" / "terraform" / "SKILL.md"
        previous_skill.write_text(
            re.sub(r"(?m)^  skillset-version: .+$", '  skillset-version: "0.9.0"',
                   previous_skill.read_text(encoding="utf-8"), count=1),
            encoding="utf-8",
        )
        previous = self.root / "previous.zip"
        self.cli("build", "terraform", previous, "--root", previous_root)
        self.cli("verify", previous)
        self.cli("install", self.archive, self.destination)
        self.cli("deactivate", self.archive, self.destination, self.root / "current-backup")
        self.cli("install", previous, self.destination)
        manifest = self.destination / "terraform" / "skillset-manifest.json"
        self.assertIn('"version": "0.9.0"', manifest.read_text(encoding="utf-8"))

    def test_cli_demands_an_explicit_archive_trust_choice(self):
        self.build()
        result = subprocess.run(
            [sys.executable, "-B", str(CLI), "install", str(self.archive), str(self.destination)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_package_layout_bounds_and_instruction_only_profile(self):
        source = self.root / "source"
        shutil.copytree(ROOT / "skills" / "terraform", source / "skills" / "terraform")
        shutil.copytree(ROOT / "evals" / "terraform", source / "evals" / "terraform")
        shutil.copy2(ROOT / "LICENSE", source)
        (source / "NOTICE").write_text("Repository attribution", encoding="utf-8")
        self.cli("build", "terraform", self.archive, "--root", source)
        with ZipFile(self.archive) as archive:
            self.assertEqual(archive.read("terraform/NOTICE"), b"Repository attribution")
        package = source / "skills" / "terraform"
        long_name = package / "references" / ("d" * 81 + ".md")
        long_name.write_text("documentation", encoding="utf-8")
        rejected = self.root / "rejected.zip"
        result = self.cli("build", "terraform", rejected, "--root", source, ok=False)
        self.assertIn("length or depth limit", result.stderr)
        self.assertFalse(rejected.exists())
        long_name.unlink()
        scripts = package / "scripts"
        scripts.mkdir()
        (scripts / "example.txt").write_text("not supported by this profile", encoding="utf-8")
        self.cli("build", "terraform", rejected, "--root", source, ok=False)
        self.assertFalse(rejected.exists())

    def test_expected_archive_digest_checked_before_install(self):
        self.build()
        expected = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.cli("verify", self.archive, "--sha256", expected.upper())
        result = self.cli("install", self.archive, self.destination, "--sha256", "0" * 64, ok=False)
        self.assertIn("expected SHA-256", result.stderr)
        self.assertEqual(list(self.destination.iterdir()), [])
        self.cli("install", self.archive, self.destination, "--sha256", expected)

    def test_modified_install_is_preserved(self):
        self.build()
        self.cli("install", self.archive, self.destination)
        path = self.destination / "terraform" / "SKILL.md"
        path.write_text("local edit", encoding="utf-8")
        backup = self.root / "backup"
        result = self.cli("deactivate", self.archive, self.destination, backup, ok=False)
        self.assertIn("nothing moved", result.stderr)
        self.assertEqual(path.read_text(encoding="utf-8"), "local edit")
        self.assertFalse(backup.exists())

    def test_archive_with_invalid_layout_does_not_install(self):
        with ZipFile(self.archive, "w") as z:
            z.writestr("terraform/references/../SKILL.md", "invalid layout")
        self.cli("install", self.archive, self.destination, ok=False)
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_tampered_archive_and_extra_file_fail(self):
        self.build()
        tampered = self.root / "tampered.zip"
        with ZipFile(self.archive) as original, ZipFile(tampered, "w") as mock:
            for name in original.namelist():
                mock.writestr(name, b"modified" if name.endswith("/SKILL.md") else original.read(name))
        self.cli("verify", tampered, ok=False)
        self.cli("install", self.archive, self.destination)
        (self.destination / "terraform" / "notes.md").write_text("local", encoding="utf-8")
        self.cli("deactivate", self.archive, self.destination, self.root / "backup", ok=False)
        self.assertTrue((self.destination / "terraform" / "notes.md").is_file())


if __name__ == "__main__":
    unittest.main()
