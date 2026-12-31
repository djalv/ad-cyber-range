"""The image catalog and what the use cases do with it: build, adopt, refuse and remove."""

from datetime import UTC, date, datetime, timedelta
from ipaddress import IPv4Address
from types import SimpleNamespace

import pytest
import yaml
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import EXIT_ERROR, EXIT_FAILED, app
from adlab.engine.installer import Action
from adlab.engine.ports import HostNode, HostStorage, StorageSpace, Uplink
from adlab.engine.runs import RunRegistry
from adlab.errors import CompileError, ImageError, InstallationError, ProviderError, RunError
from adlab.models import Mode
from adlab.service import DeploymentRequest
from adlab.service.image_catalog import list_records, save_record
from adlab.service.images import ImageWorkshop
from adlab.service.scenarios import load_installation
from adlab.settings import images_dir, installation_path, runs_dir
from tests.fakes import FakeImages
from tests.helpers import flat
from tests.templates import TEMPLATES, make_record

AD_01 = DeploymentRequest("AD-01")
NOW = FakeImages.NOW


def make_node(free_gb):
    space = StorageSpace(130, free_gb, accepts_disks=True)
    storages = (HostStorage("local-lvm", "lvmthin", space),)
    return HostNode(name="pve01", is_online=True, storages=storages)


NODE = make_node(free_gb=100)
UPLINK = Uplink(IPv4Address("192.168.1.240"), IPv4Address("192.168.1.1"))


@pytest.fixture
def declare(tmp_path, valid_installation):
    """Declare other templates in the installation file."""

    def _declare(**ids):
        node = valid_installation["resources"]["nodes"][0]
        for image, vm_id in ids.items():
            node["templates"][image.replace("_", "-")] = vm_id
        (tmp_path / "installation.yaml").write_text(yaml.safe_dump(valid_installation))

    return _declare


@pytest.fixture
def fake(lab):  # noqa: ARG001  # its installation file and its image catalog
    return FakeImages()


@pytest.fixture
def workshop(fake):
    """Build the workshop anew, as every command does: it reads the installation file."""

    def _build():
        return ImageWorkshop(
            installation=load_installation(installation_path()),
            host=fake,
            builder=fake,
            controller=SimpleNamespace(get_uplink=lambda: UPLINK),
            now=lambda: NOW,
        )

    return _build


def make(workshop):
    images = workshop()
    changes, _notes = images.plan(NODE)
    images.make(changes)
    return images


# ── the plan ────────────────────────────────────────────────────────────────────────────


def test_catalog_that_matches_the_node_needs_nothing(workshop):
    assert workshop().plan(NODE) == ((), ())


def test_new_revision_is_planned_when_the_installation_declares_it(workshop, declare):
    declare(win11_ent=9012)

    (change,), _ = workshop().plan(NODE)

    assert (change.action, change.wanted.name) == (Action.CREATE, "win11-ent-r002")


def obstruct_media(fake):
    fake.media.discard("Win11_26H2_Enterprise_Eval_en-us.iso")


def obstruct_tools(fake):
    fake.obstacles = ("PROXMOX_TOKEN is not set",)


@pytest.mark.parametrize(
    ("obstruct", "to_do"),
    [
        (
            obstruct_media,
            "download it from https://www.microsoft.com/en-us/evalcenter/download-windows-11-"
            "enterprise and put it on the storage local of pve01 as "
            "Win11_26H2_Enterprise_Eval_en-us.iso",
        ),
        (obstruct_tools, "PROXMOX_TOKEN is not set: load the controller's environment"),
    ],
)
def test_build_that_cannot_start_is_left_to_the_operator(workshop, declare, fake, obstruct, to_do):
    declare(win11_ent=9012)
    obstruct(fake)

    (change,), _ = workshop().plan(NODE)

    assert change.action is Action.BY_HAND
    assert to_do in change.wanted.values["to do"]


def test_build_waits_for_the_new_secret_of_its_token(workshop, declare):
    """The environment still holds the old one, and Packer would only find out half-way."""
    declare(win11_ent=9012)

    (change,), _ = workshop().plan(NODE, has_new_token=True)

    assert change.action is Action.BY_HAND
    assert "PROXMOX_TOKEN gets a new secret: load the" in change.wanted.values["to do"]


def test_build_waits_for_the_run_to_be_destroyed(workshop, declare, backend):
    service.deploy_run(AD_01, backend)
    declare(win11_ent=9012)

    (change,), _ = workshop().plan(NODE)

    assert change.action is Action.BY_HAND
    assert "destroy the run lab-local-01-0001 first" in change.wanted.values["to do"]


