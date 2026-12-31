"""What ``adlab install`` would do about each template the installation file declares."""

import re
from datetime import UTC, date, datetime, timedelta

import pytest
import yaml

from adlab.engine.images import (
    BASE_LIFETIME,
    DeclaredImage,
    build_record,
    find_build_time,
    needs_new_base,
    plan_image,
)
from adlab.engine.installer import Action, Kind
from adlab.errors import ImageError
from adlab.models.image import ImageDefinitions
from adlab.settings import IMAGES_PATH, REPO_ROOT
from tests.templates import NAMES, TEMPLATES, make_record

DEFINITIONS = ImageDefinitions.model_validate(yaml.safe_load(IMAGES_PATH.read_text())).images
NOW = datetime(2026, 12, 31, 12, tzinfo=UTC)
BASE_BUILT = datetime(2026, 11, 29, 15, 14, 55, tzinfo=UTC)


def declare(vm_id, *, record=None, template=None, base=None):
    image = NAMES[vm_id - vm_id % 10 + 1]
    return DeclaredImage(image, vm_id, DEFINITIONS[image], record, template, base)


# ── the plan ────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("vm_id", [9001, 9011, 9021])
def test_recorded_and_unaltered_template_needs_nothing(vm_id):
    declared = declare(vm_id, record=make_record(vm_id), template=TEMPLATES[vm_id])

    assert plan_image(declared, NOW) is None


def test_missing_release_is_built_from_a_new_base():
    change = plan_image(declare(9012), NOW)

    assert (change.action, change.wanted.kind) == (Action.CREATE, Kind.IMAGE)
    assert change.wanted.name == "win11-ent-r002"
    assert change.wanted.values == {
        "vm": "9012",
        "base": "9010, built first",
        "media": "Win11_26H2_Enterprise_Eval_en-us.iso, virtio-win-0.1.285.iso",
        "license": "Microsoft's evaluation license terms for Windows 11 Enterprise "
        "(https://www.microsoft.com/en-us/evalcenter/evaluate-windows-11-enterprise)",
    }


def test_old_base_is_replaced_and_the_plan_says_so():
    change = plan_image(declare(9012, base=TEMPLATES[9010]), NOW)

    assert change.wanted.values["base"] == "9010, built again: the last one is from 2026-11-29"


def test_recent_base_is_used_again():
    now = BASE_BUILT + timedelta(days=1)

    change = plan_image(declare(9012, base=TEMPLATES[9010]), now)

    assert change.wanted.values["base"] == "9010, the one built on 2026-11-29"


def test_vm_that_is_not_the_base_is_never_replaced():
    stranger = {**TEMPLATES[9010], "name": "somebody-elses"}

    change = plan_image(declare(9012, base=stranger), NOW)

    assert change.action is Action.BY_HAND
    assert "VM 9010 is somebody-elses" in change.wanted.values["to do"]


def test_unrecorded_template_is_adopted():
    change = plan_image(declare(9011, template=TEMPLATES[9011], base=TEMPLATES[9010]), NOW)

    assert (change.action, change.wanted.name) == (Action.ADOPT, "win11-ent-r001")


def test_evaluation_nobody_can_date_is_not_adopted():
    """Without its base, or with a newer one, nobody knows when the evaluation started."""
    newer = {**TEMPLATES[9010], "description": "Built by Packer on 2026-12-20T00:00:00Z"}

    for base in (None, newer):
        change = plan_image(declare(9011, template=TEMPLATES[9011], base=base), NOW)

        assert change.action is Action.BY_HAND
        assert "nobody can tell when its evaluation ends" in change.wanted.values["to do"]
        assert "declare 9012" in change.wanted.values["to do"]


def test_another_vm_under_the_id_stops_only_this_image():
    change = plan_image(declare(9011, template={**TEMPLATES[9011], "name": "my-vm"}), NOW)

    assert change.action is Action.BY_HAND
    assert change.wanted.values["to do"].startswith("VM 9011 is my-vm, not tpl-win11-ent-r001")


@pytest.mark.parametrize(
    ("change", "to_do"),
    [
        (
            {"template": "0"},
            "VM 9001 is not a template, so its build stopped half-way: destroy it on the node",
        ),
        ({"sata2": "local:iso/x.iso,media=cdrom"}, "a CD in sata2; declare 9002"),
        ({"description": "?"}, "nobody can tell when ws2022-core-r001 was built; declare 9002"),
    ],
)
def test_template_that_cannot_be_released_is_left_to_the_operator(change, to_do):
    """Otherwise the installation would stop at it every time."""
    plan = plan_image(declare(9001, template={**TEMPLATES[9001], **change}), NOW)

    assert plan.action is Action.BY_HAND
    assert to_do in plan.wanted.values["to do"]


def test_card_on_another_bridge_does_not_stop_an_adoption():
    """The installer moves it, as it does after a build."""
    template = {**TEMPLATES[9001], "net0": "virtio=02:00:00:00:90:01,bridge=vmbr0,firewall=0"}

    assert plan_image(declare(9001, template=template), NOW).action is Action.ADOPT


