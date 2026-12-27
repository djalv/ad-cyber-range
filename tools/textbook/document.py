"""Turn a study text's Markdown chapters into one printable HTML document.

A text is a directory of ``docs/learn/`` with a ``book.yaml``, which says what its cover shows and
where its PDF goes. Its chapters, in ``chapters/``, are read in file-name order. Everything here
is a pure text transformation, so it is tested without a browser; ``build.py`` prints the result
with Chromium.
"""

import html
import re
from dataclasses import dataclass, fields
from enum import Enum
from pathlib import Path

import markdown
import yaml

BOOK_FILE = "book.yaml"
STYLE = Path(__file__).with_name("style.css")  # print layout (A4), the same for every text

MARKDOWN_EXTENSIONS = [
    "tables",
    "fenced_code",
    "attr_list",
    "def_list",
    "footnotes",
    "sane_lists",
    "md_in_html",
]

# A blockquote that opens with one of these bold labels becomes a styled box (style.css).
CALLOUTS = {
    "Definition": "definition",
    "Note": "note",
    "Key point": "keypoint",
    "In the lab": "lab",
    "Caution": "caution",
    "Example": "example",
}

# The table of contents is rendered twice: first with this placeholder, then with the real page
# numbers. The placeholder has the width of a three-digit number, so the layout does not move.
PAGE_PLACEHOLDER = "000"

_FIGURE = re.compile(r'<p><img alt="([^"]*)" src="([^"]+)" ?/?></p>')
_CALLOUT = re.compile(r"<blockquote>\s*<p><strong>([^<]+)</strong>")
_HEADING = re.compile(r"<h([12])((?:\s[^>]*)?)>(.*?)</h\1>", flags=re.DOTALL)
# Identifiers such as AD-01, RFC 4120 or MS-KILE must not break across lines.
_IDENTIFIER = re.compile(r'(?<![\w/."-])(AD-\d\d|RFC \d+|MS-[A-Z]+)(?![\w-])')


class HeadingKind(str, Enum):
    """What a heading opens: a part, a chapter (or front or back matter) or a section."""

    PART = "part"
    CHAPTER = "chapter"
    SECTION = "section"


@dataclass(frozen=True)
class Heading:
    """A heading that appears in the table of contents and the PDF outline.

    Args:
        kind: Part, chapter or section.
        anchor: The HTML id, which is also the PDF named destination.
        title: The heading text, without markup.
        label: The label shown before the title, such as ``Chapter 9``; empty when none.
    """

    kind: HeadingKind
    anchor: str
    title: str
    label: str


class BookError(ValueError):
    """A ``book.yaml`` lacks something the cover or the build needs."""


@dataclass(frozen=True)
class Book:
    """A study text, as its ``book.yaml`` describes it.

    Args:
        title: The cover's title, which is also the document's.
        subtitle: The line under it.
        edition: The edition and its date.
        output: The PDF; ``book.yaml`` gives its name, and it goes beside the sources.
    """

    title: str
    subtitle: str
    edition: str
    output: Path


def find_sources(root: Path) -> list[Path]:
    """Find every study text's directory.

    Args:
        root: The directory that holds them.

    Returns:
        The directories with a ``book.yaml``, in name order.
    """
    return sorted(path.parent for path in root.glob(f"*/{BOOK_FILE}"))


def load_book(source: Path) -> Book:
    """Read what a study text says about itself.

    Args:
        source: The study text's directory.

    Returns:
        The book.

    Raises:
        BookError: If something is missing.
    """
    path = source / BOOK_FILE
    values = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    missing = [field.name for field in fields(Book) if not values.get(field.name)]
    if missing:
        raise BookError(f"{path}: it does not say its {', '.join(missing)}")
    return Book(
        title=values["title"],
        subtitle=values["subtitle"],
        edition=values["edition"],
        output=source.parent / values["output"],
    )


def render_markdown(text: str) -> str:
    """Convert one chapter from Markdown to HTML.

    Args:
        text: The chapter's Markdown.

    Returns:
        The HTML fragment.
    """
    converter = markdown.Markdown(
        extensions=MARKDOWN_EXTENSIONS,
        extension_configs={"footnotes": {"UNIQUE_IDS": True}},
    )
    return converter.convert(text)


def inline_figures(body: str, root: Path) -> str:
    """Replace each paragraph that holds only an SVG image with a captioned figure.

    The SVG is inlined so its text uses the document's fonts; the image's alt text becomes the
    caption, with its leading ``Figure N.M`` in bold.

    Args:
        body: The HTML of the chapters.
        root: The directory the image paths are relative to.

    Returns:
        The HTML with the figures inlined.
    """

    def figure(match: re.Match[str]) -> str:
        caption = html.escape(html.unescape(match.group(1)))
        caption = re.sub(r"^(Figure [0-9.]+)", r"<b>\1</b>", caption)
        svg = (root / match.group(2)).read_text(encoding="utf-8")
        svg = re.sub(r"<\?xml[^>]*\?>", "", svg)
        return f"<figure>{svg}<figcaption>{caption}</figcaption></figure>"

    return _FIGURE.sub(figure, body)


def style_callouts(body: str) -> str:
    """Give a blockquote that opens with a known bold label its box class.

    Args:
        body: The HTML of the chapters.

    Returns:
        The HTML with the boxes classed.
    """

    def box(match: re.Match[str]) -> str:
        css_class = CALLOUTS.get(match.group(1).rstrip("."))
        if css_class is None:
            return match.group(0)
        return f'<blockquote class="box {css_class}">\n<p><strong>{match.group(1)}</strong>'

    return _CALLOUT.sub(box, body)


