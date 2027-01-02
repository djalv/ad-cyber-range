"""The assistant's server: a closed contract, the command line's answers, nothing it can change."""

import ast
import hashlib
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import app
from adlab.engine.states import RunState
from adlab.errors import DeploymentError, ProviderError
from adlab.models import Mode, Verdict
from adlab.preflight import Check
from adlab.preflight.platform import TESTED_TOOLS
from adlab.service import DeploymentRequest
from adlab.settings import REPO_ROOT, SCHEMAS_DIR
from adlab.validation.manifest_check import load_schema_validator
from tests.clients import ask, list_tools
from tests.fakes import SEED, FakeLab

RUN_ID = FakeLab.RUN_ID
ARGUMENTS = {
    "get_capabilities": {},
    "get_requirements": {"family": "AD-01"},
    "run_preflight": {},
    "get_diagnostics": {},
    "get_operation": {},
    "get_health": {},
    "get_summary": {},
}
PLANNING = {  # tests/unit/test_assistant_planning.py
    "recommend_profile",
    "validate_configuration",
    "create_plan",
    "get_plan",
    "get_remediation_options",
    "get_student_briefing",
}
OF_A_RUN = ("get_diagnostics", "get_operation", "get_health", "get_summary")
COMMAND = "from adlab.cli.main import app; app()"
runner = CliRunner()


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    """What the checks of the environment found."""
    checks = [
        Check("catalog", Verdict.PASS, "42 families", code="check.catalog"),
        Check("tunnel", Verdict.UNKNOWN, "no answer from 10.13.37.5", code="check.tunnel"),
    ]
    for module in ("diagnostics", "environment"):
        monkeypatch.setattr(f"adlab.service.{module}.check_environment", lambda: checks)
    monkeypatch.setattr("adlab.service.check_environment", lambda: checks)
    return checks


@pytest.fixture
def deploy(lab, backend):
    """Deploy AD-01; with a message, a step stops with it."""

    def _deploy(message="", **choices):
        request = DeploymentRequest("AD-01", seed=SEED, **choices)
        if not message:
            return service.deploy_run(request, backend)
        lab.errors["ad_ds"] = [ProviderError(message)]
        with pytest.raises(DeploymentError):
            service.deploy_run(request, backend)
        return None

    return _deploy


def ask_one(name, arguments=None):
    (answer,) = ask((name, ARGUMENTS[name] if arguments is None else arguments))
    return answer


def run_command(*arguments):
    return json.loads(runner.invoke(app, [*arguments, "--json"]).output)


# ── what is offered ─────────────────────────────────────────────────────────────────────


def test_the_read_operations_are_offered_and_nothing_else():
    tools = {tool.name: tool for tool in list_tools()}

    assert set(tools) == set(ARGUMENTS) | PLANNING
    for tool in tools.values():
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False
        assert tool.input_schema["additionalProperties"] is False
        assert tool.output_schema["additionalProperties"] is False


def test_arguments_are_part_of_the_contract():
    fields = {tool.name: sorted(tool.input_schema.get("properties", {})) for tool in list_tools()}

    assert fields == {
        "get_capabilities": [],
        "get_requirements": ["family"],
        "run_preflight": [],
        "get_diagnostics": ["run_id"],
        "get_operation": ["run_id"],
        "get_health": ["run_id"],
        "get_summary": ["run_id"],
        "recommend_profile": ["memory_gb"],
        "validate_configuration": ["configuration"],
        "create_plan": ["family"],
        "get_plan": ["plan_id"],
        "get_remediation_options": ["code"],
        "get_student_briefing": ["run_id"],
    }