def test_build_that_would_fill_the_storage_is_not_offered(workshop, declare):
    """The image writes 33 GiB; 20% of 130 has to stay free."""
    declare(win11_ent=9012)

    (change,), _ = workshop().plan(make_node(free_gb=58))

    assert change.action is Action.BY_HAND
    assert "local-lvm has 58 GiB free" in change.wanted.values["to do"]


def test_builds_share_the_room_there_is(workshop, declare):
    """Each one fits alone; 19 and 33 GiB together would leave less than 26 free."""
    declare(ws2022_core=9002, win11_ent=9012)

    changes, _ = workshop().plan(make_node(free_gb=70))

    assert {change.wanted.name: change.action for change in changes} == {
        "ws2022-core-r002": Action.CREATE,
        "win11-ent-r002": Action.BY_HAND,
    }


def test_image_that_ends_soon_is_a_note(workshop):
    replace_record(9011, evaluation_end=date(2027, 1, 20))

    changes, notes = workshop().plan(NODE)

    assert changes == ()
    assert notes == (
        "win11-ent-r001 (9011): its evaluation ends on 2027-01-20, in 20 days; declare 9012 in the "
        "installation file, and adlab install builds it",
    )


def replace_record(vm_id, **changes):
    record = make_record(vm_id, **changes)
    (images_dir() / f"{record.release}-{vm_id}.yaml").unlink()
    save_record(record)


# ── the build ───────────────────────────────────────────────────────────────────────────


def test_missing_release_is_built_checked_and_recorded(workshop, declare, fake):
    declare(win11_ent=9012)

    images = make(workshop)

    assert fake.calls == [
        "verify Win11_26H2_Enterprise_Eval_en-us.iso",
        "verify virtio-win-0.1.285.iso",
        "build windows-client base",
        "build windows-client release",
        "attach 9012",
    ]
    record = next(r for r in list_records() if r.release == "win11-ent-r002")
    assert (record.node, record.vm_id, record.storage) == ("pve01", 9012, "local-lvm")
    assert record.evaluation_end == date(2027, 3, 30)
    assert record.code == "e3abf3b"
    assert record.license_accepted_at == NOW
    assert images.plan(NODE) == ((), ())


def test_packer_gets_what_was_verified_and_only_this_controller_may_enter(workshop, declare, fake):
    declare(win11_ent=9012)

    make(workshop)

    assert [build.variables for build in fake.builds] == [
        {
            "proxmox_node": "pve01",
            "base_vm_id": "9010",
            "vm_id": "9012",
            "image_revision": "r002",
            "winrm_allowed_from": "192.168.1.240",
            "windows_iso": "local:iso/Win11_26H2_Enterprise_Eval_en-us.iso",
            "virtio_iso": "local:iso/virtio-win-0.1.285.iso",
        }
    ] * 2


def test_old_release_stays_with_its_record(workshop, declare, fake):
    declare(win11_ent=9012)

    make(workshop)

    assert fake.templates[9011] == TEMPLATES[9011]
    assert {record.release for record in list_records()} == {
        "probe-debian-r001",
        "win11-ent-r001",
        "win11-ent-r002",
        "ws2022-core-r001",
    }


def test_recent_base_is_not_built_again(workshop, declare, fake):
    fake.templates[9010]["description"] = "Built by Packer on 2026-12-30T00:00:00Z"
    declare(win11_ent=9012)

    make(workshop)

    assert "build windows-client base" not in fake.calls
    assert "build windows-client release" in fake.calls


def test_release_is_not_built_without_its_base(workshop, declare, fake):
    declare(win11_ent=9012)
    fake.loses_the_base = True

    with pytest.raises(ImageError, match="9010 is not the base that was just built"):
        make(workshop)

    assert "build windows-client release" not in fake.calls


def test_every_medium_is_verified_before_the_first_build(workshop, declare, fake):
    declare(ws2022_core=9002, win11_ent=9012)

    make(workshop)

    verified = [call.startswith("verify") for call in fake.calls]
    assert verified == sorted(verified, reverse=True)
    assert sum(verified) == 3  # virtio-win is in both


def test_medium_nobody_can_trust_stops_everything(workshop, declare, fake):
    declare(win11_ent=9012)
    fake.errors["verify virtio-win-0.1.285.iso"] = ProviderError("checksum mismatch")

    with pytest.raises(ProviderError, match="checksum mismatch"):
        make(workshop)

    assert fake.builds == []


def test_template_with_something_left_in_it_is_not_recorded(workshop, declare, fake):
    declare(win11_ent=9012)
    fake.leftover = {"sata2": "adlab-build:iso/packer1.iso,media=cdrom"}

    with pytest.raises(ImageError, match="a CD in sata2"):
        make(workshop)

    assert "win11-ent-r002" not in {record.release for record in list_records()}


