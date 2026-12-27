"""``adlab init``: the installation file, from another file or from answers."""

import json
import stat
from dataclasses import replace
from datetime import UTC, datetime
from ipaddress import IPv4Address

import pytest
import yaml
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import EXIT_ERROR, EXIT_FAILED, app
from adlab.engine.runs import RunRegistry
from adlab.errors import InstallationError
from adlab.models import Installation, ScenarioManifest
from adlab.settings import SCHEMAS_DIR
from tests.helpers import flat

runner = CliRunner()
NOON = datetime(2026, 12, 27, 12, tzinfo=UTC)
EXAMPLE = SCHEMAS_DIR / "installation.example.yaml"


@pytest.fixture
def destination(tmp_path, monkeypatch):
    path = tmp_path / "config/adlab/installation.yaml"
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(path))
    return path


@pytest.fixture
def source(tmp_path, valid_installation):
    """Write a candidate file, with changes to a valid one."""

    def _write(change=lambda _document: None):
        change(valid_installation)
        path = tmp_path / "candidate.yaml"
        path.write_text(yaml.safe_dump(valid_installation), encoding="utf-8")
        return path

    return _write


# From a file.


def test_valid_file_is_installed_as_it_is(destination):
    """Its comments explain the choices: they stay."""
    result = service.install_configuration(EXAMPLE)

    assert result == service.InstallationResult(destination, changed=True)
    assert destination.read_text(encoding="utf-8") == EXAMPLE.read_text(encoding="utf-8")
    assert stat.S_IMODE(destination.stat().st_mode) == 0o600
    assert stat.S_IMODE(destination.parent.stat().st_mode) == 0o700


def test_same_file_again_changes_nothing(destination):
    service.install_configuration(EXAMPLE)
    before = destination.stat().st_mtime_ns

    result = service.install_configuration(EXAMPLE)

    assert not result.changed
    assert destination.stat().st_mtime_ns == before


def test_invalid_file_is_not_installed(destination, source):
    def break_it(document):
        del document["security"]
        document["network"]["vpn"]["backend"] = "carrier-pigeon"
        document["password"] = "Hunter2"  # noqa: S105  # what somebody could paste
        document["deployment"]["targets"][0]["credentials_ref"] = "a-pasted-token"

    result = service.install_configuration(source(break_it))

    assert not destination.exists()
    assert not result.changed
    text = "\n".join(result.errors)
    assert "'security' is a required property" in text
    assert "network/vpn/backend" in text
    assert "wireguard" in text
    assert "'password' was unexpected" in text
    assert "deployment/targets/0/credentials_ref" in text
    assert "Hunter2" not in text
    assert "a-pasted-token" not in text


def test_choice_the_schema_names_but_this_version_lacks_is_refused(destination, source):
    result = service.install_configuration(
        source(lambda document: document["network"].update(access="remote"))
    )

    assert result.errors == ("network.access: Input should be 'local'",)
    assert not destination.exists()


@pytest.mark.parametrize("text", ["a: [", "- a list", ""])
def test_file_that_is_no_mapping_is_refused(destination, tmp_path, text):
    path = tmp_path / "candidate.yaml"
    path.write_text(text, encoding="utf-8")

    result = service.install_configuration(path)

    assert result.errors
    assert not destination.exists()


def test_absent_file_is_an_error(tmp_path):
    with pytest.raises(InstallationError, match="cannot read"):
        service.install_configuration(tmp_path / "absent.yaml")


def test_existing_installation_is_not_replaced_by_accident(destination, source):
    service.install_configuration(EXAMPLE)

    with pytest.raises(InstallationError, match="--replace"):
        service.install_configuration(source())

    assert destination.read_text(encoding="utf-8") == EXAMPLE.read_text(encoding="utf-8")


def test_replaced_installation_is_kept_aside(destination, source):
    service.install_configuration(EXAMPLE)
    candidate = source()

    result = service.install_configuration(candidate, replace=True, now=lambda: NOON)

    assert result.previous == destination.with_name("installation.yaml.before-20261227T120000Z")
    assert result.previous.read_text(encoding="utf-8") == EXAMPLE.read_text(encoding="utf-8")
    assert stat.S_IMODE(result.previous.stat().st_mode) == 0o600
    assert destination.read_text(encoding="utf-8") == candidate.read_text(encoding="utf-8")


def test_installation_does_not_change_under_an_active_run(
    destination, tmp_path, monkeypatch, valid_manifest
):
    service.install_configuration(EXAMPLE)
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path / "runs"))
    with RunRegistry(tmp_path / "runs").writing() as writer:
        writer.create("lab-local-01-0001", ScenarioManifest.model_validate(valid_manifest))
    candidate = tmp_path / "candidate.yaml"
    candidate.write_text(EXAMPLE.read_text(encoding="utf-8") + "# changed\n", encoding="utf-8")

    with pytest.raises(InstallationError, match="lab-local-01-0001 is active"):
        service.install_configuration(candidate, replace=True)

    assert "# changed" not in destination.read_text(encoding="utf-8")


@pytest.mark.parametrize("obstacle", ["config", "config/adlab/installation.yaml/x"])
def test_place_that_cannot_be_written_is_an_error(destination, tmp_path, obstacle):
    path = tmp_path / obstacle
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("in the way", encoding="utf-8")

    with pytest.raises(InstallationError, match="cannot"):
        service.install_configuration(EXAMPLE, replace=True)

    assert not destination.is_file()


# From answers.

