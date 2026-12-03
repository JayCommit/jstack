"""Test structural invariants and generator filesystem behavior, not model quality."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from new_skill import create_skill
from skillset import check_package, parse_skill, validate_repository


class ToolingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "skills").mkdir()

    def completed_package(self):
        package = create_skill(self.root, "test-job", "Use when assessing a test job.", "tester")
        path = package / "SKILL.md"
        header, _ = path.read_text(encoding="utf-8").split("\n---\n", 1)
        path.write_text(header + "\n---\n\nAssess the supplied task and cite its evidence.\n", encoding="utf-8")
        cases_path = self.root / "evals/test-job/cases.json"
        cases = json.loads(cases_path.read_text(encoding="utf-8"))
        for case in cases["cases"]:
            case["prompt"] = "Assess the supplied task." if case["expected_activation"] else "Translate a sentence."
            case["context"] = "Synthetic task and evidence are supplied in the isolated fixture."
            case["pass_criteria"] = ["Cites the supplied evidence without taking external actions."]
        cases_path.write_text(json.dumps(cases), encoding="utf-8")
        return package

    def test_empty_foundation_cannot_satisfy_require_skills(self):
        self.assertEqual(validate_repository(self.root), (0, []))
        self.assertTrue(validate_repository(self.root, require_skills=True)[1])

    def test_generator_preserves_yaml_description_and_requires_completion(self):
        description = 'Use when text contains a colon: or "quotes".\nKeep the boundary.'
        package = create_skill(self.root, "test-job", description)
        self.assertEqual(parse_skill(package / "SKILL.md")[0]["description"], description)
        errors = check_package(package, self.root / "evals")
        self.assertTrue(any("unfinished scaffold" in error for error in errors))

    def test_generator_refuses_collision_without_modifying_files(self):
        package = self.completed_package()
        before = (package / "SKILL.md").read_bytes()
        with self.assertRaises(ValueError):
            create_skill(self.root, "test-job", "Replacement")
        self.assertEqual((package / "SKILL.md").read_bytes(), before)

    def test_invalid_name_cannot_escape_root(self):
        with self.assertRaises(ValueError):
            create_skill(self.root, "../escape", "Example")
        self.assertEqual(list((self.root / "skills").iterdir()), [])

    def test_completed_package_passes_structure(self):
        self.completed_package()
        self.assertEqual(validate_repository(self.root), (1, []))

    def test_openai_ui_metadata_is_validated(self):
        package = self.completed_package()
        agents = package / "agents"
        agents.mkdir()
        config = agents / "openai.yaml"
        config.write_text(
            'interface:\n'
            '  display_name: "jstack test-job"\n'
            '  short_description: "Assess a bounded test job with supplied evidence"\n'
            '  brand_color: "#16A6A1"\n'
            '  default_prompt: "Use $test-job to assess the supplied task."\n',
            encoding="utf-8",
        )
        self.assertEqual(check_package(package, self.root / "evals"), [])
        config.write_text(
            'interface:\n'
            '  display_name: "jstack test-job"\n'
            '  short_description: "Too short"\n'
            '  brand_color: "teal"\n'
            '  default_prompt: "Assess the supplied task."\n',
            encoding="utf-8",
        )
        errors = check_package(package, self.root / "evals")
        self.assertTrue(any("short_description" in error for error in errors))
        self.assertTrue(any("brand_color" in error for error in errors))
        self.assertTrue(any("default_prompt" in error for error in errors))

    def test_duplicate_frontmatter_is_rejected(self):
        package = self.completed_package()
        path = package / "SKILL.md"
        path.write_text(path.read_text(encoding="utf-8").replace("name: test-job", "name: test-job\nname: other"), encoding="utf-8")
        self.assertTrue(any("duplicate YAML key" in error for error in check_package(package, self.root / "evals")))

    def test_yaml_cannot_construct_python_objects(self):
        package = self.completed_package()
        path = package / "SKILL.md"
        path.write_text("---\nname: !!python/object:builtins.object {}\n---\nContent\n", encoding="utf-8")
        self.assertTrue(check_package(package, self.root / "evals"))

    def test_resources_must_exist_inside_package(self):
        package = self.completed_package()
        reference = package / "references"
        reference.mkdir()
        (reference / "detail.md").write_text("Task detail", encoding="utf-8")
        path = package / "SKILL.md"
        original = path.read_text(encoding="utf-8")
        path.write_text(original + "\n[detail](references/detail.md)\n", encoding="utf-8")
        self.assertEqual(check_package(package, self.root / "evals"), [])
        path.write_text(original + "\n[escape](../../outside.md)\n[missing](absent.md)\n", encoding="utf-8")
        errors = check_package(package, self.root / "evals")
        self.assertTrue(any("escapes package" in error for error in errors))
        self.assertTrue(any("missing link target" in error for error in errors))

    def test_stable_case_coverage_and_critical_flags(self):
        package = self.completed_package()
        path = package / "SKILL.md"
        path.write_text(path.read_text(encoding="utf-8").replace("skillset-status: draft", "skillset-status: stable"), encoding="utf-8")
        self.assertEqual(check_package(package, self.root / "evals"), [])
        cases_path = self.root / "evals/test-job/cases.json"
        data = json.loads(cases_path.read_text(encoding="utf-8"))
        data["cases"] = [case for case in data["cases"] if case["category"] != "positive"]
        data["cases"][0]["critical"] = False
        cases_path.write_text(json.dumps(data), encoding="utf-8")
        errors = check_package(package, self.root / "evals")
        self.assertTrue(any("requires 4 positive" in error for error in errors))
        self.assertTrue(any("must be critical" in error for error in errors))

    def test_wrong_metadata_types_report_errors_without_crashing(self):
        package = self.completed_package()
        path = package / "SKILL.md"
        path.write_text(path.read_text(encoding="utf-8").replace("skillset-version: 0.1.0", "skillset-version: [1, 2, 3]"), encoding="utf-8")
        self.assertTrue(any("metadata must map" in error for error in check_package(package, self.root / "evals")))

    def test_malformed_case_category_reports_an_error_without_crashing(self):
        package = self.completed_package()
        cases_path = self.root / "evals/test-job/cases.json"
        data = json.loads(cases_path.read_text(encoding="utf-8"))
        data["cases"][0]["category"] = {"unexpected": "object"}
        cases_path.write_text(json.dumps(data), encoding="utf-8")
        self.assertTrue(any("unknown category" in error for error in check_package(package, self.root / "evals")))

    def test_linked_resource_is_rejected(self):
        package = self.completed_package()
        external = self.root / "external.md"
        external.write_text("Outside the package", encoding="utf-8")
        try:
            (package / "linked.md").symlink_to(external)
        except OSError as exc:
            self.skipTest(f"symlink creation unavailable on this host: {exc}")
        self.assertTrue(any("linked or escaped" in error for error in check_package(package, self.root / "evals")))


if __name__ == "__main__":
    unittest.main()
