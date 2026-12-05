import tempfile
from pathlib import Path
import unittest
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import enterprise_prepare as prep


class TestEnterpriseWord(unittest.TestCase):
    def test_word_packets_have_identical_documents_and_no_rubric(self):
        with tempfile.TemporaryDirectory() as temp:
            for case in sorted(prep.CASES.glob("*/rubric.json")):
                name = case.parent.name
                with self.subTest(case=name):
                    output = Path(temp) / name
                    m = prep.prepare(name, output, "model")
                    self.assertEqual(m["status"], "prepared-not-run")
                    a, b = output / "assisted", output / "baseline"
                    self.assertEqual(set(p.name for p in b.iterdir()),
                                     {"HLD.docx", "HLD.txt", "TASK.md", "DEPENDENCIES.md"})
                    for file in b.iterdir():
                        self.assertEqual(file.read_bytes(), (a / file.name).read_bytes())
                    skills = a / ".agents/skills"
                    self.assertEqual({p.name for p in skills.iterdir()},
                                     set(prep.SKILLS[m["target"]]))
                    self.assertTrue(all((skills / p / "SKILL.md").is_file()
                                        for p in ("terraform", *prep.RELEASE_SKILLS)))
                    self.assertEqual(set(m["assisted_skill_sha256"]),
                                     set(prep.SKILLS[m["target"]]))
                    self.assertGreater(len((a / "HLD.txt").read_text(encoding="utf-8")), 1000)
                    self.assertFalse((a / "rubric.json").exists())
            self.assertEqual(len(list(prep.CASES.glob("*/rubric.json"))), 3)

    def test_document_order_and_table_recovered(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "basic.docx"
            with ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml",
                                 '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                                 '<w:body><w:p><w:r><w:t>Opening</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r>'
                                 '<w:t>Path</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Private</w:t></w:r>'
                                 '</w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
            self.assertEqual(prep.extract(path), "Opening\n\nPath | Private\n")

    def test_definitions_and_macros_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.docx"
            for xml, macro in (("<!DOCTYPE doc []>", False), ("<invalid/>", True)):
                with self.subTest(xml=xml), ZipFile(path, "w") as archive:
                    archive.writestr("word/document.xml", xml)
                    if macro:
                        archive.writestr("word/vbaProject.bin", b"x")
                with self.assertRaises(ValueError):
                    prep.extract(path)
