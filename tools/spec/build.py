"""Assemble the technical specification PDF: ``python -m tools.spec.build [OUT]``."""

import sys
from pathlib import Path

from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

from tools.spec import part1, part2, part3, part4, part5, part6
from tools.spec.base import BODY, H1S, INK, INK2, MARGIN, VERSION, H, W, register_fonts

DEFAULT_OUT = Path(f"docs/spec/AD-Cyber-Range_Technical-Specification_v{VERSION}.pdf")

TITLE = ParagraphStyle(
    "Title", fontName="Sans-Bold", fontSize=30, leading=36, textColor=INK, spaceAfter=14
)
SUBTITLE = ParagraphStyle(
    "Subtitle", fontName="Sans-Italic", fontSize=15, leading=21, textColor=INK2, spaceAfter=6
)
VERSION_LINE = ParagraphStyle(
    "Version", fontName="Sans", fontSize=10.5, leading=14, textColor=INK, spaceAfter=12
)
COVER_BODY = ParagraphStyle("CoverBody", parent=BODY, fontSize=11, leading=15)
CONTENTS = ParagraphStyle(
    "Contents",
    fontName="Sans-Bold",
    fontSize=17,
    leading=21,
    textColor=INK,
    spaceBefore=10,
    spaceAfter=6,
)
TOC_ENTRY = ParagraphStyle(
    "TOCEntry",
    fontName="Sans",
    fontSize=10.5,
    leading=13,
    textColor=INK,
    spaceBefore=0,
    spaceAfter=0,
)
COVER_NOTE = ParagraphStyle("CoverNote", parent=BODY, fontSize=9.5, leading=12, spaceBefore=8)


class SpecDoc(BaseDocTemplate):
    """Two-pass document: headings with the H1 style feed the table of contents.

    Args:
        filename: Destination PDF.
        **kw: Document metadata (title, author, subject).
    """

    def __init__(self, filename: str, **kw: str) -> None:
        super().__init__(
            filename,
            pagesize=(W, H),
            leftMargin=MARGIN,
            rightMargin=MARGIN,
            topMargin=70,
            bottomMargin=70,
            **kw,
        )
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="body")
        self.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=_footer)])

    def afterFlowable(self, flowable: Flowable) -> None:  # noqa: N802  # ReportLab's hook name
        """Report every chapter heading to the table of contents."""
        if isinstance(flowable, Paragraph) and flowable.style.name == "H1":
            self.notify("TOCEntry", (0, flowable.getPlainText(), self.page))


def _footer(canvas: Canvas, doc: SpecDoc) -> None:
    if doc.page == 1:
        return
    canvas.saveState()
    canvas.setFont("Sans", 9)
    canvas.setFillColor(INK)
    canvas.drawRightString(W - MARGIN, 30.0, f"AD Cyber Range  ·  v{VERSION}   |   {doc.page}")
    canvas.restoreState()


def cover() -> list[Flowable]:
    """The title page with its purpose, audience and the table of contents.

    Returns:
        The cover flowables, ending with a page break.
    """
    toc = TableOfContents(dotsMinLevel=0)
    toc.levelStyles = [TOC_ENTRY]
    toc.tableStyle = TableStyle(
        [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ]
    )
    return [
        Paragraph("AD Cyber Range", TITLE),
        Paragraph(
            "Design and technical specification of an Active Directory training platform", SUBTITLE
        ),
        Paragraph(
            f"Version {VERSION}  |  December 2026  |  Proxmox, AWS, VPN and AI assistance",
            VERSION_LINE,
        ),
        Paragraph(
            "This document describes how to build a private identity-security lab in which the "
            "infrastructure of an exercise can be destroyed and replaced by another without manual "
            "work on the machines. The goal is to turn a homelab into a continuous training "
            "platform with 42 scenario families, reproducible variations and an explicit "
            "separation between whoever maintains the environment and whoever trains in it.",
            COVER_BODY,
        ),
        Paragraph(
            "It is written for students, security professionals, instructors and administrators "
            "who want to implement or share the project. It is neither an exploitation manual nor "
            "the description of a finished product. The architecture, the interface commands and "
            "the acceptance requirements are proposals for implementation; capabilities, "
            "compatibility and execution times must be verified in real pilots. Every exercise "
            "assumes infrastructure you own or are explicitly authorized to use, isolated from "
            "production systems.",
            COVER_BODY,
        ),
        Paragraph("Contents", CONTENTS),
        toc,
        Paragraph(
            f"Version {VERSION}: adds the CRTE track (section 6.5) and chapter 16, on lean labs, "
            "a cheap cloud for what does not fit at home, and hybrid identity.",
            COVER_NOTE,
        ),
        PageBreak(),
    ]


def build_spec(out: Path) -> int:
    """Typeset the whole specification.

    Args:
        out: Destination PDF.

    Returns:
        The number of pages.
    """
    register_fonts()
    story = cover()
    story += part1.chapters()
    story += part2.chapters()
    story += part3.chapters()
    story += part4.chapters()
    story += part5.chapters()
    story += part6.chapters(Paragraph("Version history", H1S))
    doc = SpecDoc(
        str(out),
        title=f"AD Cyber Range — Technical Specification v{VERSION}",
        author="AD Cyber Range contributors",
        subject=("Design and technical specification of an Active Directory training platform"),
    )
    doc.multiBuild(story)  # two passes: the table of contents needs the final page numbers
    return int(doc.page)


def main() -> None:
    """Build the PDF at the path given on the command line, or the repository default."""
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    print(f"saved    {out} ({build_spec(out)} pages)")


if __name__ == "__main__":
    main()
