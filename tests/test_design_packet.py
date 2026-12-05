from pathlib import Path
import json
import shutil
import sys
import tempfile
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from design_packet import prepare, sha, verify

XML = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{}</w:body></w:document>'


class DesignPacketTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.out = self.root / "packet"
        self.hld = self.word("hld", "<w:p><w:r><w:t>Keep the worker private.</w:t></w:r></w:p>")
        self.lld = self.word("lld", "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Queue lease</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>720 seconds</w:t></w:r></w:p></w:tc></w:tr></w:tbl>")

    def word(self, name, body, header=False):
        path = self.root / f"{name}.docx"
        with ZipFile(path, "x") as archive:
            archive.writestr("word/document.xml", XML.format(body))
            if header:
                archive.writestr("word/header1.xml", "unindexed")
        return path

    def test_word_roles_source_locators_and_skill_bytes(self):
        index = prepare([self.hld], [self.lld], self.out, "aws")
        self.assertEqual(index["missing_roles"], [])
        self.assertIn("[HLD-01:001]", (self.out / "HLD-01.txt").read_text())
        self.assertIn("[LLD-01:001]\nQueue lease | 720 seconds", (self.out / "LLD-01.txt").read_text())
        self.assertEqual(index["documents"][1]["word_sha256"], sha(self.lld.read_bytes()))
        self.assertIn("aws-workload-design", index["skill_sha256"])
        self.assertNotIn("azure-workload-design", index["skill_sha256"])
        pinned = sha((self.out / "SOURCE-INDEX.json").read_bytes())
        self.assertEqual(verify(self.out, pinned)["status"], "input-verified-not-built")
        skill = self.out / ".agents/skills/terraform/SKILL.md"
        skill.write_text("modified")
        with self.assertRaisesRegex(ValueError, "skills"):
            verify(self.out, pinned)

    def test_altered_extract_and_stale_index_fail_closed(self):
        prepare([self.hld], [self.lld], self.out)
        pinned = sha((self.out / "SOURCE-INDEX.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "index SHA"):
            verify(self.out, "0" * 64)
        data = json.loads((self.out / "SOURCE-INDEX.json").read_text())
        data["documents"][0]["word"] = "../../outside.docx"
        (self.out / "SOURCE-INDEX.json").write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "index SHA"):
            verify(self.out, pinned)
        with self.assertRaisesRegex(ValueError, "differs"):
            verify(self.out)
        shutil.rmtree(self.out)
        prepare([self.hld], [self.lld], self.out)
        (self.out / "LLD-01.txt").write_text("changed requirements")
        with self.assertRaisesRegex(ValueError, "differs"):
            verify(self.out)

    def test_revisions_refuse_packet_and_duplicate_roles_do_not_publish(self):
        changed = self.word("tracked", "<w:p><w:ins><w:r><w:t>changed</w:t></w:r></w:ins></w:p>")
        with self.assertRaisesRegex(ValueError, "unreadable"):
            prepare([self.hld], [changed], self.out)
        self.assertFalse(self.out.exists())
        with self.assertRaisesRegex(ValueError, "twice"):
            prepare([self.hld], [self.hld], self.out)
        self.assertFalse(self.out.exists())

    def test_only_supplied_role_and_unindexed_material_are_explicit(self):
        lld = self.word("appendix", "<w:p><w:r><w:t>Scope.</w:t></w:r></w:p>", header=True)
        receipt = prepare([], [lld], self.out)
        self.assertEqual(receipt["missing_roles"], ["HLD"])
        self.assertEqual(receipt["documents"][0]["unindexed_part_count"], 1)
        self.assertIn("review-attached-parts", receipt["documents"][0]["coverage"])
        self.assertEqual(verify(self.out)["documents"], 1)