def test_package_reaches_only_what_reads():
    used, imported = set(), set()
    for path in (REPO_ROOT / "src/adlab/assistant").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                used |= {node.attr} if node.value.id == "service" else set()
            if isinstance(node, ast.ImportFrom):
                imported.add(node.module)
                assert node.module != "adlab.service"  # by its name, so that this test sees it
            if isinstance(node, ast.Import):
                imported |= {alias.name for alias in node.names}

    assert used == {
        "check_configuration",
        "collect_diagnostics",
        "create_plan",
        "describe_capabilities",
        "describe_error",
        "describe_requirements",
        "find_briefing",
        "find_health",
        "find_operation",
        "find_plan",
        "get_remediation_options",
        "may_request",
        "recommend_profile",
        "record_call",  # it writes who asked last, for the operator
        "request_operation",  # it writes what waits for a person, who alone can approve it
        "require_assistant",
        "summarize_session",
        "run_preflight",
    }
    assert not {name.split(".")[0] for name in imported} & {"os", "pathlib", "shutil", "io"}


# ── what is answered ────────────────────────────────────────────────────────────────────


@pytest.mark.usefixtures("lab")
def test_capabilities_are_the_version_and_the_catalog_of_the_command_line():
    answer = ask_one("get_capabilities").structured_content

    expected = {**run_command("version"), **run_command("catalog")}
    assert {name: answer[name] for name in expected} == expected
    assert len(answer["families"]) == 42


def test_requirements_are_the_ones_of_the_plan(lab):
    answer = ask_one("get_requirements").structured_content

    plan = run_command("plan", "AD-01")
    assert answer["family"] == plan["scenario"]
    assert answer["machines"] == [
        {
            "role": vm["role"],
            "image": vm["image"],
            "cores": vm["cores"],
            "memory_mb": vm["memory_mb"],
            "disk_gb": vm["disk_gb"],
        }
        for vm in plan["vms"]
    ]
    assert answer["memory_mb"] == sum(load["needed_mb"] for load in plan["memory"])
    assert answer["fits"] is True
    assert answer["tools"] == TESTED_TOOLS
    assert not (lab.root / RUN_ID).exists()


def test_preflight_is_the_doctor_without_the_names():
    answer = ask_one("run_preflight").structured_content

    doctor = run_command("doctor")
    assert answer["ready"] is doctor["ready"] is False
    assert [(one["code"], one["verdict"]) for one in answer["diagnostics"]] == [
        (check["code"], check["verdict"]) for check in doctor["checks"]
    ]
    assert "10.13.37.5" not in json.dumps(answer)


@pytest.mark.parametrize("run_id", [None, RUN_ID])
def test_diagnostics_are_the_ones_of_the_command_line(deploy, run_id):
    deploy("the forest did not answer")
    arguments = [run_id] if run_id else []

    answer = ask_one("get_diagnostics", {"run_id": run_id} if run_id else {})

    assert answer.structured_content == run_command("diagnostics", "show", *arguments)
    assert json.loads(answer.content[0].text) == answer.structured_content


def test_operation_and_health_are_the_two_halves_of_a_run(deploy):
    deploy("the forest did not answer")
    whole = run_command("diagnostics", "show")

    operation, health = (
        answer.structured_content for answer in ask(("get_operation", {}), ("get_health", {}))
    )

    assert operation["operation"] == health["operation"] == whole["operation"]
    assert [one["code"] for one in operation["diagnostics"]] == ["error.provider"]
    assert all(one["code"].startswith("gate.") for one in health["diagnostics"])
    of_the_run = [one for one in whole["diagnostics"] if not one["code"].startswith("check.")]
    assert health["diagnostics"] + operation["diagnostics"] == of_the_run


def test_run_that_is_ready_says_which_gates_passed(deploy):
    deploy()

    operation, health = ask(("get_operation", {}), ("get_health", {}))

    assert operation.structured_content["operation"]["result"] == "done"
    assert operation.structured_content["diagnostics"] == []
    found = health.structured_content["diagnostics"]
    assert {one["verdict"] for one in found} == {"PASS"}
    assert {"gate.g2", "gate.g5"} <= {one["code"] for one in found}


