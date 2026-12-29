"""`adlab gateway`: the policy as a transaction that fails closed (spec §13.5, ADR-0036)."""

import json
from base64 import b64encode
from dataclasses import replace

import pytest
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import EXIT_ERROR, EXIT_FAILED, app
from adlab.engine.gateway_policy import ADMIN_TABLE, STUDENT_TABLE, WAY_RULES
from adlab.engine.gateway_state import LoadedRule, list_open_ways
from adlab.engine.installer import Action, Kind
from adlab.engine.runs import RunRegistry
from adlab.errors import InstallationError, ProviderError, RunLockedError
from adlab.providers.secret_store import AgeSecretStore
from adlab.service import DeploymentRequest
from adlab.service.gateway import GatewayTools
from adlab.settings import gateway_journal_path, runs_dir
from tests.gateway import FakeGateway, Interrupted, read_fixture
from tests.helpers import flat

CONTROLLER_KEY = b64encode(b"control-" * 4).decode()
OTHER_KEY = b64encode(b"another-" * 4).decode()


class FakeStore:
    def __init__(self):
        self.backups = {}

    def back_up(self, name, content):
        self.backups[name] = content


@pytest.fixture
def gateway(lab):  # noqa: ARG001  # its installation file and runs
    return FakeGateway()


@pytest.fixture
def new_gateway(lab):  # noqa: ARG001
    """One that comes from the image: interfaces, and nothing of the policy."""
    answer = read_fixture()
    made = {"peer", "instance", "alias", "group", "rule"}
    answer["items"] = [item for item in answer["items"] if item["kind"] not in made]
    for item in answer["items"]:
        if item["name"] == "WireGuard":
            item["values"]["value"] = "0"
    answer["rules"] = [line for line in answer["rules"] if " quick on vtnet0 " in line][1:]
    answer["tables"] = {}
    answer["devices"] = [
        line.replace(" LAB", "") for line in answer["devices"] if "10.220." not in line
    ]
    return FakeGateway(answer)


@pytest.fixture
def store():
    return FakeStore()


@pytest.fixture
def tools(gateway, store):
    return GatewayTools(gateway, store)


@pytest.fixture
def deploy(backend):
    return lambda: service.deploy_run(DeploymentRequest("AD-01", seed=82914), backend)


def converge(tools, key=""):
    plan = service.plan_gateway(tools, key)
    return service.apply_gateway(plan.plan_id, tools, key)


def read_journal():
    lines = gateway_journal_path().read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def list_loaded_ways(gateway):
    refs = {item.ref for item in gateway.state.items if item.name in WAY_RULES}
    return [rule.text for rule in gateway.state.rules if rule.label in refs]


# ── the plan ──────────────────────────────────────────────────────────────────────────────


def test_plan_changes_nothing(gateway, tools):
    before = gateway.state

    plan = service.plan_gateway(tools)

    assert gateway.state is before
    assert gateway.steps == ["read"]
    assert plan.is_applicable
    assert {change.action for change in plan.changes} == {Action.ADOPT}
    assert not gateway_journal_path().exists()


@pytest.mark.parametrize(
    ("version", "blockers", "notes"),
    [("26.1.6_2", 0, 0), ("26.1.9", 0, 1), ("26.7", 1, 0), ("25.7.11", 1, 0)],
)
def test_version_is_the_tested_one(gateway, tools, version, blockers, notes):
    gateway.state = replace(gateway.state, version=version)

    plan = service.plan_gateway(tools)

    assert len([line for line in plan.blockers if version in line]) == blockers
    assert len([line for line in plan.notes if version in line]) == notes


def test_way_that_somebody_else_opened_stops_the_plan(gateway, tools):
    rule = LoadedRule("pass in quick on LAB inet all flags S/SA keep state", "foreign")
    gateway.state = replace(gateway.state, rules=(*gateway.state.rules, rule))

    plan = service.plan_gateway(tools)

    assert plan.blockers == (f"a rule that is not the policy's: {rule.text}",)
    with pytest.raises(InstallationError, match="not the policy's"):
        service.apply_gateway(plan.plan_id, tools)
    assert set(gateway.steps) == {"read"}


