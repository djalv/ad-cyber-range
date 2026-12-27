"""Switching to the next exercise: which one, and what may be destroyed to make room for it."""

import shutil
from base64 import b64encode
from types import SimpleNamespace

import pytest
import yaml

from adlab import service
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import CapacityError, CatalogError, DestructionError, ProviderError, RunError
from adlab.models import Mode
from adlab.service import DeploymentRequest
from adlab.settings import ANSIBLE_DIR, SCENARIOS_DIR
from tests.fakes import FakeLab

RUN_ID = FakeLab.RUN_ID
NEXT_ID = "lab-local-01-0002"
KEY = b64encode(b"student-" * 4).decode()
AD_01 = SCENARIOS_DIR / "AD-01-cerberus"


@pytest.fixture
def publish(tmp_path, monkeypatch):
    """Replace the catalog with copies of AD-01 under other ids, each with a status."""
    scenarios = tmp_path / "scenarios"
    playbooks = tmp_path / "ansible/playbooks"
    shutil.copytree(ANSIBLE_DIR / "playbooks", playbooks)
    monkeypatch.setattr("adlab.service.scenarios.SCENARIOS_DIR", scenarios)
    monkeypatch.setattr("adlab.service.scenarios.CATALOG_PATH", scenarios / "catalog.yaml")
    monkeypatch.setattr("adlab.service.requests.ANSIBLE_DIR", tmp_path / "ansible")

    def _publish(**statuses):
        families = []
        for name, status in statuses.items():
            family = name.replace("_", "-")
            directory = scenarios / f"{family}-copy"
            shutil.copytree(AD_01, directory)
            for path in directory.iterdir():
                text = path.read_text(encoding="utf-8").replace("AD-01", family)
                path.write_text(text, encoding="utf-8")
            (playbooks / f"gate_{family.lower().replace('-', '')}.yml").touch()
            entry = {"id": family, "codename": "Copy", "level": "fundamental", "vms": 3}
            families.append({**entry, "theme": "any", "status": status})
        document = {"version": 1, "families": families}
        (scenarios / "catalog.yaml").write_text(yaml.safe_dump(document), encoding="utf-8")
        return scenarios

    return _publish


def edit_family(scenarios, family, change):
    path = scenarios / f"{family}-copy/family.yaml"
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(document)
    path.write_text(yaml.safe_dump(document), encoding="utf-8")


def train(backend, family):
    """Take a family through a run that its student entered, up to its destruction."""
    run = service.deploy_run(DeploymentRequest(family), backend)
    service.export_access(run.run_id, KEY, backend)
    service.destroy_run(run.run_id, backend)


# ── which family comes next ─────────────────────────────────────────────────────────────


def test_first_family_of_the_catalog_that_was_not_trained_comes_next(publish, backend):
    publish(AD_01="validated", AD_02="experimental", AD_03="validated")
    train(backend, "AD-01")

    assert service.next_run(Mode.guided, backend=backend).scenario == "AD-02"


def test_run_nobody_entered_does_not_count_as_training(publish, backend):
    publish(AD_01="validated", AD_02="validated")
    run = service.deploy_run(DeploymentRequest("AD-01"), backend)
    service.destroy_run(run.run_id, backend)

    assert service.next_run(Mode.guided, backend=backend).scenario == "AD-01"


@pytest.mark.parametrize("status", ["planned", "awaiting regression", "retired"])
def test_family_that_is_not_ready_to_be_trained_is_skipped(publish, backend, status):
    publish(AD_01=status, AD_02="validated")

    assert service.next_run(Mode.guided, backend=backend).scenario == "AD-02"


def test_family_that_does_not_fit_is_skipped(publish, backend):
    scenarios = publish(AD_01="validated", AD_02="validated")
    edit_family(scenarios, "AD-01", lambda family: family["vms"]["dc01"].update(memory_gb=32))

    assert service.next_run(Mode.guided, backend=backend).scenario == "AD-02"