@pytest.mark.usefixtures("lab")
@pytest.mark.parametrize("name", ["get_operation", "get_health"])
def test_without_a_run_there_is_nothing_to_say(name):
    answer = ask_one(name)

    assert not answer.is_error
    assert answer.structured_content["operation"] is None
    assert answer.structured_content["diagnostics"] == []


# ── what is refused ─────────────────────────────────────────────────────────────────────


@pytest.mark.usefixtures("lab")
@pytest.mark.parametrize(
    ("name", "arguments", "said"),
    [
        ("deploy_run", {}, "deploy_run"),
        ("get_capabilities", {"path": "/etc/shadow"}, "path"),
        ("get_diagnostics", {"run_id": "../../etc/passwd"}, "run_id"),
        ("get_diagnostics", {"run_id": 7}, "run_id"),
        ("get_operation", {"id": RUN_ID}, "id"),
        ("get_requirements", {}, "family"),
        ("get_requirements", {"family": "AD-01; id"}, "family"),
        ("get_requirements", {"family": "AD-99"}, "family"),
    ],
)
def test_request_outside_the_contract_is_an_error_and_not_a_guess(name, arguments, said):
    answer = ask_one(name, arguments)

    assert answer.is_error
    found = json.loads(answer.content[0].text)
    assert (found["code"], found["verdict"]) == ("error.request", "FAIL")
    assert said in found["evidence"]
    for value in arguments.values():
        assert str(value) not in found["evidence"]


@pytest.mark.usefixtures("lab")
@pytest.mark.parametrize(
    ("name", "arguments", "code"),
    [
        ("get_operation", {"run_id": "lab-local-01-0099"}, "error.run"),
        ("get_requirements", {"family": "AD-09"}, "error.plan"),
    ],
)
def test_error_has_the_code_and_the_way_out(name, arguments, code):
    answer = ask_one(name, arguments)

    assert answer.is_error
    found = json.loads(answer.content[0].text)
    load_schema_validator(SCHEMAS_DIR / "diagnostic.schema.json").validate(found)
    assert found["code"] == code
    assert found["remedies"]


def test_defect_of_adlab_says_nothing_of_what_it_held(monkeypatch, caplog, capfd):
    def _fail(*_args):
        raise ValueError("Winter-Is-Here-2027")

    monkeypatch.setattr("adlab.service.run_preflight", _fail)

    answer = ask_one("run_preflight")

    assert answer.is_error
    found = json.loads(answer.content[0].text)
    assert (found["code"], found["evidence"]) == ("error.unexpected", "ValueError")
    said = capfd.readouterr()
    assert "Winter-Is-Here-2027" not in answer.content[0].text + caplog.text + said.out + said.err


def test_without_a_key_for_the_pseudonyms_no_text_leaves(lab, monkeypatch):
    lab.root.parent.joinpath("a-file").write_text("", encoding="utf-8")
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(lab.root.parent / "a-file"))

    answer = ask_one("run_preflight")

    assert answer.is_error
    found = json.loads(answer.content[0].text)
    assert found["evidence"] == ""


# ── what never leaves ───────────────────────────────────────────────────────────────────


def test_no_operation_gives_a_secret_an_address_or_a_host_away(deploy, monkeypatch, tmp_path):
    monkeypatch.setenv("PROXMOX_VE_API_TOKEN", "adlab@pve!runs=0b1c-planted-token")
    path = tmp_path / "installation.yaml"
    node = yaml.safe_load(path.read_text(encoding="utf-8"))["resources"]["nodes"][0]["name"]
    deploy(f"{node} at 10.13.37.9 refused adlab@pve!runs=0b1c-planted-token")

    text = "".join(answer.content[0].text for answer in ask(*ARGUMENTS.items()))

    for planted in ("0b1c-planted-token", "10.13.37.", f"{node} ", str(SEED), str(tmp_path)):
        assert planted not in text