def test_nothing_changes_while_a_run_exists(deploy, gateway, tools):
    run = deploy()

    plan = service.plan_gateway(tools)

    assert plan.blockers == (
        f"run {run.run_id} is READY, and its gates passed with the policy as it is: "
        "destroy it first",
    )
    with pytest.raises(InstallationError, match="destroy it first"):
        service.apply_gateway(plan.plan_id, tools)
    assert set(gateway.steps) == {"read"}


def test_plan_that_changed_since_is_not_applied(gateway, tools):
    plan = service.plan_gateway(tools)
    fewer = tuple(item for item in gateway.state.items if item.name != "RUN_SCOPE")
    gateway.state = replace(gateway.state, items=fewer)

    with pytest.raises(InstallationError, match="is not the plan any more"):
        service.apply_gateway(plan.plan_id, tools)

    assert set(gateway.steps) == {"read"}


def test_nothing_changes_while_another_operation_runs(gateway, tools):
    plan = service.plan_gateway(tools)

    with (
        RunRegistry(runs_dir()).writing(),
        pytest.raises(RunLockedError),
    ):
        service.apply_gateway(plan.plan_id, tools)

    assert set(gateway.steps) == {"read"}


def test_drift_that_is_only_in_pf_is_a_change(gateway, tools):
    converge(tools)
    gateway.state = replace(gateway.state, is_filtering=False)

    (change,) = service.plan_gateway(tools).changes

    assert (change.wanted.kind, change.found.values["state"]) == (Kind.FILTER, "pf is off")


# ── the transaction ───────────────────────────────────────────────────────────────────────


def test_gateway_of_the_old_scripts_converges_and_stays(gateway, tools, store):
    left = converge(tools)

    assert not left.changes
    assert not left.blockers
    assert len(list_loaded_ways(gateway)) == 5
    assert list_open_ways(gateway.state) == ()
    assert gateway.timer is None
    (name,) = store.backups
    assert name.startswith("opnsense-config-")
    assert store.backups[name] == "<opnsense/>\n"


def test_second_time_changes_nothing(gateway, tools):
    converge(tools)
    items, steps = gateway.state.items, len(gateway.steps)

    plan = service.plan_gateway(tools)

    assert not plan.changes
    assert not plan.is_applicable
    assert gateway.state.items == items
    assert gateway.steps[steps:] == ["read"]


def test_new_gateway_gets_everything_and_no_second_copy(new_gateway, store):
    tools = GatewayTools(new_gateway, store)
    blocked = service.plan_gateway(tools)
    assert blocked.blockers == (
        "peer admin-controller does not exist yet: give its key with --controller-key",
    )

    left = converge(tools, CONTROLLER_KEY)

    assert not left.changes
    names = [(item.kind, item.name) for item in new_gateway.state.items]
    assert len(names) == len(set(names))
    assert not service.plan_gateway(tools).changes
    student = next(item for item in new_gateway.state.items if item.name == "student")
    assert student.values["enabled"] == "0"


def test_controllers_key_can_be_replaced(tools):
    converge(tools)

    plan = service.plan_gateway(tools, OTHER_KEY)

    assert [change.wanted.name for change in plan.changes] == ["admin-controller"]


def test_controllers_key_must_be_one(tools):
    with pytest.raises(InstallationError, match="not a WireGuard public key"):
        service.plan_gateway(tools, "my key")


def test_phases_are_recorded_with_what_they_were_about(tools):
    converge(tools)

    entries = read_journal()

    phases = ["protection", "configuration", "application", "verification", "release"]
    assert [entry["phase"] for entry in entries if entry["outcome"] == "done"] == phases
    assert entries[0]["detail"].startswith("OPNsense 26.1.6_2: adopt vlan vtnet1_vlan10, ")
    assert gateway_journal_path().stat().st_mode & 0o777 == 0o600


def list_texts(gateway):
    return [rule.text for rule in gateway.state.rules]


