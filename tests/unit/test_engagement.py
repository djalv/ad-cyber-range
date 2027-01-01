"""An engagement: what the student is told, when it ends, and what stays hidden until then."""

import json
from base64 import b64encode
from datetime import UTC, datetime, timedelta

import pytest
import yaml

from adlab import service
from adlab.engine.catalog import load_catalog
from adlab.engine.states import RunState
from adlab.errors import CompileError, ProviderError, RunError
from adlab.models import Engagement, Mode
from adlab.service import DeploymentRequest
from adlab.service.instructor import INSTRUCTOR_FILE
from adlab.settings import CATALOG_PATH, SCENARIOS_DIR, runs_dir
from tests.fakes import SEED, FakeLab

RUN_ID = FakeLab.RUN_ID
KEY = b64encode(b"student-" * 4).decode()
OTHER_KEY = b64encode(b"another-" * 4).decode()
WINDOW = timedelta(minutes=150)
HIDDEN = [Mode.blind, Mode.exam]
CONTRACTS = sorted(SCENARIOS_DIR.glob("AD-*/engagement.yaml"))


@pytest.fixture
def deploy(lab, backend):
    """Deploy AD-01; the calls start again from none."""

    def _deploy(mode=Mode.guided, **choices):
        service.deploy_run(DeploymentRequest("AD-01", mode=mode, **choices), backend)
        lab.calls.clear()
        return lab

    return _deploy


def describe_host(lab, name="dc01"):
    address = lab.definition["vms"][name]["ipv4_address"].partition("/")[0]
    return f"| {name} | {address} |"


def open_run(backend, key=KEY, now=None):
    return service.export_access(RUN_ID, key, backend, now)


# ── the contract ────────────────────────────────────────────────────────────────────────


def test_contract_names_the_runs_own_machines_networks_and_end(deploy, backend):
    lab = deploy()

    contract = open_run(backend).contract

    assert "Helios Services Ltd." in contract
    assert describe_host(lab) in contract
    assert "| LAB-SERVER | 10.29.20.0/24 |" in contract
    assert f"{lab.alarms[RUN_ID]:%Y-%m-%d %H:%M} UTC" in contract
    assert "**Q3**" in contract


def test_contract_stays_with_the_record_of_the_run(deploy, backend):
    deploy()

    handover = open_run(backend)
    service.destroy_run(RUN_ID, backend)

    assert handover.contract_path == runs_dir() / RUN_ID / "engagement.md"
    assert handover.contract_path.read_text(encoding="utf-8") == handover.contract


@pytest.mark.parametrize("mode", HIDDEN)
def test_hidden_modes_get_the_contract_that_does_not_name_the_theme(deploy, backend, mode):
    lab = deploy(mode)

    contract = open_run(backend).contract

    assert describe_host(lab) in contract
    for word in ("AD-01", "Cerberus", "SPN", "service-account", "service identities", mode.value):
        assert word not in contract


@pytest.mark.parametrize("path", CONTRACTS, ids=lambda path: path.parent.name)
def test_every_family_has_a_contract_for_the_modes_that_hide_it(path):
    engagement = Engagement.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    families = {family.id: family for family in load_catalog(CATALOG_PATH)}

    assert engagement.blind is not None
    text = engagement.blind.model_dump_json().lower()
    assert engagement.family.lower() not in text
    assert families[engagement.family].codename.lower() not in text


@pytest.mark.parametrize("path", CONTRACTS, ids=lambda path: path.parent.name)
def test_scope_of_a_contract_is_what_the_family_builds(path):
    scope = yaml.safe_load(path.read_text("utf-8"))["scope"]["in_scope"]
    family = yaml.safe_load((path.parent / "family.yaml").read_text("utf-8"))

    assert set(scope["hosts"]) == set(family["vms"])
    assert set(scope["networks"]) == set(family["segments"])


def test_family_that_would_give_itself_away_is_not_deployed_hidden(
    lab, backend, tmp_path, monkeypatch
):
    text = CONTRACTS[0].read_text(encoding="utf-8")
    document = yaml.safe_load(text)
    del document["blind"]
    directory = tmp_path / "scenarios/AD-01-cerberus"
    directory.mkdir(parents=True)
    for name in ("manifest.yaml", "family.yaml", "briefing.md"):
        (directory / name).write_text((CONTRACTS[0].parent / name).read_text(encoding="utf-8"))
    (directory / "engagement.yaml").write_text(yaml.safe_dump(document), encoding="utf-8")
    monkeypatch.setattr("adlab.service.scenarios.SCENARIOS_DIR", tmp_path / "scenarios")

    with pytest.raises(CompileError, match="no contract for the modes that hide it"):
        service.deploy_run(DeploymentRequest("AD-01", mode=Mode.blind), backend)

    assert lab.calls == []


# ── the variant nobody is told ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("mode", HIDDEN)
def test_hidden_modes_draw_an_exercise_and_not_the_safe_variant(deploy, mode):
    lab = deploy(mode)

    assert lab.record.variant == "default"


@pytest.mark.parametrize("mode", HIDDEN)
def test_a_variant_that_was_chosen_is_not_drawn(deploy, mode):
    assert deploy(mode, variant="hardened").record.variant == "hardened"


@pytest.mark.parametrize("mode", HIDDEN)
def test_nothing_shown_about_a_hidden_run_says_what_it_is(deploy, backend, mode):
    lab = deploy(mode, seed=SEED)
    open_run(backend)

    shown = f"{service.find_run_status(RUN_ID)} {service.list_past_runs()}"

    assert str(lab.record.seed) not in shown
    assert lab.record.variant not in shown.replace("default_factory", "")
    assert "AD-01" not in shown


