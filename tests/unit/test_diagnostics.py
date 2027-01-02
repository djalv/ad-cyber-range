"""What leaves the controller: diagnostics with a code, and none of the secrets planted here."""

import json
from unittest.mock import Mock
from uuid import UUID

import pytest
import yaml
from pydantic import ValidationError
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import app
from adlab.errors import DeploymentError, ManifestError, ProviderError, RunError
from adlab.models import Diagnostic, Mode, Operation, OperationResult, Retry, Verdict
from adlab.preflight import Check
from adlab.service import DeploymentRequest
from adlab.settings import SCHEMAS_DIR
from adlab.validation.manifest_check import load_schema_validator
from tests.fakes import SEED, FakeLab

RUN_ID = FakeLab.RUN_ID
runner = CliRunner()


@pytest.fixture
def deploy(lab, backend):
    """Deploy AD-01; with a message, a step stops with it."""

    def _deploy(message="", step="ad_ds", **choices):
        if message:
            lab.errors[step] = [ProviderError(message)]
        request = DeploymentRequest("AD-01", seed=SEED, **choices)
        if not message:
            return service.deploy_run(request, backend)
        with pytest.raises(DeploymentError):
            service.deploy_run(request, backend)
        return None

    return _deploy


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    """What the checks of the environment found."""
    checks = [Check("catalog", Verdict.PASS, "42 families", code="check.catalog")]
    monkeypatch.setattr("adlab.service.diagnostics.check_environment", lambda: checks)
    return checks


def find(code, diagnosis=None):
    diagnosis = diagnosis or service.collect_diagnostics()
    return [found for found in diagnosis.diagnostics if found.code == code]


# ── what is said ────────────────────────────────────────────────────────────────────────


def test_without_a_run_the_environment_is_described():
    diagnosis = service.collect_diagnostics()

    assert diagnosis.operation is None
    (catalog,) = diagnosis.diagnostics
    assert (catalog.code, catalog.verdict) == ("check.catalog", Verdict.PASS)
    assert (catalog.evidence, catalog.remedies) == ("42 families", ())


def test_check_that_did_not_pass_says_what_it_means_and_what_can_be_done(environment):
    environment.append(Check("tunnel", Verdict.UNKNOWN, "no answer", code="check.tunnel"))

    (tunnel,) = find("check.tunnel")

    assert tunnel.blocks_release
    assert "cannot reach" in tunnel.impact
    assert [remedy.id for remedy in tunnel.remedies] == ["check-the-tunnel"]


def test_step_that_stopped_has_its_code_and_a_reference_to_its_log(deploy):
    deploy("the forest did not answer")

    diagnosis = service.collect_diagnostics()

    assert diagnosis.operation == Operation(
        id=RUN_ID,
        state="FAILED",
        phase="ad_ds",
        result=OperationResult.FAILED,
        error="error.provider",
        retry=Retry.AFTER_APPROVAL,
        report=f"{RUN_ID}/logs/ad_ds.log",
    )
    (stop,) = find("error.provider", diagnosis)
    assert (stop.subject, stop.evidence) == ("ad_ds", "the forest did not answer")
    assert "resume-the-run" in [remedy.id for remedy in stop.remedies if remedy.needs_approval]


def test_gates_that_passed_are_one_line_each(deploy):
    deploy()

    diagnosis = service.collect_diagnostics(RUN_ID)

    assert diagnosis.operation.result is OperationResult.DONE
    gates = [found for found in diagnosis.diagnostics if found.code.startswith("gate.")]
    assert [gate.code for gate in gates] == [f"gate.g{number}" for number in range(6)]
    assert all("passed" in gate.evidence and not gate.blocks_release for gate in gates)


def test_gate_names_what_did_not_pass(lab, backend):
    lab.scenario_problem = "the site says 500"
    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01", seed=SEED), backend)

    found = [one for code in ("gate.g4", "gate.g5") for one in find(code)]

    assert any(one.subject and "the site says 500" in one.evidence for one in found)
    assert all(one.blocks_release for one in found if one.verdict is not Verdict.PASS)


def test_process_that_died_is_not_taken_for_one_that_ended(lab, deploy):
    def _die(playbook):
        if playbook == "ad_ds":
            lab.keep_record = (lab.root / RUN_ID / "run.json").read_text(encoding="utf-8")

    lab.on_playbook = _die
    deploy()
    (lab.root / RUN_ID / "run.json").write_text(lab.keep_record, encoding="utf-8")

    operation = service.collect_diagnostics().operation

    assert (operation.phase, operation.result) == ("ad_ds", OperationResult.NOT_ENDED)
    assert operation.retry is Retry.RECONCILE_FIRST