@pytest.mark.parametrize("filled", [True, False])
@pytest.mark.usefixtures("lab")
def test_interruption_anywhere_leaves_no_way_open_and_can_be_finished(deploy, store, filled):
    """Die before each step in turn, those inside one call to the gateway included."""
    whole = FakeGateway()
    policies = [list_texts(whole)]
    converge(GatewayTools(whole, store))
    policies.append(list_texts(whole))
    assert len(whole.steps) > 20
    for step in range(1, len(whole.steps) - 1):  # the first and the last only read, for the plans
        gateway = FakeGateway()
        tools = GatewayTools(gateway, store)
        plan = service.plan_gateway(tools)
        if filled:  # somebody opened both by hand
            gateway.fill_tables(**{ADMIN_TABLE: ["10.220.0.2"], STUDENT_TABLE: ["10.29.0.0/16"]})
        gateway.dies_at = step
        with pytest.raises(Interrupted):
            service.apply_gateway(plan.plan_id, tools)

        started = "empty" in gateway.steps
        assert list_open_ways(gateway.state) == () or not started, step
        assert_ways_are_loaded_only_with_a_whole_policy(gateway, policies, step)
        gateway.run_out_of_time()
        assert_ways_are_loaded_only_with_a_whole_policy(gateway, policies, step)
        if started:
            with pytest.raises(ProviderError, match="adlab gateway"):
                deploy()

        gateway.dies_at = None
        assert not converge(tools).changes, step
        assert len(list_loaded_ways(gateway)) == 5


def assert_ways_are_loaded_only_with_a_whole_policy(gateway, policies, step):
    assert not list_loaded_ways(gateway) or list_texts(gateway) in policies, step


def test_policy_that_pf_did_not_take_is_never_released(gateway, tools):
    plan = service.plan_gateway(tools)
    gateway.breaks_rules = True

    with pytest.raises(InstallationError, match="stopped in verification") as caught:
        service.apply_gateway(plan.plan_id, tools)

    assert "the rules on LAB are not the policy's" in str(caught.value)
    assert "adlab gateway --restore" in str(caught.value)
    assert list_loaded_ways(gateway) == []
    assert gateway.timer is not None  # nobody confirmed: OPNsense goes back by itself
    assert read_journal()[-1]["outcome"] == "failed"


def test_plan_says_where_the_last_change_stopped(gateway, tools):
    plan = service.plan_gateway(tools)
    gateway.breaks_rules = True
    with pytest.raises(InstallationError):
        service.apply_gateway(plan.plan_id, tools)
    gateway.breaks_rules = False

    changes = service.plan_gateway(tools).changes

    (loaded,) = [change for change in changes if change.wanted.kind is Kind.FILTER]
    assert loaded.found.values["state"].startswith("the last change stopped in verification")


def test_somebody_who_changes_the_gateway_meanwhile_stops_it(gateway, tools):
    plan = service.plan_gateway(tools)
    fetch = gateway.fetch_config

    def _fetch():
        gateway.state = replace(
            gateway.state,
            items=tuple(
                replace(item, values={**item.values, "port": "51999"})
                if item.kind is Kind.INSTANCE
                else item
                for item in gateway.state.items
            ),
        )
        return fetch()

    gateway.fetch_config = _fetch

    with pytest.raises(InstallationError, match="nobody approved: change instance adlab"):
        service.apply_gateway(plan.plan_id, tools)


def test_no_backup_no_change(gateway, tools, store):
    plan = service.plan_gateway(tools)
    items = gateway.state.items

    def _refuse(name, content):  # noqa: ARG001
        msg = "the disk is full"
        raise ProviderError(msg)

    store.back_up = _refuse

    with pytest.raises(InstallationError, match="stopped in protection: the disk is full"):
        service.apply_gateway(plan.plan_id, tools)
    assert gateway.state.items == items


# ── the way back ──────────────────────────────────────────────────────────────────────────


def test_restore_puts_back_what_was_there_before_the_first_attempt(deploy, gateway, tools):
    before = gateway.state.items
    for step in (12, 30):  # interrupted twice, the second time further on
        gateway.dies_at = step
        with pytest.raises(Interrupted):
            converge(tools)
    gateway.dies_at = None
    assert gateway.state.items != before

    service.restore_gateway(tools)

    assert gateway.state.items == before
    assert list_open_ways(gateway.state) == ()
    assert read_journal()[-1]["phase"] == "restore"
    assert deploy().run_id


def test_there_is_nothing_to_restore_after_a_change_that_ended(tools):
    converge(tools)

    with pytest.raises(InstallationError, match="ended"):
        service.restore_gateway(tools)