def test_answer_key_is_sealed_with_the_instructors_own_key(deploy):
    lab = deploy(Mode.blind, seed=SEED)

    sealed = (runs_dir() / RUN_ID / INSTRUCTOR_FILE).read_bytes()

    assert str(SEED).encode() not in sealed
    answers = json.loads(lab.instructor.unseal(sealed))
    assert (answers["scenario"], answers["variant"], answers["seed"]) == ("AD-01", "default", SEED)
    assert set(answers["artifact_ids"]) == {"dc01", "app01", "ws01"}


def test_answer_key_outlives_the_run_and_holds_no_password(deploy, backend):
    lab = deploy()

    service.destroy_run(RUN_ID, backend)

    answers = lab.instructor.unseal((runs_dir() / RUN_ID / INSTRUCTOR_FILE).read_bytes()).decode()
    assert "Hunter2" not in answers
    assert "password" not in answers


def test_nothing_is_created_without_the_instructors_key(lab, backend):
    lab.instructor.is_broken = True

    with pytest.raises(ProviderError, match="no key"):
        service.deploy_run(DeploymentRequest("AD-01"), backend)

    assert lab.calls == []


# ── the end of the window ───────────────────────────────────────────────────────────────


def test_no_access_opens_before_its_end_is_set(deploy, backend):
    lab = deploy()

    before = datetime.now(UTC)
    open_run(backend)

    assert lab.calls == ["close admin path", "set alarm", "authorize"]
    assert before + WINDOW <= lab.alarms[RUN_ID] <= datetime.now(UTC) + WINDOW


def test_access_without_an_end_stays_closed(deploy, backend):
    lab = deploy()
    lab.errors["set alarm"] = [ProviderError("systemctl failed")]

    with pytest.raises(ProviderError, match="systemctl"):
        open_run(backend)

    assert lab.student is None
    assert lab.state is RunState.READY


def test_access_that_did_not_open_has_no_end_waiting(deploy, backend):
    lab = deploy()
    lab.errors["authorize"] = [ProviderError("no answer")]

    with pytest.raises(ProviderError, match="no answer"):
        open_run(backend)

    assert lab.alarms == {}


def test_another_key_does_not_move_the_end(deploy, backend):
    lab = deploy()
    open_run(backend)
    end = lab.record.activated_at + WINDOW

    open_run(backend, OTHER_KEY, now=end - timedelta(minutes=90))

    assert lab.alarms[RUN_ID] == end


def test_failed_change_of_key_keeps_the_end(deploy, backend):
    lab = deploy()
    open_run(backend)
    lab.errors["authorize"] = [ProviderError("no answer")]

    with pytest.raises(ProviderError):
        open_run(backend, OTHER_KEY)

    assert RUN_ID in lab.alarms


def test_nobody_gets_in_after_the_end(deploy, backend):
    lab = deploy()
    open_run(backend)
    service.revoke_access(RUN_ID, backend)
    lab.calls.clear()

    with pytest.raises(RunError, match=f"window is over.*adlab finish {RUN_ID}"):
        open_run(backend, OTHER_KEY, now=lab.record.activated_at + WINDOW)

    assert lab.calls == []


def test_finish_shuts_the_student_out_before_it_says_so(deploy, backend):
    lab = deploy()
    open_run(backend)

    service.finish_run(RUN_ID, backend)

    assert lab.student is None
    assert lab.alarms == {}
    assert (lab.state, lab.record.access_open) == (RunState.FINISHED, False)


def test_run_whose_student_may_still_be_in_is_not_finished(deploy, backend):
    lab = deploy()
    open_run(backend)
    lab.errors["revoke"] = [ProviderError("RUN_ALLOWED is still open on the gateway")]

    with pytest.raises(ProviderError, match="still open"):
        service.finish_run(RUN_ID, backend)

    assert (lab.state, lab.record.access_open) == (RunState.ACTIVE, True)
    assert RUN_ID in lab.alarms  # it tries again


def test_run_nobody_entered_can_be_finished(deploy, backend):
    lab = deploy()

    service.finish_run(RUN_ID, backend)

    assert lab.state is RunState.FINISHED


def test_finishing_twice_changes_nothing(deploy, backend):
    lab = deploy()
    service.finish_run(RUN_ID, backend)
    history = lab.record.history

    service.finish_run(RUN_ID, backend)

    assert lab.record.history == history


@pytest.mark.parametrize("state", ["CONFIGURING", "FAILED", "QUARANTINED", "DESTROYED"])
def test_run_without_an_engagement_cannot_be_finished(deploy, backend, state):
    lab = deploy()
    lab.set_state(state)

    with pytest.raises(RunError, match=f"{state}.*no engagement"):
        service.finish_run(RUN_ID, backend)


def test_window_that_closed_without_the_controller_ends_when_it_returns(deploy, backend):
    """EG-01: the alarm rings late, and nothing of what the dead process knew is needed."""
    lab = deploy()
    open_run(backend)

    late = lab.record.activated_at + WINDOW + timedelta(hours=5)
    assert service.find_run_status(RUN_ID, now=late).access.minutes_left == -300
    service.finish_run(RUN_ID, backend)

    assert lab.student is None
    assert lab.state is RunState.FINISHED


def test_destroyed_run_leaves_no_alarm(deploy, backend):
    lab = deploy()
    open_run(backend)

    service.destroy_run(RUN_ID, backend)

    assert lab.alarms == {}
