"""An installation that stops half-way, ``adlab upgrade`` and ``adlab uninstall``."""

import json
import re

import pytest
import yaml
from jsonschema import Draft202012Validator
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import EXIT_ERROR, EXIT_FAILED, app
from adlab.discovery.proxmox import ProxmoxDiscovery
from adlab.engine.installer import Action, Kind
from adlab.errors import InstallationError, ProviderError
from adlab.providers.proxmox_admin import ProxmoxAdministrator
from adlab.providers.proxmox_api import ProxmoxApi
from adlab.service.requests import DeploymentRequest
from adlab.service.scenarios import load_installation
from adlab.settings import SCHEMAS_DIR, installation_path, platform_journal_path
from tests.fakes import FakeImages
from tests.helpers import flat
from tests.hosts import (
    ENDPOINT,
    NOON,
    PASSWORD,
    FakeConnection,
    FakeController,
    FakeStore,
    make_adopted_host,
    make_clean_host,
)

WRITES = 20  # to make everything on a clean host
SECRETS = {"PROXMOX_VE_API_TOKEN": "adlab@pve!terraform", "PROXMOX_TOKEN": "packer@pve!packer"}


@pytest.fixture
def store():
    return FakeStore()


@pytest.fixture
def images():
    return FakeImages()


@pytest.fixture
def tools(lab, store, images):  # noqa: ARG001  # its installation file
    def _build(host):
        api = ProxmoxApi.sign_in(ENDPOINT, "root@pam", PASSWORD, lambda: FakeConnection(host))
        return service.InstallerTools(
            administrator=ProxmoxAdministrator(api, now=lambda: NOON),
            discovery=ProxmoxDiscovery(api, now=lambda: NOON),
            controller=FakeController(),
            store=store,
            image_host=images,
            image_builder=images,
        )

    return _build


@pytest.fixture
def deploy(backend):
    return lambda: service.deploy_run(DeploymentRequest("AD-01", seed=82914), backend)


def install(tools):
    plan = service.plan_installation(tools)
    return service.apply_installation(plan.plan_id, tools, accepts_licenses=True)


def read_journal():
    lines = platform_journal_path().read_text(encoding="utf-8").splitlines()
    return [(entry["phase"], entry["outcome"]) for entry in map(json.loads, lines)]


def list_stale_secrets(host, store):
    """List the secrets in the store that are not the ones the host accepts."""
    return [
        name
        for name, token in SECRETS.items()
        if token in host.issued and not store.secrets.get(name, "").endswith(host.issued[token])
    ]


# ── an installation that stops half-way ─────────────────────────────────────────────────


def test_every_phase_is_written_down(tools):
    host = make_clean_host()

    install(tools(host))

    assert len(host.changes) == WRITES
    phases = ["host", "secret", "secret", "images", "verification"]
    outcomes = [outcome for phase, outcome in read_journal() if phase != "secret"]
    assert sorted({phase for phase, _ in read_journal()}) == sorted(set(phases))
    assert outcomes == ["started", "done"] * 3
    assert platform_journal_path().stat().st_mode & 0o777 == 0o600
    assert "secret-1" not in platform_journal_path().read_text(encoding="utf-8")


@pytest.mark.parametrize("dies_late", [False, True])
@pytest.mark.parametrize("step", range(1, WRITES + 1))
def test_killed_installation_is_finished_by_the_next(tools, store, deploy, step, dies_late):
    host = make_clean_host()
    host.dies_at, host.dies_late = step, dies_late
    with pytest.raises(KeyboardInterrupt):
        install(tools(host))
    host.dies_at = None

    with pytest.raises(ProviderError, match="adlab install stopped in"):
        deploy()
    left = install(tools(host))

    assert left.changes == ()
    assert list_stale_secrets(host, store) == []
    assert service.plan_installation(tools(host)).changes == ()
    assert deploy().run_id


