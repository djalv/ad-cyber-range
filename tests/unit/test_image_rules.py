"""Which template a run may be made from: the rules over the image catalog and Proxmox's facts."""

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from adlab.models.image import ImageRecord, name_release
from adlab.preflight import Verdict
from adlab.preflight.images import (
    check_release,
    compute_fingerprint,
    find_leftovers,
    merge_findings,
)
from adlab.preflight.platform import Finding
from tests.templates import TEMPLATES, make_record

TODAY = date(2026, 12, 31)
WIN11 = TEMPLATES[9011]


def judge(record, settings, today=TODAY):
    return check_release("win11-ent", 9011, record, settings, today)


# ── the record ──────────────────────────────────────────────────────────────────────────


def test_release_is_named_after_its_image_and_the_last_digit_of_its_id():
    assert name_release("win11-ent", 9012) == "win11-ent-r002"


def test_record_knows_the_image_of_its_release():
    assert make_record(9011).image == "win11-ent"


@pytest.mark.parametrize(
    "change",
    [
        {"vm_id": 9012},  # r001 is 9011
        {"vm_id": 9010},  # a base
        {"release": "win11-ent"},
        {"fingerprint": "abc"},
        {"built_at": datetime(2026, 11, 29)},  # noqa: DTZ001  # a time without a zone is refused
        {"password": "x"},
    ],
)
def test_record_that_contradicts_itself_is_refused(change):
    document = {**make_record(9011).model_dump(), **change}

    with pytest.raises(ValidationError):
        ImageRecord.model_validate(document)


# ── the fingerprint ─────────────────────────────────────────────────────────────────────


def test_fingerprint_does_not_depend_on_the_order_nor_on_proxmoxs_own_digest():
    shuffled = dict(reversed(WIN11.items()))

    assert compute_fingerprint(shuffled) == compute_fingerprint(WIN11)
    assert compute_fingerprint({**WIN11, "digest": "other"}) == compute_fingerprint(WIN11)


@pytest.mark.parametrize(
    "change", [{"memory": "8192"}, {"vmgenid": "another"}, {"cipassword": "**********"}]
)
def test_fingerprint_follows_every_setting(change):
    assert compute_fingerprint({**WIN11, **change}) != compute_fingerprint(WIN11)


# ── what stays in a template ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("vm_id", [9001, 9011, 9021])
def test_released_template_has_nothing_left_in_it(vm_id):
    assert find_leftovers(TEMPLATES[vm_id]) == ()


@pytest.mark.parametrize(
    ("change", "leftover"),
    [
        ({"template": "0"}, "it is not a template"),
        ({"sata2": "adlab-build:iso/packer123.iso,media=cdrom,size=1M"}, "a CD in sata2"),
        ({"cipassword": "**********"}, "a value for cipassword"),
        ({"sshkeys": "ssh-ed25519"}, "a value for sshkeys"),
        ({"cicustom": "user=adlab-build:snippets/x.yaml"}, "a value for cicustom"),
        ({"net0": "virtio=D6:00:00:00:00:01,bridge=vmbr0"}, "net0 outside vmbr1"),
        ({"net0": "virtio=D6:00:00:00:00:01,bridge=vmbr1"}, "net0 with its link up"),
        ({"net1": "virtio=D6:00:00:00:00:02,bridge=vmbr10,link_down=1"}, "net1 outside vmbr1"),
    ],
)
def test_leftover_of_the_build_is_named(change, leftover):
    assert find_leftovers({**WIN11, **change}) == (leftover,)


def test_leftover_never_quotes_the_value():
    leftovers = find_leftovers({**WIN11, "cipassword": "Hunter2-boot"})

    assert "Hunter2-boot" not in " ".join(leftovers)


# ── the verdict on a template ───────────────────────────────────────────────────────────


def test_recorded_template_passes_and_says_when_it_ends():
    finding = judge(make_record(9011, evaluation_end=date(2027, 2, 26)), WIN11)

    assert finding == Finding(Verdict.PASS, "win11-ent-r001 (9011), evaluation until 2027-02-26")


def test_template_without_an_evaluation_never_ends():
    finding = check_release(
        "ws2022-core", 9001, make_record(9001), TEMPLATES[9001], date(2099, 1, 1)
    )

    assert finding == Finding(Verdict.PASS, "ws2022-core-r001 (9001)")


@pytest.mark.parametrize(
    ("record", "settings", "problem"),
    [
        (None, WIN11, "win11-ent-r001 (9011) is not in the image catalog"),
        (make_record(9011), None, "win11-ent-r001 (9011) is missing"),
        (make_record(9011), {**WIN11, "memory": "8192"}, "win11-ent-r001 (9011) was altered"),
        (
            make_record(9011, removed_at=datetime(2026, 12, 30, tzinfo=UTC)),
            None,
            "win11-ent-r001 (9011) was removed on 2026-12-30",
        ),
    ],
)
def test_template_that_cannot_be_trusted_fails(record, settings, problem):
    finding = judge(record, settings)

    assert finding.verdict is Verdict.FAIL
    assert finding.detail.startswith(problem)


@pytest.mark.parametrize(
    ("today", "verdict", "says"),
    [
        (date(2027, 2, 4), Verdict.PASS, "evaluation until 2027-02-26"),
        (date(2027, 2, 5), Verdict.WARN, "its evaluation ends on 2027-02-26, in 21 days"),
        (date(2027, 2, 25), Verdict.WARN, "in 1 day"),
        (date(2027, 2, 26), Verdict.FAIL, "its evaluation ended on 2027-02-26"),
    ],
)
def test_evaluation_warns_three_weeks_before_and_then_refuses(today, verdict, says):
    finding = judge(make_record(9011, evaluation_end=date(2027, 2, 26)), WIN11, today)

    assert finding.verdict is verdict
    assert says in finding.detail


def test_worst_verdict_wins_and_only_what_is_wrong_is_told():
    good = Finding(Verdict.PASS, "a")
    late, bad = Finding(Verdict.WARN, "b"), Finding(Verdict.FAIL, "c")

    assert merge_findings([good, good]) == Finding(Verdict.PASS, "a, a")
    assert merge_findings([good, late]) == Finding(Verdict.WARN, "b")
    assert merge_findings([bad, good, late]) == Finding(Verdict.FAIL, "c; b")
