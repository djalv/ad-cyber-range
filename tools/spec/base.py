"""Typography and flowable helpers for the technical specification.

The chapters (``part1.py`` … ``part5.py``) are content written with these helpers; ``build.py``
assembles them into the PDF.
"""

import os
from collections.abc import Iterable
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    Flowable,
    KeepTogether,
    ListFlowable,
    ListItem,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)

W, H = 595.304, 841.89  # A4 in points
MARGIN = 71
FULL = W - 2 * MARGIN
INK = colors.Color(0.13, 0.13, 0.14)
INK2 = colors.Color(0.37, 0.39, 0.41)
GRID = colors.Color(0.78, 0.78, 0.78)
HEAD_BG = colors.Color(0.937, 0.937, 0.937)
VERSION = "1.2"

FONT_FILES = [
    ("Sans", "LiberationSans-Regular.ttf"),
    ("Sans-Bold", "LiberationSans-Bold.ttf"),
    ("Sans-Italic", "LiberationSans-Italic.ttf"),
    ("Sans-BoldItalic", "LiberationSans-BoldItalic.ttf"),
    ("Mono", "LiberationMono-Regular.ttf"),
]
# Where distributions install the Liberation fonts (Arch, Debian/Ubuntu, Fedora, Homebrew).
FONT_DIRS = [
    "/usr/share/fonts/liberation",
    "/usr/share/fonts/truetype/liberation",
    "/usr/share/fonts/liberation-sans",
    "/opt/homebrew/share/fonts",
]

H1S = ParagraphStyle(
    "H1",
    fontName="Sans-Bold",
    fontSize=17,
    leading=21,
    textColor=INK,
    spaceBefore=4,
    spaceAfter=10,
    keepWithNext=1,
)
H2S = ParagraphStyle(
    "H2",
    fontName="Sans-Bold",
    fontSize=13,
    leading=16,
    textColor=INK,
    spaceBefore=12,
    spaceAfter=6,
    keepWithNext=1,
)
H3S = ParagraphStyle(
    "H3",
    fontName="Sans-Bold",
    fontSize=11,
    leading=14,
    textColor=INK,
    spaceBefore=9,
    spaceAfter=3,
    keepWithNext=1,
)
BODY = ParagraphStyle(
    "Body",
    fontName="Sans",
    fontSize=10.8,
    leading=14.5,
    textColor=INK,
    alignment=TA_LEFT,
    spaceAfter=7,
)
VMS = ParagraphStyle("VMs", parent=BODY, spaceAfter=4)
NOTE = ParagraphStyle(
    "Note",
    parent=BODY,
    fontName="Sans-BoldItalic",
    fontSize=9,
    leading=12,
    textColor=INK,
    spaceBefore=2,
)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=9.3, leading=12.3)
CAPTION = ParagraphStyle(
    "Caption", parent=BODY, fontSize=9, leading=12, textColor=INK2, alignment=1
)
REF = ParagraphStyle("Ref", parent=BODY, fontSize=10.5, leading=13.5, spaceAfter=1)
REFURL = ParagraphStyle(
    "RefUrl", parent=BODY, fontSize=8.5, leading=11, textColor=INK2, spaceAfter=7
)
CELL = ParagraphStyle("Cell", fontName="Sans", fontSize=9.5, leading=12, textColor=INK)
CELL_B = ParagraphStyle("CellB", parent=CELL, fontName="Sans-Bold")
CODE = ParagraphStyle(
    "Code",
    fontName="Mono",
    fontSize=8.8,
    leading=11.2,
    textColor=INK,
    leftIndent=14,
    spaceBefore=2,
    spaceAfter=10,
)


class FontsNotFoundError(FileNotFoundError):
    """The Liberation fonts the specification is typeset in are not installed."""


def font_dir() -> Path:
    """Locate the Liberation fonts: ``ADLAB_SPEC_FONT_DIR`` first, then the usual places.

    Returns:
        The directory holding every file in ``FONT_FILES``.

    Raises:
        FontsNotFoundError: When no candidate holds all of them.
    """
    candidates = [os.environ.get("ADLAB_SPEC_FONT_DIR", ""), *FONT_DIRS]
    for candidate in filter(None, candidates):
        path = Path(candidate)
        if all((path / file).is_file() for _, file in FONT_FILES):
            return path
    raise FontsNotFoundError(
        "Liberation fonts not found; install them (e.g. fonts-liberation) "
        "or set ADLAB_SPEC_FONT_DIR"
    )


def register_fonts() -> None:
    """Register the Sans and Mono families with ReportLab (needed before building)."""
    directory = font_dir()
    for name, file in FONT_FILES:
        pdfmetrics.registerFont(TTFont(name, str(directory / file)))
    pdfmetrics.registerFontFamily(
        "Sans", normal="Sans", bold="Sans-Bold", italic="Sans-Italic", boldItalic="Sans-BoldItalic"
    )


def code(text: str) -> str:
    """Inline monospace markup for use inside a paragraph."""
    return f'<font name="Mono" size="9.8">{text}</font>'


def h1(text: str) -> list[Flowable]:
    """A chapter heading; it feeds the table of contents and starts low on a page break."""
    return [CondPageBreak(140), Paragraph(text, H1S)]


def h2(text: str) -> Paragraph:
    """A section heading."""
    return Paragraph(text, H2S)


def h3(text: str) -> Paragraph:
    """A subsection heading."""
    return Paragraph(text, H3S)


def p(text: str, style: ParagraphStyle = BODY) -> Paragraph:
    """A body paragraph (or one in another style)."""
    return Paragraph(text, style)


def note(text: str) -> Paragraph:
    """A short bold-italic note."""
    return Paragraph(text, NOTE)


def pre(text: str) -> Preformatted:
    """A preformatted code block."""
    return Preformatted(text.strip("\n"), CODE)


def table(head: list[str], rows: Iterable[Iterable[str]], widths: list[float]) -> list[Flowable]:
    """A gridded table with a shaded header row that repeats across pages.

    Args:
        head: Header cells.
        rows: Body rows; each cell is paragraph markup.
        widths: Column widths in points.

    Returns:
        The table and the space after it.
    """
    data = [[Paragraph(h, CELL_B) for h in head]] + [[Paragraph(c, CELL) for c in r] for r in rows]
    grid = Table(data, colWidths=widths, repeatRows=1)
    grid.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
                ("GRID", (0, 0), (-1, -1), 0.35, GRID),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return [grid, Spacer(1, 8)]


def two_col(head: list[str], rows: Iterable[Iterable[str]], first: float = 118) -> list[Flowable]:
    """A two-column table whose second column takes the rest of the width."""
    return table(head, rows, [first, FULL - first])


def bullets(items: Iterable[str]) -> ListFlowable:
    """A bulleted list of body paragraphs."""
    return ListFlowable(
        [ListItem(Paragraph(i, BODY), leftIndent=12, value="•") for i in items],
        bulletType="bullet",
        start="•",
        leftIndent=12,
        bulletFontName="Sans",
        bulletFontSize=10.8,
    )


def family(title: str, vms: str, first: str, second: str) -> list[Flowable]:
    """A catalog entry: bold title, VM line and two paragraphs, kept together at its head."""
    return [
        KeepTogether([Paragraph(title, H3S), Paragraph(vms, VMS), Paragraph(first, BODY)]),
        Paragraph(second, BODY),
    ]


def refs(items: Iterable[tuple[str, str]]) -> list[Flowable]:
    """References as label and URL pairs."""
    out: list[Flowable] = []
    for label, url in items:
        out.append(Paragraph(label, REF))
        out.append(Paragraph(url, REFURL))
    return out
