"""The planning use case: which files it reads, what it refuses and what it writes."""

import json
import stat

import pytest
import yaml

from adlab import service
from adlab.errors import (
    CapacityError,
    CatalogError,
    CompileError,
    InstallationError,
    ManifestError,
    RunError,
)
from adlab.settings import SCENARIOS_DIR, SCHEMAS_DIR


@pytest.fixture
def installation(tmp_path, monkeypatch, valid_installation):
    """Point adlab at an installation file and an empty runs directory; return the file."""
    path = tmp_path / "installation.yaml"
    path.write_text(yaml.safe_dump(valid_installation), encoding="utf-8")
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(path))
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path / "runs"))
    return path


FAMILIES = sorted(path.parent.name[:5] for path in SCENARIOS_DIR.glob("AD-*/family.yaml"))


# Two Windows 11 workstations: they need the second node, and runs over two nodes come with it
# (ADR-0024, plan day 92).
NEED_TWO_NODES = ["AD-08"]


@pytest.fixture
def example_installation(monkeypatch, tmp_path):
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(SCHEMAS_DIR / "installation.example.yaml"))
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path))


@pytest.mark.usefixtures("example_installation")
@pytest.mark.parametrize("scenario", [name for name in FAMILIES if name not in NEED_TWO_NODES])
def test_every_authored_family_fits_the_example_installation(scenario):
    run = service.plan_run(scenario)

    assert run.scenario == scenario
    assert all(load.missing_mb == 0 for load in run.loads)


@pytest.mark.usefixtures("example_installation")
@pytest.mark.parametrize("scenario", NEED_TWO_NODES)
def test_family_for_two_nodes_is_refused_on_one(scenario):
    with pytest.raises(CapacityError, match="not enough RAM"):
        service.plan_run(scenario)


@pytest.mark.usefixtures("installation")
def test_plan_uses_the_next_free_run_id_and_reserves_nothing(tmp_path):
    (tmp_path / "runs" / "lab-local-01-0004").mkdir(parents=True)

    first, second = service.plan_run("AD-01"), service.plan_run("AD-01")

    assert first.run_id == second.run_id == "lab-local-01-0005"


@pytest.mark.usefixtures("installation")
def test_unknown_scenario_is_refused():
    with pytest.raises(CatalogError, match="AD-99"):
        service.plan_run("AD-99")


@pytest.mark.usefixtures("installation")
def test_family_without_a_definition_yet_says_so():
    with pytest.raises(CompileError, match=r"AD-42 has no family\.yaml yet"):
        service.plan_run("AD-42")


def test_missing_installation_file_says_how_to_make_one(installation):
    installation.unlink()

    with pytest.raises(InstallationError, match="adlab init"):
        service.plan_run("AD-01")


@pytest.mark.parametrize(
    "text",
    ["installation_id: [hunter2", "installation_id: hunter2!\nresources: {}", "hunter2"],
    ids=["broken YAML", "invalid value", "not a mapping"],
)
def test_installation_error_never_quotes_the_file(installation, text):
    # People paste credentials into this file by mistake; the error ends up in a terminal log.
    installation.write_text(text, encoding="utf-8")

    with pytest.raises(InstallationError) as caught:
        service.plan_run("AD-01")

    assert str(installation) in str(caught.value)
    assert "hunter2" not in str(caught.value)


def test_installation_error_names_each_problem_on_one_line(installation, valid_installation):
    valid_installation["deployment"]["targets"][0]["storage"] = "another"
    valid_installation["network"]["access"] = "remote"
    installation.write_text(yaml.safe_dump(valid_installation), encoding="utf-8")

    with pytest.raises(InstallationError) as caught:
        service.plan_run("AD-01")

    assert str(caught.value) == (
        f"{installation}: deployment.targets.0.storage: Input should be 'local-lvm'; "
        "network.access: Input should be 'local'"
    )


@pytest.mark.usefixtures("installation")
def test_plan_writes_what_terraform_and_ansible_read(tmp_path):
    out = tmp_path / "out"
    out.mkdir()

    run = service.plan_run("AD-01", out_dir=out)

    tfvars = json.loads((out / "run.auto.tfvars.json").read_text(encoding="utf-8"))
    inventory = yaml.safe_load((out / "inventory.yml").read_text(encoding="utf-8"))
    assert tfvars["run_id"] == run.run_id
    assert inventory["all"]["vars"]["adlab_run_dir"] == str(out)
    assert {stat.S_IMODE(path.stat().st_mode) for path in out.iterdir()} == {0o600}


@pytest.mark.usefixtures("installation")
@pytest.mark.parametrize("name", ["run.auto.tfvars.json", "inventory.yml"])
def test_plan_never_replaces_a_run_definition(tmp_path, name):
    # The directory may belong to a live run: Terraform would then change or destroy its VMs.
    (tmp_path / name).write_text("the live run's", encoding="utf-8")

    with pytest.raises(RunError, match="already"):
        service.plan_run("AD-01", out_dir=tmp_path)

    assert (tmp_path / name).read_text(encoding="utf-8") == "the live run's"
    assert len([p for p in tmp_path.iterdir() if p.name.startswith(("run.auto", "inventory"))]) == 1


def test_unreadable_manifest_is_a_manifest_error(tmp_path):
    with pytest.raises(ManifestError, match="manifest"):
        service.write_identities(tmp_path / "absent.yaml", tmp_path)