# ── the engine ────────────────────────────────────────────────────────────────────────────


def test_student_is_not_let_in_while_a_change_is_unfinished(deploy, backend):
    run = deploy()
    path = gateway_journal_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"at": "2026-12-29T12:00:00Z", "plan_id": "x", "phase": "release"}
    path.write_text(json.dumps({**entry, "outcome": "started", "revision": "1", "detail": ""}))

    with pytest.raises(ProviderError, match="stopped in release"):
        service.export_access(run.run_id, CONTROLLER_KEY, backend)


# ── the backup ────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def secrets(tmp_path, monkeypatch):
    """An imitation of adlab-secrets that answers a digest and keeps what it was given."""

    def _answer(digest):
        program = tmp_path / "adlab-secrets"
        program.write_text(
            f'#!/bin/sh\necho "$@" > {tmp_path}/call\ncat > {tmp_path}/copy\n{digest}\n'
        )
        program.chmod(0o755)
        monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
        return tmp_path

    return _answer


def test_backup_goes_through_a_pipe_and_is_checked(secrets):
    directory = secrets("cd $(dirname $0); sha256sum copy | cut -d' ' -f1")

    AgeSecretStore().back_up("opnsense-config-1", "<opnsense>secret</opnsense>")

    assert (directory / "call").read_text() == "backup opnsense-config-1\n"
    assert (directory / "copy").read_text() == "<opnsense>secret</opnsense>"


def test_backup_that_decrypts_to_something_else_is_none(secrets):
    secrets("echo 0123")

    with pytest.raises(ProviderError, match="does not decrypt to what was sent") as caught:
        AgeSecretStore().back_up("opnsense-config-1", "<opnsense>secret</opnsense>")
    assert "secret<" not in str(caught.value)


# ── the command ───────────────────────────────────────────────────────────────────────────


@pytest.fixture
def command(tools, monkeypatch):
    monkeypatch.setattr("adlab.service.open_gateway", lambda: tools)

    def _run(*args, answer=""):
        return CliRunner().invoke(app, ["gateway", *args], input=answer)

    return _run


def test_command_shows_the_plan_and_changes_nothing(command, gateway):
    result = command("--plan")

    assert result.exit_code == 0, result.output
    text = flat(result.output)
    assert "adopt rule Lab to the Internet" in text
    assert "adopt vlan vtnet1_vlan10" in text
    assert "note: alias RUN_SCOPE is not in the policy" in text
    assert gateway.steps == ["read"]


def test_command_converges_once_confirmed(command, gateway):
    assert command(answer="n\n").exit_code == EXIT_FAILED
    assert set(gateway.steps) == {"read"}

    result = command(answer="y\n")

    assert result.exit_code == 0, result.output
    assert "the gateway has its policy" in result.output
    assert command().exit_code == 0
    assert "nothing to change" in command().output


def test_command_takes_an_approved_plan(command, gateway):
    plan_id = json.loads(command("--plan", "--json").stdout)["plan_id"]

    assert command("--approve", plan_id).exit_code == 0
    assert len(list_loaded_ways(gateway)) == 5


def test_command_does_not_offer_a_blocked_plan(command, gateway):
    gateway.state = replace(gateway.state, version="27.1")

    result = command()

    assert result.exit_code == EXIT_FAILED
    assert "never tested" in result.output
    assert set(gateway.steps) == {"read"}


def test_command_undoes_what_stopped(command, gateway):
    before = gateway.state.items
    gateway.breaks_rules = True
    failed = command(answer="y\n")
    gateway.breaks_rules = False
    assert failed.exit_code == EXIT_ERROR
    assert "stopped in verification" in flat(failed.output)

    result = command("--restore", answer="y\n")

    assert result.exit_code == 0, result.output
    assert gateway.state.items == before
    assert command("--restore", answer="y\n").exit_code == EXIT_ERROR


@pytest.mark.parametrize(
    "args",
    [["--json"], ["--plan", "--approve", "0123456789ab"], ["--restore", "--plan"]],
)
def test_command_refuses_options_that_do_not_go_together(command, gateway, args):
    assert command(*args).exit_code == EXIT_ERROR
    assert gateway.steps == []