ANSWERS = service.InstallationAnswers(
    installation_id="lab-home-01",
    endpoint="https://pve.example.test:8006",
    node="pve",
    ram_gb=31.2,
    reserved_gb=4,
    templates={"ws2022-core": 9001, "win11-ent": 9011},
    probe_template=9021,
    protected=(
        service.ProtectedMachine("home router", IPv4Address("192.0.2.1"), 80),
        service.ProtectedMachine("hypervisor", IPv4Address("192.0.2.50"), 8006),
    ),
)


def test_answers_become_a_valid_installation_file(destination):
    result = service.save_configuration(service.draft_configuration(ANSWERS))

    text = destination.read_text(encoding="utf-8")
    installation = Installation.model_validate(yaml.safe_load(text))
    assert result.errors == ()
    assert installation.installation_id == "lab-home-01"
    assert installation.resources.nodes[0].ram_gb == 31.2
    assert [host.name for host in installation.network.protected] == ["home router", "hypervisor"]
    assert text.startswith("# Written by adlab init")


@pytest.mark.parametrize(
    ("ram_gb", "profile"),
    [(15.5, "basic"), (31.2, "standard"), (62.7, "advanced"), (125, "enterprise")],
)
def test_profile_follows_the_memory_the_node_sees(ram_gb, profile):
    document = yaml.safe_load(service.draft_configuration(replace(ANSWERS, ram_gb=ram_gb)))

    assert document["resources"]["profile"] == profile


# The command.

ANSWERED = [
    "lab-home-01",
    "https://pve.example.test:8006",
    "pve",
    "15.5",
    "",  # reserved: the default
    "",  # ws2022-core
    "",  # win11-ent
    "",  # the probe
    "192.0.2.1",
    "",
    "192.0.2.50",
    "",
    "192.0.2.240",
    "",
    "192.0.2.241",
    "",
    "",  # the student's end of the tunnel, which the network plan fixes
    "",
    "a home computer",
    "192.0.2.77",
    "445",
    "",  # no other machine
]


def answer(*lines):
    return "\n".join(lines) + "\n"


def test_command_asks_shows_the_file_and_writes_it_once_confirmed(destination):
    result = runner.invoke(app, ["init"], input=answer(*ANSWERED, "y"))

    assert result.exit_code == 0, result.output
    document = yaml.safe_load(destination.read_text(encoding="utf-8"))
    node = document["resources"]["nodes"][0]
    assert node["templates"] == {"ws2022-core": 9001, "win11-ent": 9011}
    assert [host["port"] for host in document["network"]["protected"]] == [
        80,
        8006,
        22,
        443,
        22,
        445,
    ]
    assert "credentials_ref: secret://proxmox/lab" in result.output
    assert "adlab doctor" in result.output


def test_command_writes_nothing_without_a_yes(destination):
    result = runner.invoke(app, ["init"], input=answer(*ANSWERED, "n"))

    assert result.exit_code == EXIT_FAILED
    assert not destination.exists()


def test_command_asks_again_for_an_address_that_is_none(destination):
    answers = [*ANSWERED[:8], "the router", *ANSWERED[8:], "y"]

    result = runner.invoke(app, ["init"], input=answer(*answers))

    assert result.exit_code == 0, result.output
    assert destination.exists()


def test_command_says_what_is_wrong_with_the_answers(destination):
    answers = ["Not An Id", *ANSWERED[1:]]

    result = runner.invoke(app, ["init"], input=answer(*answers))

    assert result.exit_code == EXIT_FAILED
    assert "installation_id" in result.output
    assert not destination.exists()


def test_command_refuses_before_asking_when_there_is_an_installation(destination):
    service.install_configuration(EXAMPLE)

    result = runner.invoke(app, ["init"])

    assert result.exit_code == EXIT_ERROR
    assert "--replace" in flat(result.output)
    assert "Installation id" not in result.output
    assert destination.exists()


def test_command_from_a_file_answers_a_script(destination):
    result = runner.invoke(app, ["init", "--config", str(EXAMPLE), "--json"])
    again = runner.invoke(app, ["init", "--config", str(EXAMPLE), "--json"])

    assert json.loads(result.stdout) == {
        "path": str(destination),
        "changed": True,
        "previous": None,
        "errors": [],
    }
    assert json.loads(again.stdout)["changed"] is False


def test_command_from_an_invalid_file_fails(destination, source):
    path = str(source(lambda document: document.pop("security")))

    result = runner.invoke(app, ["init", "--config", path])
    as_json = runner.invoke(app, ["init", "--config", path, "--json"])

    assert result.exit_code == as_json.exit_code == EXIT_FAILED
    assert "'security' is a required property" in flat(result.output)
    assert json.loads(as_json.stdout)["errors"]
    assert not destination.exists()


@pytest.mark.usefixtures("destination")
def test_command_says_what_it_did():
    first = flat(runner.invoke(app, ["init", "--config", str(EXAMPLE)]).output)
    second = flat(runner.invoke(app, ["init", "--config", str(EXAMPLE)]).output)

    assert "written" in first
    assert "nothing to change" in second


def test_command_says_where_the_replaced_file_is(destination, source):
    service.install_configuration(EXAMPLE)

    result = runner.invoke(app, ["init", "--config", str(source()), "--replace"])

    assert result.exit_code == 0
    assert ".before-" in flat(result.output)
    assert len(list(destination.parent.iterdir())) == 2


@pytest.mark.usefixtures("destination")
def test_json_needs_a_file():
    """The questions would be mixed with it."""
    result = runner.invoke(app, ["init", "--json"])

    assert result.exit_code == EXIT_ERROR
    assert "--config" in result.output