def test_new_secret_that_never_reached_the_store_is_replaced(tools, store):
    # The store still has the old one, and the host says nothing about which secret is right.
    host = make_adopted_host()
    store.secrets = {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "expired"}
    host.state["/access/users/packer@pve/token"][0]["expire"] = int(NOON.timestamp())
    store.is_broken = True
    with pytest.raises(InstallationError, match="the store is full"):
        install(tools(host))
    store.is_broken = False
    assert host.state["/access/users/packer@pve/token"][0]["expire"] != int(NOON.timestamp())

    install(tools(host))

    assert store.secrets == {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "secret-2"}


@pytest.mark.parametrize(
    "call",
    [
        "verify Win11_26H2_Enterprise_Eval_en-us.iso",
        "build windows-client base",
        "build windows-client release",
    ],
)
def test_killed_build_is_started_again(tools, store, images, deploy, call):
    store.secrets = {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}
    path = installation_path()
    path.write_text(path.read_text(encoding="utf-8").replace("9011", "9012"), encoding="utf-8")
    host = make_adopted_host()
    images.errors[call] = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        install(tools(host))
    del images.errors[call]
    assert read_journal()[-1] == ("images", "started")
    with pytest.raises(ProviderError, match="stopped in images"):
        deploy()

    assert install(tools(host)).changes == ()

    assert 9012 in images.templates


def test_failure_says_how_to_go_on(tools):
    host = make_clean_host()
    host.fails_at = "/storage"

    with pytest.raises(
        InstallationError, match=r"(?s)stopped in host: .*500.*`adlab install` again"
    ):
        install(tools(host))

    assert read_journal()[-1] == ("host", "failed")


def test_plan_names_the_installation_that_did_not_end(tools, store):
    store.secrets = {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}
    host = make_adopted_host()
    install(tools(host))
    entry = {"at": "2026-12-31T12:00:00Z", "plan_id": "x", "command": "install"}
    with platform_journal_path().open("a", encoding="utf-8") as journal:
        journal.write(json.dumps({**entry, "phase": "verification", "outcome": "started"}) + "\n")

    plan = service.plan_installation(tools(host))

    (change,) = plan.changes
    assert plan.is_applicable
    assert (change.action, change.wanted.name) == (Action.CHANGE, "adlab install")
    assert service.describe_change(change) == ("state: stopped in verification -> verified",)
    assert install(tools(host)).changes == ()


# ── adlab upgrade ───────────────────────────────────────────────────────────────────────


@pytest.fixture
def old_run(tmp_path):
    """Keep the record of a run as the first version of adlab wrote it."""

    def _write(state="DESTROYED"):
        history = [{"state": name, "at": "2026-12-26T12:00:00Z"} for name in ("PLANNED", state)]
        record = {"schema_version": 1, "run_id": "lab-local-01-0001", "scenario": "AD-01"}
        record |= {"revision": 1, "seed": 7, "mode": "guided", "placement": "single"}
        record |= {"variant": "hardened", "state": state, "history": history}
        path = tmp_path / "runs/lab-local-01-0001/run.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(record), encoding="utf-8")
        return path

    return _write


def upgrade(tools):
    plan = service.plan_upgrade(tools)
    return service.apply_upgrade(plan.plan_id, tools)


@pytest.fixture
def adopted(store):
    """Make the host of an installation that needs nothing but its marks."""
    store.secrets = {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}
    return make_adopted_host()


def test_upgrade_brings_the_records_and_the_host_up_to_date(tools, store, adopted, old_run):
    path = old_run()
    before = path.read_text(encoding="utf-8")
    plan = service.plan_upgrade(tools(adopted))

    assert plan.changes[0].wanted.name == "1 run record"
    assert service.describe_change(plan.changes[0]) == ("schema version: 1 -> 4",)
    assert len(plan.changes) > 1  # what adlab install would do, in the same plan
    assert path.read_text(encoding="utf-8") == before
    assert store.backups == {}

    left = service.apply_upgrade(plan.plan_id, tools(adopted))

    assert left.changes == ()
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 4
    ((name, content),) = store.backups.items()
    assert name.startswith("platform-")
    assert name.endswith(".json")
    kept = json.loads(content)
    assert kept["runs/lab-local-01-0001/run.json"] == before
    assert kept["installation.yaml"] == installation_path().read_text(encoding="utf-8")
    assert [phase for phase, outcome in read_journal() if outcome == "done"] == [
        "files",
        "host",
        "images",
        "verification",
    ]