def test_interrupted_build_goes_on_without_building_again(workshop, declare, fake):
    declare(win11_ent=9012)
    fake.errors["attach 9012"] = ProviderError("cannot reach the Proxmox API")
    with pytest.raises(ProviderError):
        make(workshop)
    fake.errors.clear()
    fake.calls.clear()

    images = make(workshop)

    assert fake.calls == ["attach 9012"]
    assert images.plan(NODE) == ((), ())


def test_log_of_a_build_is_private_and_without_the_password(workshop, declare):
    declare(win11_ent=9012)

    make(workshop)

    log = images_dir() / "logs/win11-ent-r002-base.log"
    assert log.read_text() == "the password is ********\n"
    assert log.stat().st_mode & 0o777 == 0o600


def test_steps_are_told_with_the_log_to_follow(workshop, declare):
    declare(win11_ent=9012)
    images, told = workshop(), []
    changes, _ = images.plan(NODE)

    images.make(changes, lambda *step: told.append(step))

    logs = images_dir() / "logs"
    assert told == [
        ("win11-ent-r002", "verifying the media"),
        ("win11-ent-r002", f"building the base, see {logs}/win11-ent-r002-base.log"),
        ("win11-ent-r002", f"building the release, see {logs}/win11-ent-r002-release.log"),
        ("win11-ent-r002", "checking and recording"),
    ]


# ── adoption ────────────────────────────────────────────────────────────────────────────


def test_templates_built_by_hand_are_checked_and_recorded(workshop, fake):
    """What the host had before the catalog: nothing is built, and nothing else is changed."""
    expected = {record.release: record for record in list_records()}
    for path in images_dir().glob("*.yaml"):
        path.unlink()

    images = make(workshop)

    assert fake.calls == []  # their cards are on the lab's bridge already
    found = {record.release: record for record in list_records()}
    assert found.keys() == expected.keys()
    assert all(found[name].fingerprint == expected[name].fingerprint for name in found)
    assert found["win11-ent-r001"].evaluation_end == date(2027, 2, 26)
    assert found["win11-ent-r001"].code == ""
    assert images.plan(NODE) == ((), ())


# ── the catalog ─────────────────────────────────────────────────────────────────────────


def test_record_is_never_replaced():
    save_record(make_record(9011))

    with pytest.raises(ImageError, match="win11-ent-r001 is recorded already"):
        save_record(make_record(9011))


@pytest.mark.usefixtures("lab")
def test_damaged_catalog_is_an_error_that_names_the_file():
    (images_dir() / "win11-ent-r001-9011.yaml").write_text("release: [")

    with pytest.raises(ImageError, match=r"win11-ent-r001-9011\.yaml"):
        list_records()


@pytest.mark.usefixtures("lab")
def test_record_under_another_name_is_refused():
    record = images_dir() / "win11-ent-r001-9011.yaml"
    record.rename(images_dir() / "win11-ent-r002-9012.yaml")

    with pytest.raises(ImageError, match=r"r002-9012\.yaml is the record of win11-ent-r001"):
        list_records()


def test_installation_without_a_catalog_has_no_records():
    assert list_records() == ()


# ── the runs ────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("template", [9001, 9021])
def test_run_is_refused_from_an_altered_template(lab, backend, template):
    """The containment probes are cloned too, so theirs counts for every run."""
    lab.templates[template]["memory"] = "1"

    with pytest.raises(ImageError, match=rf"\({template}\) was altered"):
        service.deploy_run(AD_01, backend)

    assert lab.calls == []
    assert RunRegistry(runs_dir()).list_runs() == ()


def test_run_is_refused_from_an_expired_template(lab, backend):
    replace_record(9011, evaluation_end=datetime.now(UTC).date())

    with pytest.raises(ImageError, match="its evaluation ended on"):
        service.deploy_run(AD_01, backend)

    assert lab.calls == []


def test_expiring_template_still_serves_a_run(lab, backend):  # noqa: ARG001
    replace_record(9011, evaluation_end=datetime.now(UTC).date() + timedelta(days=5))

    assert service.deploy_run(AD_01, backend).state.value == "READY"


def test_reset_with_a_bad_template_destroys_nothing(lab, backend):
    service.deploy_run(AD_01, backend)
    lab.calls.clear()
    del lab.templates[9001]

    with pytest.raises(ImageError, match=r"\(9001\) is missing"):
        service.reset_run(lab.RUN_ID, backend)

    assert lab.calls == []