@pytest.mark.usefixtures("lab")
def test_unknown_run_is_refused():
    with pytest.raises(RunError):
        service.collect_diagnostics("lab-local-01-0099")


def test_record_nobody_can_read_is_a_diagnostic_too(lab, deploy):
    deploy()
    (lab.root / RUN_ID / "run.json").write_text("{", encoding="utf-8")

    diagnosis = service.collect_diagnostics()

    assert diagnosis.operation is None
    (broken,) = find("error.run", diagnosis)
    assert broken.verdict is Verdict.UNKNOWN


# ── what is not said (AI-05, AI-06) ─────────────────────────────────────────────────────


def test_no_planted_secret_leaves_from_any_source(lab, deploy, environment, monkeypatch):
    planted = {
        "a variable": "env-Hunter2-value",
        "a password": "Spring-Hunter2",
        "a token": str(UUID(int=SEED)),
        "a hash": "0123456789abcdef" * 2,
    }
    monkeypatch.setenv("SOME_API_TOKEN", planted["a variable"])
    text = (
        f"{planted['a variable']} password={planted['a password']} "
        f"robot@pve!engine={planted['a token']} {planted['a hash']}"
    )
    environment.append(Check("node", Verdict.FAIL, text, code="check.node", subject=text))
    deploy(f"{text} {lab.BOOT_PASSWORD}")  # the run's own passwords are only near the run

    said = json.dumps([one.model_dump() for one in service.collect_diagnostics().diagnostics])

    assert "check.node" in said
    assert "error.provider" in said
    for secret in (*planted.values(), lab.BOOT_PASSWORD):
        assert secret not in said


def test_password_of_an_open_run_is_found_by_its_value(lab, deploy, environment):
    deploy()
    path = lab.root / RUN_ID / "secrets/one-more"
    path.parent.mkdir(exist_ok=True)
    path.write_text("Plain.Words.77", encoding="utf-8")
    environment.append(Check("node", Verdict.FAIL, "got Plain.Words.77", code="check.node"))

    (node,) = find("check.node")

    assert node.evidence == "got ********"


@pytest.mark.usefixtures("lab")
def test_names_and_addresses_become_pseudonyms(environment, valid_installation):
    node = valid_installation["resources"]["nodes"][0]["name"]
    protected = str(valid_installation["network"]["protected"][0]["address"])
    detail = f"{node} at {protected} asked 198.51.100.7"
    environment.append(Check("node", Verdict.FAIL, detail, code="check.node", subject=node))

    (first,), (again,) = find("check.node"), find("check.node")

    assert first.subject == "node-1"
    assert first.evidence.startswith("node-1 at protected-1 asked address-")
    assert first == again  # the same in every answer


@pytest.mark.usefixtures("lab")
def test_hosts_named_in_the_environment_have_an_alias(environment, monkeypatch):
    monkeypatch.setenv("OPNSENSE_URL", "https://wall.example.test:4443/api")
    detail = "no address for wall.example.test"
    environment.append(Check("gateway api", Verdict.UNKNOWN, detail, code="check.gateway-api"))

    (gateway,) = find("check.gateway-api")

    assert gateway.evidence == "no address for gateway"


def test_key_of_the_pseudonyms_is_private_and_stays(lab):
    service.collect_diagnostics()
    (path,) = lab.root.glob(".*.key")
    key = path.read_bytes()

    service.collect_diagnostics()

    assert path.read_bytes() == key
    assert len(key) == 32
    assert path.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_hidden_family_gives_no_phase_reason_check_or_seed_away(deploy, mode):
    deploy("app01 lost its site", step="app_iis", mode=mode)
    diagnosis = service.collect_diagnostics()

    assert diagnosis.operation.report == ""
    assert diagnosis.operation.phase.startswith("phase ")
    said = json.dumps([one.model_dump() for one in diagnosis.diagnostics])
    for word in ("app01", "iis", "AD-01", str(SEED)):
        assert word not in said


@pytest.mark.parametrize("run_id", [None, RUN_ID])
def test_trouble_with_a_run_is_not_quoted_because_its_mode_is_not_known(
    deploy, monkeypatch, run_id
):
    deploy(mode=Mode.blind)
    message = "cannot read scenarios/AD-01-cerberus/engagement.yaml"
    failure = Mock(side_effect=ManifestError(message))
    monkeypatch.setattr("adlab.service.diagnostics.find_run_status", failure)

    (trouble,) = find("error.manifest", service.collect_diagnostics(run_id))

    assert trouble.evidence == "adlab status says more"


def test_gates_of_a_hidden_family_are_only_their_verdicts(lab, backend):
    lab.scenario_problem = "the site says 500"
    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01", seed=SEED, mode=Mode.blind), backend)

    gates = [
        one for one in service.collect_diagnostics().diagnostics if one.code.startswith("gate.")
    ]

    assert len({gate.code for gate in gates}) == len(gates)
    assert all((gate.subject, gate.evidence) == ("", "") for gate in gates)
    assert any(gate.verdict is Verdict.FAIL for gate in gates)