def test_upgrade_deletes_what_older_versions_left_of_destroyed_runs(tools, adopted, old_run):
    run_dir = old_run().parent
    for name in ("terraform.tfstate", "identities.json", "events.jsonl"):
        (run_dir / name).write_text("{}", encoding="utf-8")
    not_a_run = run_dir.parent / "made-by-hand/terraform.tfstate"
    not_a_run.parent.mkdir()
    not_a_run.write_text("{}", encoding="utf-8")
    names = [change.wanted.name for change in service.plan_upgrade(tools(adopted)).changes]
    assert "confidential files of 1 destroyed run" in names

    assert upgrade(tools(adopted)).changes == ()

    assert {path.name for path in run_dir.iterdir()} == {"run.json", "events.jsonl"}
    assert not_a_run.exists()


def test_upgrade_with_nothing_to_do_writes_nothing(tools, store, adopted):
    install(tools(adopted))
    adopted.changes.clear()

    plan = service.plan_upgrade(tools(adopted))

    assert (plan.changes, plan.is_applicable) == ((), False)
    assert store.backups == {}


def test_nothing_is_upgraded_under_a_run(tools, adopted, deploy):
    run = deploy()

    plan = service.plan_upgrade(tools(adopted))

    assert plan.blockers == (f"destroy the run {run.run_id} first",)
    with pytest.raises(InstallationError, match="destroy the run"):
        service.apply_upgrade(plan.plan_id, tools(adopted))


def test_nothing_is_rewritten_without_a_backup(tools, store, adopted, old_run):
    path = old_run()
    plan = service.plan_upgrade(tools(adopted))
    store.is_broken = True

    with pytest.raises(InstallationError, match=r"stopped in files: the store is full"):
        service.apply_upgrade(plan.plan_id, tools(adopted))

    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 1
    assert adopted.changes == []


@pytest.mark.parametrize("step", [1, 5])
def test_killed_upgrade_is_finished_by_the_next(tools, adopted, old_run, deploy, step):
    old_run()
    adopted.dies_at = step
    with pytest.raises(KeyboardInterrupt):
        upgrade(tools(adopted))
    adopted.dies_at = None
    with pytest.raises(ProviderError, match="adlab upgrade stopped in host"):
        deploy()

    assert upgrade(tools(adopted)).changes == ()

    assert deploy().run_id


def _give_more_room(document):
    document = json.loads(json.dumps(document))
    document["resources"]["storage_policy"] = {"growth_gb": 12}
    return document


def test_installation_file_of_an_older_version_is_read_and_rewritten(
    tools, store, adopted, monkeypatch
):
    # There is only one version of it so far: an invented step shows that the next one will do.
    path = installation_path()
    before = path.read_text(encoding="utf-8")
    monkeypatch.setattr("adlab.service.scenarios.INSTALLATION_STEPS", (_give_more_room,))
    schema = _accept_version_two()
    monkeypatch.setattr("adlab.service.scenarios.load_schema_validator", lambda _name: schema)

    assert load_installation(path).resources.storage_policy.growth_gb == 12
    assert path.read_text(encoding="utf-8") == before
    assert upgrade(tools(adopted)).changes == ()

    after = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert (after["schema_version"], after["resources"]["storage_policy"]["growth_gb"]) == (2, 12)
    assert path.stat().st_mode & 0o777 == 0o600
    assert before in json.loads(next(iter(store.backups.values())))["installation.yaml"]


def _accept_version_two():
    schema = json.loads((SCHEMAS_DIR / "installation.schema.json").read_text(encoding="utf-8"))
    schema["properties"]["schema_version"] = {"const": 2}
    return Draft202012Validator(schema)


# ── adlab uninstall ─────────────────────────────────────────────────────────────────────


def put_in_pool(host, images):
    """Put every template of the node in the pool, as Proxmox lists its members."""
    host.guests = [
        {"id": f"qemu/{vm_id}", "vmid": vm_id, "type": "qemu", "name": settings["name"]}
        for vm_id, settings in images.templates.items()
    ]
    destroy = images.destroy_template

    def _destroy(node, vm_id):
        destroy(node, vm_id)
        host.guests = [guest for guest in host.guests if guest["vmid"] != vm_id]

    images.destroy_template = _destroy


