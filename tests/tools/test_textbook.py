"""The study text's HTML assembly, and its PDF when Chromium is installed."""

import os
import shutil
from pathlib import Path

import pytest

pytest.importorskip("markdown")
pytest.importorskip("pypdf")

from pypdf import PdfReader  # after the optional-dependency checks

from tools.textbook import build, document
from tools.textbook.document import Heading, HeadingKind

SOURCES = document.find_sources(Path("docs/learn"))
SOURCE = Path("docs/learn/ad-01-cerberus")
MAX_COMMITTED_BYTES = 1024 * 1024  # the pre-commit hook's check-added-large-files limit


def test_a_known_callout_becomes_a_styled_box():
    html = document.render_markdown("> **Key point.** The forest is the boundary.")

    assert '<blockquote class="box keypoint">' in document.style_callouts(html)


def test_an_unknown_bold_label_stays_a_plain_quote():
    html = document.render_markdown("> **Remember.** Something.")

    assert document.style_callouts(html) == html


def test_an_svg_image_becomes_a_captioned_figure(tmp_path):
    (tmp_path / "fig.svg").write_text('<?xml version="1.0"?><svg id="x"></svg>', encoding="utf-8")
    html = document.render_markdown("![Figure 9.1 — The exchanges.](fig.svg)")

    figure = document.inline_figures(html, tmp_path)

    assert '<figure><svg id="x"></svg>' in figure
    assert "<b>Figure 9.1</b> — The exchanges." in figure
    assert "<?xml" not in figure


def test_identifiers_do_not_break_across_lines():
    wrapped = document.keep_identifiers_together("<p>AD-01 and RFC 4120 and MS-KILE.</p>")

    assert wrapped.count('<span class="nb">') == 3


def test_identifiers_inside_attributes_are_left_alone():
    html = '<img alt="AD-01" src="x">'

    assert document.keep_identifiers_together(html) == html


def test_headings_get_unique_ids_and_contents_entries():
    html = (
        '<h1 class="part" data-label="Part I" id="part-1">Identity</h1>'
        '<h1 data-label="Chapter 1">Basics</h1><h2>1.1 Terms</h2><h2>1.1 Terms</h2>'
        '<h1 class="notoc">Contents</h1>'
    )

    body, headings = document.collect_headings(html)

    assert [item.kind for item in headings] == [
        HeadingKind.PART,
        HeadingKind.CHAPTER,
        HeadingKind.SECTION,
        HeadingKind.SECTION,
    ]
    assert [item.anchor for item in headings] == ["part-1", "basics", "1-1-terms", "1-1-terms-2"]
    assert headings[1].label == "Chapter 1"
    assert 'id="contents"' in body


def test_the_contents_list_parts_and_chapters_with_pages():
    headings = [
        Heading(HeadingKind.PART, "p1", "Identity", "Part I"),
        Heading(HeadingKind.CHAPTER, "c1", "Basics", "Chapter 1"),
        Heading(HeadingKind.SECTION, "s1", "1.1 Terms", ""),
    ]

    placeholder = document.render_toc(headings, None)
    final = document.render_toc(headings, {"p1": 6, "c1": 7, "s1": 7})

    assert placeholder.count(document.PAGE_PLACEHOLDER) == 2
    assert '<span class="toc-page">7</span>' in final
    assert "1.1 Terms" not in final
    assert 'href="#s1"' in document.render_section_links(headings)


def write_book(directory, text):
    directory.mkdir()
    (directory / "book.yaml").write_text(text, encoding="utf-8")
    return directory


BOOK = """
title: Local Administration
subtitle: Studied Through the AD-03 Echo Lab
edition: First edition
output: Local.pdf
"""


def test_the_cover_says_what_the_sources_say(tmp_path):
    book = document.load_book(write_book(tmp_path / "ad-03", BOOK))

    cover = document.render_cover(book)

    assert ">Local Administration</h1>" in cover
    assert 'Studied Through the <span class="nb">AD-03</span> Echo Lab' in cover
    assert ">First edition</p>" in cover


def test_the_pdf_goes_beside_the_sources(tmp_path):
    book = document.load_book(write_book(tmp_path / "ad-03", BOOK))

    assert book.output == tmp_path / "Local.pdf"


def test_a_book_without_a_title_is_refused(tmp_path):
    source = write_book(tmp_path / "ad-03", BOOK.replace("title: Local Administration", ""))

    with pytest.raises(document.BookError, match=r"book\.yaml: .*title"):
        document.load_book(source)


def test_every_directory_with_a_book_is_found_in_order(tmp_path):
    for name in ("ad-03", "ad-01"):
        write_book(tmp_path / name, BOOK)
    (tmp_path / "notes").mkdir()

    assert [source.name for source in document.find_sources(tmp_path)] == ["ad-01", "ad-03"]


@pytest.mark.parametrize("source", SOURCES, ids=lambda path: path.name)
def test_the_committed_sources_assemble(source):
    html, headings = document.build_html(source, None)

    chapters = [item.label for item in headings if item.label.startswith("Chapter")]
    assert chapters == [f"Chapter {number}" for number in range(1, len(chapters) + 1)]
    figures = list((source / "figures").glob("*.svg"))
    assert html.count("<figure>") == len(figures) > 0
    assert "<img" not in html


@pytest.mark.parametrize("source", SOURCES, ids=lambda path: path.name)
def test_the_committed_pdf_fits_the_large_file_hook(source):
    assert document.load_book(source).output.stat().st_size < MAX_COMMITTED_BYTES


def test_a_missing_browser_is_reported(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pytest.raises(build.ChromiumNotFoundError, match="Chromium"):
        build.find_chromium()


@pytest.mark.skipif(
    bool(os.environ.get("CI")),
    reason="the CI runner's Chromium aborts when starting its sandbox; build locally instead",
)
def test_the_textbook_builds_with_an_outline(tmp_path):
    try:
        build.find_chromium()
    except build.ChromiumNotFoundError:
        pytest.skip("Chromium is not installed")
    out = tmp_path / "book.pdf"

    pages = build.build_textbook(SOURCE, out)

    assert pages > 100
    assert len(PdfReader(out).outline) > 0
