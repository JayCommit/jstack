#!/usr/bin/env python3
"""Maintainer utility: regenerate the three synthetic HLD Word fixtures (python-docx)."""
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
STAMP = (2026, 12, 5, 0, 0, 0)


def make(source):
    doc = Document()
    doc.core_properties.title = "Synthetic platform design brief"
    doc.core_properties.author = "jstack evaluation fixtures"
    doc.core_properties.created = datetime(*STAMP, tzinfo=timezone.utc)
    doc.core_properties.modified = datetime(*STAMP, tzinfo=timezone.utc)
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
    for name, size in (("Normal", 12), ("Title", 18), ("Heading 1", 15), ("Heading 2", 13), ("List Bullet", 12)):
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.line_spacing = 1.1
        fonts = style.element.get_or_add_rPr().rFonts
        for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn("w:" + key), None)
        for border in style.element.xpath("./w:pPr/w:pBdr/w:bottom"):
            border.set(qn("w:val"), "nil")
    doc.styles["Title"].paragraph_format.keep_with_next = True
    for block in source.split("\n\n"):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        first = lines[0]
        if first.startswith("# "):
            doc.add_paragraph(first[2:], "Title")
            lines = lines[1:]
        elif first.startswith("## "):
            doc.add_heading(first[3:], level=1)
            lines = lines[1:]
        elif first.startswith("### "):
            doc.add_heading(first[4:], level=2)
            lines = lines[1:]
        if lines and all(line.startswith("- ") for line in lines):
            for line in lines:
                doc.add_paragraph(line[2:], "List Bullet")
        elif lines:
            doc.add_paragraph(" ".join(lines).replace("**", "").replace(chr(96), ""))
    data = BytesIO()
    doc.save(data)
    destination = BytesIO()
    with ZipFile(data) as old, ZipFile(destination, "w") as new:
        for name in sorted(old.namelist()):
            entry = ZipInfo(name, date_time=STAMP)
            entry.compress_type = ZIP_DEFLATED
            new.writestr(entry, old.read(name))
    return destination.getvalue()


if __name__ == "__main__":
    for source in sorted((ROOT / "evals/enterprise/cases").glob("*/brief.md")):
        source.with_name("HLD.docx").write_bytes(make(source.read_text(encoding="utf-8")))