@pytest.mark.usefixtures("lab")
def test_note_of_the_catalog_is_sanitized_too(monkeypatch):
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(Path.home() / "missing.yaml"))

    answers = ask(("get_capabilities", {}), ("get_requirements", {"family": "AD-01"}))

    assert all(not answer.is_error for answer in answers)
    assert str(Path.home()) not in "".join(answer.content[0].text for answer in answers)
    assert answers[1].structured_content["fits"] is None


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_hidden_family_is_not_named(deploy, mode):
    deploy("kerberoast_target on dc01 did not answer", mode=mode)

    answers = ask(*((name, {"run_id": RUN_ID}) for name in OF_A_RUN))

    text = "".join(answer.content[0].text for answer in answers)
    for given_away in ("AD-01", "Cerberus", "ad_ds", "kerberoast", "dc01", "logs/"):
        assert given_away not in text


# ── the command and the process (AI-07) ─────────────────────────────────────────────────


def test_command_says_how_to_get_the_sdk(monkeypatch):
    monkeypatch.setitem(sys.modules, "adlab.assistant.server", None)

    result = runner.invoke(app, ["assistant", "serve"])

    assert result.exit_code == 2
    assert "pip install -e '.[assistant]'" in result.output


def test_command_is_for_a_client_and_not_for_a_terminal(monkeypatch):
    monkeypatch.setattr("adlab.cli.main._has_terminal", lambda: True)

    result = runner.invoke(app, ["assistant", "serve"])

    assert result.exit_code == 2
    assert "AI client" in result.output


def digest(directory):
    return {
        str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(directory.rglob("*"))
        if path.is_file() and "last-call" not in path.name  # who asked last, for the operator
    }


def send(process, message):
    process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
    process.stdin.flush()


def connect(settings=None):
    """Start the real server, as a client does, and say hello."""
    process = subprocess.Popen(  # noqa: S603  # our own command
        [sys.executable, "-c", COMMAND, "assistant", "serve"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**os.environ, **(settings or {}), "PYTHONPATH": str(REPO_ROOT / "src")},
    )
    client = {"name": "test", "version": "1"}
    opening = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client}
    send(process, {"id": 1, "method": "initialize", "params": opening})
    assert json.loads(process.stdout.readline())["result"]["serverInfo"]["name"] == "adlab"
    send(process, {"method": "notifications/initialized"})
    return process


def test_client_that_dies_half_way_changes_nothing(deploy, tmp_path):
    deploy("the forest did not answer")
    service.find_operation()  # draws the key of the pseudonyms, as the first answer does
    service.enable_assistant()
    before = digest(tmp_path)
    with socket.create_server(("127.0.0.1", 0)) as provider:
        provider.settimeout(30)
        port = provider.getsockname()[1]
        settings = {
            "PROXMOX_VE_ENDPOINT": f"https://127.0.0.1:{port}/",
            "PROXMOX_VE_API_TOKEN": "adlab@pve!test=0b1c-planted-token",
        }
        process = connect(settings)
        call = {"name": "run_preflight", "arguments": {}}
        send(process, {"id": 2, "method": "tools/call", "params": call})
        connection, _ = provider.accept()  # the check is under way, and waits for an answer
        process.stdin.close()
        process.stdout.close()
        connection.close()

    try:
        process.wait(timeout=60)
        said = process.stderr.read().decode()
    finally:
        process.kill()
        process.stderr.close()

    assert digest(tmp_path) == before
    assert "planted" not in said


def test_client_that_dies_while_a_deployment_goes_on_stops_nothing(lab, deploy):
    service.enable_assistant(may_request=True)
    process = connect()
    killed = []

    def _kill(playbook):
        if playbook == "ad_ds":
            process.kill()
            process.communicate(timeout=60)
            killed.append(playbook)

    lab.on_playbook = _kill
    deploy()

    assert killed == ["ad_ds"]
    status = service.find_run_status(RUN_ID)
    assert status.state is RunState.READY
    assert {result.verdict for result in status.gates} == {Verdict.PASS}
    assert service.summarize_session().pending == ()