@pytest.fixture
def installed(tools, adopted, images):
    """Make a host that `adlab install` has marked, with its templates in the pool."""
    put_in_pool(adopted, images)
    install(tools(adopted))
    adopted.changes.clear()
    return adopted


def uninstall(tools):
    plan = service.plan_uninstallation(tools)
    return service.apply_uninstallation(plan.plan_id, tools)


def test_only_what_has_the_mark_is_removed(tools, installed, images, store):
    before = {path: json.dumps(items) for path, items in installed.state.items()}
    plan = service.plan_uninstallation(tools(installed))

    assert {change.action for change in plan.changes} == {Action.REMOVE}
    names = [change.wanted.name for change in plan.changes]
    releases = {"probe-debian-r001", "win11-ent-r001", "ws2022-core-r001"}
    assert set(names[:3]) == releases  # clones go before what they were made from
    assert set(names[3:5]) == {"win11-ent-base", "ws2022-core-base"}
    assert names[5:] == [
        "adlab@pve!terraform",
        "packer@pve!packer",
        "adlab@pve",
        "packer@pve",
        "adlab",
    ]
    assert installed.changes == []

    left = service.apply_uninstallation(plan.plan_id, tools(installed))

    assert left.changes == ()
    assert images.templates == {}
    assert installed.state["/pools"] == []
    assert [user["userid"] for user in installed.state["/access/users"]] == ["root@pam"]
    for path in ("/access/roles", "/storage"):  # nothing there can carry a mark
        assert json.dumps(installed.state[path]) == before[path]
    assert store.secrets == {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}
    assert all(image.record.removed_at for image in service.list_images())


def test_what_stays_is_listed(tools, installed):
    notes = " | ".join(service.plan_uninstallation(tools(installed)).notes)

    for name in ("role AdlabTerraform", "storage adlab-build", "bridge vmbr1"):
        assert f"{name} stays" in notes
    assert "the gateway stays, with its policy" in notes
    assert str(installation_path()) in notes
    assert "PROXMOX_TOKEN" in notes


def test_things_of_others_stay_and_hold_what_contains_them(tools, installed, images):
    installed.guests.append({"id": "qemu/9050", "vmid": 9050, "type": "qemu", "name": "mine"})
    installed.state["/access/users/adlab@pve/token"].append({"tokenid": "other", "privsep": 1})
    images.templates[9001]["memory"] = "9999"  # altered after it was recorded

    plan = service.plan_uninstallation(tools(installed))

    names = {change.wanted.name for change in plan.changes}
    assert {"adlab", "adlab@pve", "ws2022-core-r001"}.isdisjoint(names)
    assert {"packer@pve", "adlab@pve!terraform", "win11-ent-r001"} <= names
    notes = " | ".join(plan.notes)
    assert "user adlab@pve stays: its token adlab@pve!other is not the installation's" in notes
    assert "image ws2022-core-r001 (9001) stays: it was altered after it was recorded" in notes
    assert re.search(r"pool adlab stays: it holds .*mine \(qemu/9050\)", notes)
    service.apply_uninstallation(plan.plan_id, tools(installed))
    assert 9001 in images.templates


def test_another_installation_is_left_alone(tools, installed, images):
    for path in ("/pools", "/access/users", "/access/users/adlab@pve/token"):
        for item in installed.state[path]:
            item["comment"] = item.get("comment", "").replace("lab-local-01", "other")

    plan = service.plan_uninstallation(tools(installed))

    assert not {"adlab", "adlab@pve", "packer@pve", "adlab@pve!terraform"} & {
        change.wanted.name for change in plan.changes
    }
    assert "pool adlab stays: it belongs to the installation other" in plan.notes
    assert images.templates


def test_nothing_is_uninstalled_under_a_run(tools, installed, deploy):
    run = deploy()

    plan = service.plan_uninstallation(tools(installed))

    assert plan.blockers == (f"destroy the run {run.run_id} first",)
    with pytest.raises(InstallationError, match="destroy the run"):
        service.apply_uninstallation(plan.plan_id, tools(installed))
    assert installed.changes == []


