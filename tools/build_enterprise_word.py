#!/usr/bin/env python3
"""Maintainer utility: regenerate the three synthetic HLD Word fixtures (python-docx)."""
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
STAMP = (2026, 12, 5, 0, 0, 0)


INLINE = re.compile(r"\*\*([^*]+)\*\*|`([^`]+)`|\[([^\]]+)\]\((https://[^\s)]+)\)")


def inline(paragraph, raw):
    """Render the brief source's small inline subset with native Word runs."""
    start = 0
    for token in INLINE.finditer(raw):
        if token.start() > start:
            paragraph.add_run(raw[start:token.start()])
        if token[1]:
            paragraph.add_run(token[1]).bold = True
        elif token[2]:
            paragraph.add_run(token[2])
        else:
            link = OxmlElement("w:hyperlink")
            link.set(qn("r:id"), paragraph.part.relate_to(token[4], RT.HYPERLINK, is_external=True))
            run = paragraph.add_run(token[3])
            run.font.underline = True
            link.append(run._r)
            paragraph._p.append(link)
        start = token.end()
    if start < len(raw):
        paragraph.add_run(raw[start:])


def make(source):
    doc = Document()
    doc.core_properties.title = next(
        (line[2:].strip() for line in source.splitlines() if line.startswith("# ")),
        "Synthetic platform design brief",
    )
    doc.core_properties.author = "jstack evaluation fixtures"
    doc.core_properties.created = datetime(*STAMP, tzinfo=timezone.utc)
    doc.core_properties.modified = datetime(*STAMP, tzinfo=timezone.utc)
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
    for name, size in (("Normal", 11.5), ("Title", 18), ("Heading 1", 15), ("Heading 2", 13), ("List Bullet", 11.5)):
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_after = Pt(5)
        style.paragraph_format.line_spacing = 1.08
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
                inline(doc.add_paragraph(style="List Bullet"), line[2:])
        elif lines and all(re.match(r"^\d+\. ", line) for line in lines):
            for line in lines:
                inline(doc.add_paragraph(), line)
        elif lines and all(line.startswith("**") for line in lines):
            for line in lines:
                inline(doc.add_paragraph(), line)
        elif lines:
            inline(doc.add_paragraph(), " ".join(lines))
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