def keep_identifiers_together(body: str) -> str:
    """Wrap identifiers such as ``AD-01`` so a line never breaks inside them.

    Run it before the figures are inlined: it must not touch the text inside an SVG.

    Args:
        body: The HTML of the chapters.

    Returns:
        The HTML with the identifiers wrapped.
    """
    return _IDENTIFIER.sub(r'<span class="nb">\1</span>', body)


def _attribute(attributes: str, name: str) -> str:
    """Return the value of one HTML attribute, or an empty string."""
    found = re.search(rf'{name}="([^"]*)"', attributes)
    return found.group(1) if found else ""


def _slug(text: str) -> str:
    """An id derived from heading text: lower case, words joined by hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _kind(level: int, css_class: str) -> HeadingKind:
    """Classify a heading by its level and class."""
    if "part" in css_class.split():
        return HeadingKind.PART
    return HeadingKind.CHAPTER if level == 1 else HeadingKind.SECTION


def collect_headings(body: str) -> tuple[str, list[Heading]]:
    """Give every h1 and h2 a unique id and list those that belong in the contents.

    A heading keeps an explicit id; otherwise its id is derived from its text. A heading with
    the class ``notoc`` gets an id but is not listed.

    Args:
        body: The HTML of the chapters.

    Returns:
        The HTML with ids on every heading, and the headings to list, in document order.
    """
    headings: list[Heading] = []
    seen: set[str] = set()

    def heading(match: re.Match[str]) -> str:
        level, attributes, inner = int(match.group(1)), match.group(2) or "", match.group(3)
        title = re.sub(r"<[^>]+>", "", inner)
        anchor = _attribute(attributes, "id") or _slug(title)
        base, number = anchor, 2
        while anchor in seen:
            anchor, number = f"{base}-{number}", number + 1
        seen.add(anchor)
        css_class = _attribute(attributes, "class")
        if "notoc" not in css_class.split():
            label = _attribute(attributes, "data-label")
            headings.append(Heading(_kind(level, css_class), anchor, title, label))
        attributes = re.sub(r'\s*id="[^"]*"', "", attributes)
        return f'<h{level} id="{anchor}"{attributes}>{inner}</h{level}>'

    return _HEADING.sub(heading, body), headings


def render_toc(headings: list[Heading], pages: dict[str, int] | None) -> str:
    """Render the table of contents: parts and chapters, with their page numbers.

    Args:
        headings: The document's headings, in order.
        pages: Page number per anchor; ``None`` renders the placeholder instead.

    Returns:
        The contents page's HTML.
    """
    rows = []
    for item in headings:
        if item.kind is HeadingKind.SECTION:
            continue
        page = str(pages.get(item.anchor, "")) if pages is not None else PAGE_PLACEHOLDER
        label = f'<span class="toc-num">{item.label}</span>' if item.label else ""
        rows.append(
            f'<li class="toc-{item.kind.value}"><a href="#{item.anchor}">'
            f'<span class="toc-text">{label}{item.title}</span>'
            f'<span class="toc-page">{page}</span></a></li>'
        )
    return (
        '<nav class="toc"><h1 class="notoc" id="contents">Contents</h1><ol>'
        + "".join(rows)
        + "</ol></nav>"
    )


def render_section_links(headings: list[Heading]) -> str:
    """Render hidden links to every section.

    Chromium writes a PDF named destination only for an element some link points to. These
    links give every section one, so the outline can reach the sections too.

    Args:
        headings: The document's headings.

    Returns:
        A hidden block of links.
    """
    links = "".join(
        f'<a href="#{item.anchor}"></a>' for item in headings if item.kind is HeadingKind.SECTION
    )
    return f'<div class="hidden-links">{links}</div>'


def render_cover(book: Book) -> str:
    """Render the cover page.

    Args:
        book: What the cover shows.

    Returns:
        The cover's HTML.
    """
    subtitle = keep_identifiers_together(html.escape(book.subtitle))
    return f"""
<section class="cover">
  <div class="cover-rule"></div>
  <p class="cover-series">AD Cyber Range · Study Text</p>
  <h1 class="notoc cover-title">{html.escape(book.title)}</h1>
  <p class="cover-subtitle">{subtitle}</p>
  <div class="cover-rule"></div>
  <p class="cover-edition">{html.escape(book.edition)}</p>
  <p class="cover-note">For authorized identity-security training in disposable, isolated
  laboratories. This text explains concepts and defenses; it contains no solution to any
  exercise.</p>
</section>"""


def build_html(source: Path, pages: dict[str, int] | None) -> tuple[str, list[Heading]]:
    """Assemble the whole document from the chapters, the figures and the stylesheet.

    Args:
        source: The study text's directory (``book.yaml``, ``chapters/``, ``figures/``).
        pages: Page number per anchor for the contents, or ``None`` for the first pass.

    Returns:
        The HTML document and its headings.
    """
    book = load_book(source)
    chapters = sorted((source / "chapters").glob("*.md"))
    body = "\n".join(render_markdown(path.read_text(encoding="utf-8")) for path in chapters)
    body = style_callouts(inline_figures(keep_identifiers_together(body), source))
    body, headings = collect_headings(body)
    css = STYLE.read_text(encoding="utf-8")
    document = (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f"<title>{html.escape(book.title)}</title><style>{css}</style></head><body>"
        f"{render_cover(book)}{render_toc(headings, pages)}{render_section_links(headings)}"
        f"<main>{body}</main></body></html>"
    )
    return document, headings