def test_family_without_the_chosen_variant_is_skipped(publish, lab, backend):
    scenarios = publish(AD_01="validated", AD_02="validated")
    edit_family(scenarios, "AD-01", lambda family: family.update(variants=["hardened"]))

    run = service.next_run(Mode.guided, variant="default", backend=backend)

    assert run.scenario == "AD-02"
    assert lab.variables == {"adlab_variant": "default"}


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_family_is_drawn_when_the_mode_hides_it(publish, lab, backend, monkeypatch, mode):
    # The catalog is public: with its order, whoever trains would know the family beforehand.
    publish(AD_01="validated", AD_02="validated", AD_03="validated")
    last = SimpleNamespace(choice=lambda options: options[-1])  # passwords keep the real one
    monkeypatch.setattr("adlab.service.switches.secrets", last)

    run = service.next_run(mode, backend=backend)

    assert run.scenario is None
    assert lab.record.scenario == "AD-03"
    assert lab.record.mode is mode


def test_nothing_is_destroyed_when_every_family_was_trained(publish, lab, backend):
    publish(AD_01="validated")
    train(backend, "AD-01")
    current = service.deploy_run(DeploymentRequest("AD-01"), backend).run_id
    lab.calls.clear()

    with pytest.raises(CatalogError, match=r"every family .* was trained; .* adlab deploy"):
        service.next_run(Mode.guided, destroy=current, backend=backend)

    assert lab.calls == []


def test_nothing_is_destroyed_when_nothing_fits(publish, lab, backend):
    scenarios = publish(AD_01="validated", AD_02="validated")
    service.deploy_run(DeploymentRequest("AD-01"), backend)
    for family in ("AD-01", "AD-02"):
        edit_family(
            scenarios, family, lambda document: document["vms"]["dc01"].update(memory_gb=32)
        )
    lab.calls.clear()

    with pytest.raises(CapacityError, match=r"AD-01: .* MiB short"):
        service.next_run(Mode.guided, destroy=RUN_ID, backend=backend)

    assert lab.calls == []


# ── what makes room for it ──────────────────────────────────────────────────────────────


@pytest.fixture
def current(publish, lab, backend):
    """A READY run of AD-01, with AD-02 waiting."""
    publish(AD_01="validated", AD_02="validated")
    service.deploy_run(DeploymentRequest("AD-01"), backend)
    lab.calls.clear()
    return lab


def test_finished_run_gives_way_to_the_next(current, backend):
    current.set_state("ACTIVE", "FINISHED")

    run = service.next_run(Mode.guided, backend=backend)

    assert (run.run_id, run.scenario) == (NEXT_ID, "AD-02")
    assert current.state is RunState.DESTROYED
    assert RunRegistry(current.root).get(NEXT_ID).state is RunState.READY


@pytest.mark.parametrize("state", ["READY", "ACTIVE", "FAILED", "QUARANTINED"])
def test_any_other_run_is_destroyed_only_when_it_is_named(current, backend, state):
    current.set_state(state)

    with pytest.raises(RunError, match=rf"{RUN_ID}.* is {state}.*--destroy {RUN_ID}"):
        service.next_run(Mode.guided, backend=backend)
    assert current.calls == []

    service.next_run(Mode.guided, destroy=RUN_ID, backend=backend)
    assert current.state is RunState.DESTROYED


def test_naming_another_run_destroys_nothing(current, backend):
    current.set_state("ACTIVE", "FINISHED")

    with pytest.raises(RunError, match=rf"{NEXT_ID}.* is not the active run"):
        service.next_run(Mode.guided, destroy=NEXT_ID, backend=backend)

    assert current.calls == []


def test_next_is_not_deployed_when_the_old_run_left_something_behind(current, backend):
    current.errors["destroy"] = [ProviderError("no answer")]

    with pytest.raises(DestructionError, match="no answer"):
        service.next_run(Mode.guided, destroy=RUN_ID, backend=backend)

    assert not (current.root / NEXT_ID).exists()


@pytest.mark.usefixtures("current")
def test_operator_hears_about_both_runs(backend):
    steps = []

    service.next_run(
        Mode.guided, destroy=RUN_ID, backend=backend, on_step=lambda *step: steps.append(step)
    )

    assert steps[:2] == [(RUN_ID, "destruction"), (NEXT_ID, "containment")]
