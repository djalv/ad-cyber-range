"""``packer/BUILDS.md`` is made from the records of the released images."""

from datetime import date

from adlab.models.image import ImageRecord
from adlab.service.image_catalog import load_definitions
from tests.templates import make_record
from tools.builds import DOCUMENT, load_records, render_builds


def test_document_is_up_to_date():
    """``make builds`` writes it."""
    assert DOCUMENT.read_text(encoding="utf-8") == render_builds(load_records())


def test_every_record_is_of_an_image_somebody_can_build():
    assert {record.image for record in load_records()} <= load_definitions().keys()


def test_newest_release_comes_first():
    text = render_builds([make_record(9001), make_record(9021)])

    assert text.index("## `probe-debian-r001`") < text.index("## `ws2022-core-r001`")


def test_release_says_what_identifies_it():
    record = make_record(
        9011,
        evaluation_end=date(2027, 2, 26),
        details={"Edition": "Enterprise | Evaluation"},
        notes="It was cloned twice.",
    )

    text = render_builds([record])

    assert "| Template | VM 9011 on `pve01`, storage `local-lvm` |" in text
    assert "| Evaluation | ends on **2027-02-26** |" in text
    assert f"SHA-256 `{record.sources[0].digest.partition(':')[2]}`" in text
    assert "| Edition | Enterprise \\| Evaluation |" in text
    assert f"| Fingerprint | `{record.fingerprint}` |" in text
    assert text.endswith("\nIt was cloned twice.\n")


def test_removed_release_stays_in_the_document():
    record = make_record(9001, removed_at="2027-03-01T10:00:00Z")

    text = render_builds([ImageRecord.model_validate(record.model_dump())])

    assert "| Removed | 2027-03-01 |" in text
    assert "| Evaluation | no end |" in text
