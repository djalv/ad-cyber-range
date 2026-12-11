"""Print the study text to PDF: ``python -m tools.textbook.build [SOURCE] [OUT]``.

Chromium prints the HTML that ``document.py`` assembles, twice: the first pass gives the page of
every heading (read back from the PDF's named destinations), the second prints the contents with
those page numbers. The outline (bookmarks) is then added with pypdf.

Chromium's tagged-PDF output is turned off: the structure tree doubles the file's size, and the
repository's pre-commit hook refuses files over 1 MiB.
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import IndirectObject

from tools.textbook.document import Heading, HeadingKind, build_html

DEFAULT_SOURCE = Path("docs/learn/ad-01-cerberus")
DEFAULT_OUT = Path("docs/learn/AD-Fundamentals-Cerberus.pdf")
CHROMIUM_NAMES = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable")


class ChromiumNotFoundError(FileNotFoundError):
    """No Chromium or Chrome executable is on PATH."""


def find_chromium() -> str:
    """Locate a Chromium-based browser.

    Returns:
        The path of the first executable found.

    Raises:
        ChromiumNotFoundError: When none of the known names is on PATH.
    """
    for name in CHROMIUM_NAMES:
        executable = shutil.which(name)
        if executable is not None:
            return executable
    names = ", ".join(CHROMIUM_NAMES)
    raise ChromiumNotFoundError(f"install Chromium or Chrome (looked for {names})")


def print_pdf(chromium: str, page: Path, out: Path) -> None:
    """Print an HTML file to PDF with headless Chromium.

    Args:
        chromium: The browser's executable.
        page: The HTML file to print.
        out: The PDF to write.
    """
    subprocess.run(  # noqa: S603  # fixed executable, argument list, no shell
        [
            chromium,
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--disable-pdf-tagging",
            f"--print-to-pdf={out}",
            page.as_uri(),
        ],
        check=True,
        capture_output=True,
    )


def read_pages(pdf: Path) -> dict[str, int]:
    """Read the page of every named destination, which Chromium writes for linked headings.

    Args:
        pdf: The printed PDF.

    Returns:
        The 1-based page number per heading anchor.
    """
    reader = PdfReader(pdf)
    return {
        str(name).lstrip("/"): reader.get_destination_page_number(destination) + 1
        for name, destination in reader.named_destinations.items()
    }


def _outline_title(item: Heading) -> str:
    """The bookmark text of a heading: its label and title."""
    return f"{item.label}: {item.title}" if item.label else item.title


def add_outline(pdf: Path, headings: list[Heading], pages: dict[str, int]) -> None:
    """Add bookmarks: parts and other top-level headings, chapters inside parts, sections inside.

    Front and back matter (preface, appendices) sit at the top level, beside the parts.

    Args:
        pdf: The PDF to rewrite in place.
        headings: The document's headings, in order.
        pages: The page per anchor.
    """
    writer = PdfWriter(clone_from=PdfReader(pdf))
    part: IndirectObject | None = None
    chapter: IndirectObject | None = None
    for item in headings:
        if item.anchor not in pages:
            continue
        index = pages[item.anchor] - 1
        if item.kind is HeadingKind.SECTION:
            writer.add_outline_item(title=item.title, page_number=index, parent=chapter)
            continue
        if item.kind is HeadingKind.PART:
            part = chapter = writer.add_outline_item(title=_outline_title(item), page_number=index)
            continue
        in_part = part is not None and item.label.startswith("Chapter")
        if not in_part:
            part = None
        chapter = writer.add_outline_item(
            title=_outline_title(item), page_number=index, parent=part
        )
    writer.page_mode = "/UseOutlines"
    writer.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
    with pdf.open("wb") as handle:
        writer.write(handle)


def build_textbook(source: Path, out: Path) -> int:
    """Build the study text's PDF.

    Args:
        source: The study text's directory.
        out: The PDF to write.

    Returns:
        The number of pages.
    """
    chromium = find_chromium()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        page = Path(work) / "book.html"
        document, headings = build_html(source, None)
        page.write_text(document, encoding="utf-8")
        print_pdf(chromium, page, out)
        pages = read_pages(out)
        document, headings = build_html(source, pages)
        page.write_text(document, encoding="utf-8")
        print_pdf(chromium, page, out)
    add_outline(out, headings, read_pages(out))
    return len(PdfReader(out).pages)


def main() -> None:
    """Build the PDF from the paths given on the command line, or the repository defaults."""
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SOURCE
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT  # noqa: PLR2004  # argv index
    print(f"saved    {out} ({build_textbook(source, out)} pages)")


if __name__ == "__main__":
    main()