def test_next_run_says_which_template_is_wrong(lab, backend):
    lab.templates[9021]["memory"] = "1"

    with pytest.raises(CompileError, match=r"AD-01: .*\(9021\) was altered"):
        service.next_run(Mode.blind, backend=backend)


def test_plan_of_a_run_says_that_its_template_is_missing(lab):
    del lab.templates[9001]
    run = service.plan_run("AD-01")

    fit = service.check_room(run, lab)

    assert fit.fits is False
    assert "(9001) is missing" in fit.note


# ── list and remove ─────────────────────────────────────────────────────────────────────


@pytest.mark.usefixtures("lab")
def test_images_are_listed_with_who_uses_them(declare):
    declare(win11_ent=9012)

    images = {image.record.release: image for image in service.list_images()}

    assert images["ws2022-core-r001"].is_declared
    assert not images["win11-ent-r001"].is_declared
    assert "AD-01" in images["win11-ent-r001"].families
    assert images["probe-debian-r001"].families == ()


def test_unused_revision_is_removed_and_its_record_stays(fake, declare):
    declare(win11_ent=9012)

    service.remove_image("win11-ent-r001", fake)

    assert fake.calls == ["destroy 9011"]
    record = next(r for r in list_records() if r.release == "win11-ent-r001")
    assert record.removed_at is not None


def test_revision_in_use_is_not_removed(fake):
    with pytest.raises(InstallationError, match="the installation file declares"):
        service.remove_image("win11-ent-r001", fake)

    assert fake.calls == []


def test_revision_is_not_removed_while_a_run_exists(fake, declare, backend):
    service.deploy_run(AD_01, backend)
    declare(win11_ent=9012)

    with pytest.raises(RunError, match="lab-local-01-0001"):
        service.remove_image("win11-ent-r001", fake)

    assert fake.calls == []


def test_only_the_recorded_template_is_ever_destroyed(fake, declare):
    declare(win11_ent=9012)
    fake.templates[9011]["name"] = "somebody-elses-vm"

    with pytest.raises(ImageError, match="VM 9011 is somebody-elses-vm"):
        service.remove_image("win11-ent-r001", fake)

    assert fake.calls == []


def test_template_that_is_gone_already_is_only_marked(fake, declare):
    declare(win11_ent=9012)
    del fake.templates[9011]

    service.remove_image("win11-ent-r001", fake)

    assert fake.calls == []
    assert next(r for r in list_records() if r.release == "win11-ent-r001").removed_at


@pytest.mark.parametrize("release", ["win11-ent-r007", "../../etc/passwd"])
def test_unknown_revision_is_not_removed(fake, release):
    with pytest.raises(ImageError, match="is not in the image catalog"):
        service.remove_image(release, fake)


# ── the commands ────────────────────────────────────────────────────────────────────────

runner = CliRunner()


@pytest.mark.usefixtures("lab")
def test_command_lists_the_catalog():
    result = runner.invoke(app, ["images", "list"])

    assert result.exit_code == 0, result.output
    text = flat(result.output.replace("│", " "))
    assert "win11-ent-r001 pve01/9011 2026-11-29 2099-01-01 in use" in text
    assert "ws2022-core-r001 pve01/9001 2026-11-29 never in use" in text


@pytest.mark.usefixtures("lab")
def test_command_lists_the_catalog_as_json():
    result = runner.invoke(app, ["images", "list", "--json"])

    first = yaml.safe_load(result.stdout)[0]
    assert first["record"]["release"] == "probe-debian-r001"
    assert first["is_declared"] is True


def test_command_says_when_the_catalog_is_empty():
    result = runner.invoke(app, ["images", "list"])

    assert result.exit_code == 0
    assert "no image is recorded" in result.output


@pytest.fixture
def remove(fake, declare, monkeypatch):
    declare(win11_ent=9012)
    monkeypatch.setattr("adlab.service.images.build_image_host", lambda: fake)
    return lambda answer: runner.invoke(app, ["images", "remove", "win11-ent-r001"], input=answer)


def test_command_names_the_families_before_it_removes(remove, fake):
    result = remove("y\n")

    assert result.exit_code == 0, result.output
    assert "AD-01" in result.output
    assert fake.calls == ["destroy 9011"]


def test_command_removes_nothing_without_a_yes(remove, fake):
    assert remove("n\n").exit_code == EXIT_FAILED
    assert fake.calls == []


@pytest.mark.usefixtures("fake")
def test_command_refuses_a_revision_in_use_before_asking():
    result = runner.invoke(app, ["images", "remove", "win11-ent-r001"])

    assert result.exit_code == EXIT_ERROR
    assert "the installation file declares" in flat(result.output)