@pytest.mark.parametrize("dies_late", [False, True])
@pytest.mark.parametrize("step", range(1, 6))
def test_killed_uninstallation_is_finished_by_the_next(tools, installed, deploy, step, dies_late):
    installed.dies_at, installed.dies_late = step, dies_late
    with pytest.raises(KeyboardInterrupt):
        uninstall(tools(installed))
    installed.dies_at = None
    with pytest.raises(ProviderError, match="adlab uninstall stopped in host"):
        deploy()

    assert uninstall(tools(installed)).changes == ()

    assert installed.state["/pools"] == []


def test_template_destroyed_right_before_a_crash_is_marked_later(tools, installed, images):
    destroy = images.destroy_template

    def _die(node, vm_id):
        destroy(node, vm_id)
        raise KeyboardInterrupt

    images.destroy_template = _die
    with pytest.raises(KeyboardInterrupt):
        uninstall(tools(installed))
    images.destroy_template = destroy

    uninstall(tools(installed))

    assert all(image.record.removed_at for image in service.list_images())


def test_host_can_be_prepared_again_after_it_was_emptied(tools, installed, store):
    uninstall(tools(installed))

    plan = service.plan_installation(tools(installed))

    created = {change.wanted.name for change in plan.changes if change.action is Action.CREATE}
    assert {"adlab", "adlab@pve", "adlab@pve!terraform"} <= created
    kinds = {change.wanted.kind for change in plan.changes if change.action is Action.BY_HAND}
    assert kinds == {Kind.IMAGE}  # a revision that was removed is never built again
    install(tools(installed))
    assert list_stale_secrets(installed, store) == []


# ── the commands ────────────────────────────────────────────────────────────────────────


@pytest.fixture
def command(tools, monkeypatch):
    def _build(host):
        monkeypatch.setattr("adlab.service.open_installer", lambda _user, _secret: tools(host))

        def _run(*args, lines=()):
            text = "".join(f"{line}\n" for line in (PASSWORD, *lines))
            return CliRunner().invoke(app, [*args], input=text)

        return _run

    return _build


def test_upgrade_command_asks_and_says_what_is_left(command, adopted, old_run):
    old_run()

    result = command(adopted)("upgrade", lines=["y"])

    assert result.exit_code == 0, result.output
    text = flat(result.output)
    assert "change record 1 run record schema version: 1 -> 4" in text
    assert "upgraded; what is left:" in text
    assert PASSWORD not in result.output


def test_upgrade_command_changes_nothing_without_a_yes(command, adopted, old_run):
    path = old_run()

    assert command(adopted)("upgrade", lines=["n"]).exit_code != 0
    assert command(adopted)("upgrade", "--plan").exit_code == 0

    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 1
    assert adopted.changes == []


def test_upgrade_command_takes_an_approved_plan(command, tools, adopted):
    plan = service.plan_upgrade(tools(adopted))

    assert command(adopted)("upgrade", "--approve", "0" * 12).exit_code == EXIT_ERROR
    assert command(adopted)("upgrade", "--approve", plan.plan_id).exit_code == 0


def test_uninstall_command_needs_the_name_typed(command, installed):
    run = command(installed)

    refused = run("uninstall", lines=["yes"])
    assert refused.exit_code == EXIT_FAILED
    assert "nothing was changed" in refused.output
    assert installed.changes == []

    result = run("uninstall", lines=["lab-local-01"])
    assert result.exit_code == 0, result.output
    assert "remove pool adlab" in flat(result.output)
    assert installed.state["/pools"] == []


def test_uninstall_command_only_shows_the_plan(command, installed):
    run = command(installed)

    text = flat(run("uninstall", "--plan").output)
    assert "remove image win11-ent-r001 vm: 9011" in text
    shown = run("uninstall", "--plan", "--json")
    assert json.loads(shown.stdout)["installation_id"] == "lab-local-01"
    assert run("uninstall", "--json").exit_code == EXIT_ERROR

    assert installed.changes == []