def test_release_that_cannot_be_used_asks_for_the_next_revision():
    expired = make_record(9011, evaluation_end=date(2026, 12, 31))

    change = plan_image(declare(9011, record=expired, template=TEMPLATES[9011]), NOW)

    assert change.action is Action.BY_HAND
    assert "its evaluation ended on 2026-12-31" in change.wanted.values["to do"]
    assert "declare 9012 in the installation file" in change.wanted.values["to do"]


def test_last_revision_of_an_image_has_no_next_one():
    change = plan_image(declare(9019, template={**TEMPLATES[9011], "name": "my-vm"}), NOW)

    assert "no VM ID is left" in change.wanted.values["to do"]


def test_id_of_another_image_is_refused():
    declared = DeclaredImage("win11-ent", 9002, DEFINITIONS["win11-ent"], None, None, None)

    change = plan_image(declared, NOW)

    assert change.action is Action.BY_HAND
    assert "from 9011 to 9019" in change.wanted.values["to do"]


def test_probe_is_made_on_the_node_and_then_adopted():
    by_hand = plan_image(declare(9022), NOW)
    made = plan_image(declare(9021, template=TEMPLATES[9021]), NOW)

    assert by_hand.action is Action.BY_HAND
    assert by_hand.wanted.values["to do"] == (
        "run as root on the node: REVISION=r002 VMID=9022 scripts/build-probe-template.sh"
    )
    assert made.action is Action.ADOPT


# ── the base ────────────────────────────────────────────────────────────────────────────


def test_base_is_used_for_a_week():
    assert not needs_new_base(TEMPLATES[9010], BASE_BUILT + BASE_LIFETIME)
    assert needs_new_base(TEMPLATES[9010], BASE_BUILT + BASE_LIFETIME + timedelta(seconds=1))
    assert needs_new_base(None, NOW)
    assert needs_new_base({**TEMPLATES[9010], "description": ""}, NOW)
    assert needs_new_base({**TEMPLATES[9010], "template": "0"}, BASE_BUILT)


def test_time_of_a_build_comes_from_the_description():
    assert find_build_time(TEMPLATES[9010]) == BASE_BUILT
    assert find_build_time({"description": "2026-13-99T00:00:00Z"}) is None
    assert find_build_time({}) is None


# ── the record ──────────────────────────────────────────────────────────────────────────


def test_record_of_a_windows_client_ends_a_day_early():
    """Windows was activated during the base's build, which may have begun the day before."""
    declared = declare(9011, template=TEMPLATES[9011], base=TEMPLATES[9010])

    record = build_record(declared, "pve01", "local-lvm")

    assert record.release == "win11-ent-r001"
    assert record.base_built_at == BASE_BUILT
    assert record.evaluation_end == date(2027, 2, 26)
    assert record.fingerprint == make_record(9011).fingerprint
    assert [source.name for source in record.sources] == [
        "Win11_26H2_Enterprise_Eval_en-us.iso",
        "virtio-win-0.1.285.iso",
    ]


def test_record_of_a_server_never_ends():
    declared = declare(9001, template=TEMPLATES[9001], base=TEMPLATES[9000])

    assert build_record(declared, "pve01", "local-lvm").evaluation_end is None


def test_template_with_a_leftover_is_not_recorded():
    dirty = {**TEMPLATES[9001], "cipassword": "**********"}

    with pytest.raises(ImageError, match=r"ws2022-core-r001 \(9001\).*a value for cipassword"):
        build_record(declare(9001, template=dirty), "pve01", "local-lvm")


def test_template_without_a_date_is_not_recorded():
    undated = {**TEMPLATES[9001], "description": "?"}

    with pytest.raises(ImageError, match="when it was built"):
        build_record(declare(9001, template=undated), "pve01", "local-lvm")


# ── the definitions ─────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("image", ["ws2022-core", "win11-ent"])
def test_packer_has_every_variable_it_is_given(image):
    definition = DEFINITIONS[image]
    text = (REPO_ROOT / "packer" / definition.directory / "variables.pkr.hcl").read_text()
    defaults = dict(re.findall(r'variable "(\w+)" \{[^}]*?default\s+= "?([^"\n]*)"?', text))

    assert defaults["base_vm_id"] == str(definition.base_vm_id)
    assert {"proxmox_node", "vm_id", "image_revision", "winrm_allowed_from"} <= defaults.keys()
    for medium in definition.media:
        assert defaults[medium.variable] == f"local:iso/{medium.name}"


def test_probes_script_uses_the_same_cloud_image():
    definition = DEFINITIONS["probe-debian"]
    script = (REPO_ROOT / definition.script).read_text()
    (medium,) = definition.media
    version = re.search(r'IMAGE_VERSION="(.+)"', script)[1]

    assert f'IMAGE_SHA512="{medium.digest.removeprefix("sha512:")}"' in script
    assert medium.name == f"debian-13-genericcloud-amd64-{version}.qcow2"
    assert medium.page.endswith(f"/{version}/")


def test_every_image_a_family_may_use_is_defined():
    assert set(DEFINITIONS) == set(NAMES.values())