# ── the contract ────────────────────────────────────────────────────────────────────────

DIAGNOSTIC = {
    "schema_version": 1,
    "code": "check.tunnel",
    "verdict": "FAIL",
    "subject": "",
    "blocks_release": True,
    "evidence": "no answer",
    "impact": "Nothing works.",
    "remedies": [{"id": "wait", "text": "wait", "guide": "", "needs_approval": False}],
}
OPERATION = {
    "schema_version": 1,
    "id": RUN_ID,
    "state": "FAILED",
    "phase": "ad_ds",
    "result": "failed",
    "error": "error.provider",
    "retry": "after approval",
    "report": "",
}


@pytest.mark.parametrize(
    ("model", "name", "valid", "change"),
    [
        (Diagnostic, "diagnostic", DIAGNOSTIC, {}),
        (Diagnostic, "diagnostic", DIAGNOSTIC, {"schema_version": 2}),
        (Diagnostic, "diagnostic", DIAGNOSTIC, {"code": "tunnel"}),
        (Diagnostic, "diagnostic", DIAGNOSTIC, {"code": "check.Tunnel"}),
        (Diagnostic, "diagnostic", DIAGNOSTIC, {"verdict": "OK"}),
        (Diagnostic, "diagnostic", DIAGNOSTIC, {"evidence": "x" * 501}),
        (Diagnostic, "diagnostic", DIAGNOSTIC, {"command": "adlab destroy"}),
        (
            Diagnostic,
            "diagnostic",
            DIAGNOSTIC,
            {"remedies": [{"id": "a", "text": "", "run": ""}]},
        ),
        (Diagnostic, "diagnostic", DIAGNOSTIC, {"remedies": DIAGNOSTIC["remedies"] * 9}),
        (Operation, "operation", OPERATION, {}),
        (Operation, "operation", OPERATION, {"error": ""}),
        (Operation, "operation", OPERATION, {"error": "broken"}),
        (Operation, "operation", OPERATION, {"result": "running"}),
        (Operation, "operation", OPERATION, {"retry": "yes"}),
        (Operation, "operation", OPERATION, {"id": "../x"}),
        (Operation, "operation", OPERATION, {"url": "http://x"}),
    ],
)
def test_schema_and_model_accept_and_refuse_the_same(model, name, valid, change):
    document = {**valid, **change}
    schema = load_schema_validator(SCHEMAS_DIR / f"{name}.schema.json")

    try:
        model.model_validate_json(json.dumps(document))
        is_accepted = True
    except ValidationError:
        is_accepted = False

    assert schema.is_valid(document) is is_accepted


def test_everything_that_is_said_follows_the_schemas(deploy):
    deploy("no")

    answer = json.loads(runner.invoke(app, ["diagnostics", "show", "--json"]).output)

    diagnostic, operation = (
        load_schema_validator(SCHEMAS_DIR / f"{name}.schema.json")
        for name in ("diagnostic", "operation")
    )
    operation.validate(answer["operation"])
    assert len(answer["diagnostics"]) >= 2
    for one in answer["diagnostics"]:
        diagnostic.validate(one)


# ── the command line ────────────────────────────────────────────────────────────────────


def test_command_shows_the_code_and_the_way_out(deploy):
    deploy("the forest did not answer")

    result = runner.invoke(app, ["diagnostics", "show", RUN_ID], env={"COLUMNS": "200"})
    output = " ".join(result.output.split())

    assert result.exit_code == 0
    assert "error.provider" in output
    assert "the forest did not answer" in output
    assert "adlab deploy --resume" in output


@pytest.mark.usefixtures("lab")
def test_error_of_a_command_ends_with_its_code():
    result = runner.invoke(app, ["status", "lab-local-01-0099"])

    assert result.exit_code == 2
    assert "code: error.run" in result.output


@pytest.mark.usefixtures("lab")
def test_operation_that_failed_half_way_ends_with_its_code_too(lab, backend, monkeypatch):
    monkeypatch.setattr("adlab.service.deployments.build_backend", lambda *_args: backend)
    lab.errors["ad_ds"] = [ProviderError("no")]

    result = runner.invoke(app, ["deploy", "AD-01"])

    assert result.exit_code == 1
    assert "code: error.deployment" in result.output


def test_broken_installation_file_is_no_reason_to_say_nothing(tmp_path):
    (tmp_path / "installation.yaml").write_text(yaml.safe_dump({"a": 1}), encoding="utf-8")

    assert service.collect_diagnostics().diagnostics
