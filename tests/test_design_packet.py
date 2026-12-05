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

    @staticmethod
    def automatic_contents(entry):
        return r'''<w:sdt><w:sdtPr><w:docPartObj>
<w:docPartGallery w:val="Table of Contents"/><w:docPartUnique/>
</w:docPartObj></w:sdtPr><w:sdtContent>
<w:p><w:pPr><w:pStyle w:val="TOCHeading"/></w:pPr><w:r><w:t>Contents</w:t></w:r></w:p>
<w:p><w:pPr><w:pStyle w:val="TOC1"/></w:pPr>
<w:r><w:fldChar w:fldCharType="begin"/></w:r>
<w:r><w:instrText> TO</w:instrText></w:r><w:r><w:instrText>C \o "1-3" \h </w:instrText></w:r>
<w:r><w:fldChar w:fldCharType="separate"/></w:r>''' + entry + '''
</w:p><w:p><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>
</w:sdtContent></w:sdt>'''

    def test_automatic_toc_keeps_real_heading_and_never_uses_cache(self):
        doc = self.word("with-contents", self.automatic_contents('''
<w:hyperlink w:anchor="_Toc123"><w:r><w:t>Superseded public design</w:t></w:r>
<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> PAGEREF _Toc123 </w:instrText></w:r>
<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>9</w:t></w:r>
<w:r><w:fldChar w:fldCharType="end"/></w:r></w:hyperlink>''') + '''
<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Network design</w:t></w:r></w:p>
<w:p><w:r><w:t>Keep the worker private.</w:t></w:r></w:p>''')
        prepare([doc], [], self.out)
        self.assertEqual((self.out / "HLD-01.txt").read_text(),
                         "[HLD-01:001]\n## Network design\n\n[HLD-01:002]\nKeep the worker private.\n")
        self.assertEqual((self.out / "HLD-01.docx").read_bytes(), doc.read_bytes())
        verify(self.out)

    def test_toc_does_not_bypass_review_of_other_fields_or_content(self):
        normal = '<w:p><w:r><w:t>Network design</w:t></w:r></w:p>'
        toc = self.automatic_contents('<w:r><w:t>Network design</w:t></w:r>')
        variants = {
            "revision": self.automatic_contents('<w:ins><w:r><w:t>New</w:t></w:r></w:ins>'),
            "field": toc.replace("> TO<", "> INCLUDETEXT <"),
            "plain": toc.replace('w:val="TOC1"', 'w:val="Normal"'),
            "unclosed": toc.replace('<w:fldChar w:fldCharType="end"/>', ''),
            "after": toc.replace('w:fldCharType="end"/></w:r>', 'w:fldCharType="end"/></w:r><w:r><w:t>Not navigation</w:t></w:r>'),
        }
        for name, body in variants.items():
            with self.subTest(name=name):
                doc = self.word(name, normal + body)
                with self.assertRaisesRegex(ValueError, r"LLD-01:.*body block 2"):
                    prepare([self.hld], [doc], self.out)
                self.assertFalse(self.out.exists())

    @staticmethod
    def merged_table(second='<w:tcPr><w:gridSpan w:val="2"/><w:vMerge/></w:tcPr><w:p/>'):
        return '''<w:tbl><w:tblGrid><w:gridCol/><w:gridCol/><w:gridCol/></w:tblGrid>
<w:tr><w:tc><w:tcPr><w:gridSpan w:val="2"/><w:vMerge w:val="restart"/></w:tcPr>
<w:p><w:r><w:t>Production</w:t></w:r></w:p></w:tc>
<w:tc><w:p><w:r><w:t>Region: eu-west-1</w:t></w:r></w:p></w:tc></w:tr>
<w:tr><w:tc>''' + second + '''</w:tc>
<w:tc><w:p><w:r><w:t>Retention: 90 days</w:t></w:r></w:p></w:tc></w:tr>
<w:tr><w:tc><w:tcPr><w:gridSpan w:val="2"/></w:tcPr><w:p><w:r><w:t>Nonproduction</w:t></w:r></w:p></w:tc>
<w:tc><w:p><w:r><w:t>Retention: 14 days</w:t></w:r></w:p></w:tc></w:tr>
</w:tbl>'''

    def test_merged_word_rows_keep_environment_scope(self):
        doc = self.word("merged", self.merged_table())
        prepare([self.hld], [doc], self.out)
        self.assertEqual((self.out / "LLD-01.txt").read_text(),
                         "[LLD-01:001]\nProduction | Region: eu-west-1\n\n"
                         "[LLD-01:002]\nProduction | Retention: 90 days\n\n"
                         "[LLD-01:003]\nNonproduction | Retention: 14 days\n")
        verify(self.out)

    def test_ambiguous_merge_stops_at_document_table_row_and_cell(self):
        continuation = '<w:tcPr><w:gridSpan w:val="2"/><w:vMerge/></w:tcPr><w:p/>'
        cases = [
            self.merged_table(continuation.replace(' w:val="2"', ' w:val="1"')),
            self.merged_table(continuation.replace('<w:p/>', '<w:p><w:r><w:t>Conflicting scope</w:t></w:r></w:p>')),
            self.merged_table().replace('<w:vMerge w:val="restart"/>', ''),
        ]
        for n, body in enumerate(cases):
            with self.subTest(n=n):
                doc = self.word(f"bad-merge-{n}", body)
                with self.assertRaisesRegex(ValueError, r"LLD-01:.*table 1 row 2 cell 1"):
                    prepare([self.hld], [doc], self.out)
                self.assertFalse(self.out.exists())

    def test_projecting_merged_rows_remains_bounded(self):
        restart = '<w:tr><w:tc><w:tcPr><w:vMerge w:val="restart"/></w:tcPr><w:p><w:r><w:t>' + (
            "a" * 30_000
        ) + '</w:t></w:r></w:p></w:tc></w:tr>'
        continuation = '<w:tr><w:tc><w:tcPr><w:vMerge/></w:tcPr><w:p/></w:tc></w:tr>'
        doc = self.word("too-large", "<w:tbl>" + restart + continuation * 4 + "</w:tbl>")
        with self.assertRaisesRegex(ValueError, r"LLD-01:.*oversized"):
            prepare([self.hld], [doc], self.out)
        self.assertFalse(self.out.exists())
