"""Command-line interface: rendering, exit codes and the stub contract."""

import os
import re
import signal
import time

import pytest
import yaml
from typer.testing import CliRunner

from adlab.cli.main import EXIT_ERROR, EXIT_FAILED, app
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import (
    CapacityError,
    CatalogError,
    DeploymentError,
    DestructionError,
    ProviderError,
    RunError,
)
from adlab.models import Mode, Placement, ScenarioManifest
from adlab.preflight import Verdict
from adlab.service import DeployedRun, DeploymentRequest, DestroyedRun
from adlab.validation.gates import Gate, GateResult
from tests.helpers import flat

runner = CliRunner()


def test_version_prints_the_package_version():
    result = runner.invoke(app, ["version"])

    assert result.exit_code == 0
    assert "adlab" in result.output


def test_catalog_filters_by_level():
    result = runner.invoke(app, ["catalog", "--level", "advanced"])

    assert result.exit_code == 0
    assert "8 families" in result.output
    assert "AD-17" in result.output
    assert "AD-01" not in result.output


def test_catalog_error_exits_with_error_code(monkeypatch):
    def broken_catalog(*_args, **_kwargs):
        raise CatalogError("catalog is broken")

    monkeypatch.setattr("adlab.service.list_families", broken_catalog)

    result = runner.invoke(app, ["catalog"])

    assert result.exit_code == EXIT_ERROR
    assert "catalog is broken" in result.output


def test_doctor_exits_zero_when_ready():
    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == 0
    assert "PASS" in result.output


def test_doctor_exits_one_when_not_ready(monkeypatch):
    monkeypatch.setattr("adlab.service.environment_ready", lambda _checks: False)

    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == EXIT_FAILED


def test_validate_passes_on_repository_scenarios():
    result = runner.invoke(app, ["validate"])

    assert result.exit_code == 0
    assert "scenario files valid" in result.output


def test_validate_reports_errors_verbatim_and_exits_one(write_manifest, valid_manifest):
    valid_manifest["policy"]["egress"] = "allow"

    result = runner.invoke(app, ["validate", str(write_manifest(valid_manifest))])

    assert result.exit_code == EXIT_FAILED
    # Brackets must survive: Rich would otherwise read "[policy]" as markup and drop it.
    assert "model[policy]" in flat(result.output)
    assert "egress must be 'deny'" in flat(result.output)


def test_validate_empty_directory_finds_nothing(tmp_path):
    result = runner.invoke(app, ["validate", str(tmp_path)])

    assert result.exit_code == 0
    assert "no manifests found" in result.output


@pytest.fixture
def deploy_run(tmp_path, monkeypatch, valid_manifest):
    """Register a run that reached PROVISIONING, in a registry the CLI reads."""
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path))

    def _deploy(mode="guided"):
        manifest = ScenarioManifest.model_validate({**valid_manifest, "mode": mode})
        with RunRegistry(tmp_path).writing() as writer:
            writer.create("run-0001", manifest)
            writer.transition("run-0001", RunState.PROVISIONING)

    return _deploy


@pytest.mark.parametrize("args", [["status"], ["status", "run-0001"]])
def test_status_shows_the_run_and_its_phases(deploy_run, args):
    deploy_run()

    result = runner.invoke(app, args)

    assert result.exit_code == 0
    assert "run-0001" in result.output
    assert "AD-01" in result.output
    assert "PLANNED" in result.output
    assert "PROVISIONING" in result.output


GATES = """{
  "schema_version": 1, "run_id": "run-0001", "judged_at": "2026-12-27T03:00:00Z",
  "results": [
    {"gate": "G1", "id": "vms", "verdict": "PASS", "evidence": "3 VMs, all running"},
    {"gate": "G3", "id": "dns", "verdict": "UNKNOWN", "evidence": "ws01 did not [answer]"}
  ]
}"""


def test_status_shows_each_gates_result(deploy_run, tmp_path):
    deploy_run()
    (tmp_path / "run-0001/gates.json").write_text(GATES, encoding="utf-8")

    output = flat(runner.invoke(app, ["status"]).output)

    assert "G1 │ vms │ PASS │ 3 VMs, all running" in output
    assert "G3 │ dns │ UNKNOWN │ ws01 did not [answer]" in output


def test_status_shows_only_the_verdicts_when_the_mode_hides_the_family(deploy_run, tmp_path):
    deploy_run("blind")
    (tmp_path / "run-0001/gates.json").write_text(GATES, encoding="utf-8")

    output = flat(runner.invoke(app, ["status"]).output)

    assert "UNKNOWN" in output
    assert "ws01" not in output


def test_status_says_that_no_gate_has_a_result(deploy_run):
    deploy_run()

    result = runner.invoke(app, ["status"])

    assert "Gates: no result recorded" in flat(result.output)


@pytest.mark.parametrize("mode", ["guided", "blind"])
def test_status_never_shows_the_seed(deploy_run, mode):
    deploy_run(mode)

    result = runner.invoke(app, ["status"])

    assert "82914" not in result.output


@pytest.mark.parametrize("mode", ["blind", "exam"])
def test_status_hides_the_family_when_the_mode_does(deploy_run, mode):
    deploy_run(mode)

    result = runner.invoke(app, ["status"])

    assert result.exit_code == 0
    assert "AD-01" not in result.output
    assert f"hidden in {mode} mode" in flat(result.output)


def test_status_without_an_active_run_exits_cleanly(tmp_path, monkeypatch):
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path))

    result = runner.invoke(app, ["status"])

    assert result.exit_code == 0
    assert "no active run" in result.output


def test_status_of_an_unknown_run_exits_with_error_code(tmp_path, monkeypatch):
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path))

    result = runner.invoke(app, ["status", "absent-run"])

    assert result.exit_code == EXIT_ERROR
    assert "no run 'absent-run'" in flat(result.output)


@pytest.fixture
def installation(tmp_path, monkeypatch, valid_installation):
    """Point adlab at an installation file and an empty runs directory; rewrite it on demand."""
    path = tmp_path / "installation.yaml"
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(path))
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path / "runs"))

    def _write():
        path.write_text(yaml.safe_dump(valid_installation), encoding="utf-8")

    _write()
    return _write


@pytest.mark.usefixtures("installation")
def test_plan_shows_the_run_and_what_it_needs():
    result = runner.invoke(app, ["plan", "AD-01", "--placement", "single"])

    assert result.exit_code == 0
    text = flat(result.output)
    for expected in (
        "lab-local-01-0001",
        "AD-01, revision 1",
        "polaris.test",
        "LAB-IDENTITY (VLAN 30)",
        "ws2022-core (9001)",
        "8.5 of 10.1 GB available on pve01",
        "174 GB",
        "about 31 min",
    ):
        assert expected in text


@pytest.mark.usefixtures("installation")
def test_plan_fits_each_vm_on_one_line():
    result = runner.invoke(app, ["plan", "AD-01"])

    rows = [line for line in result.output.splitlines() if "LAB-" in line and "VLAN" not in line]
    cells = [[cell.strip() for cell in re.split("[│┃]", row)[1:-1]] for row in rows]
    assert [(c[0], c[1], c[2], *c[4:]) for c in cells] == [
        ("dc01", "dc", "LAB-IDENTITY", "2", "2 GB", "50 GB"),
        ("app01", "app", "LAB-SERVER", "2", "2.5 GB", "60 GB"),
        ("ws01", "workstation", "LAB-CLIENT", "2", "4 GB", "64 GB"),
    ]
    assert [c[3].rsplit(".", 1)[0] for c in cells] == ["10.29.30", "10.29.20", "10.29.10"]


@pytest.mark.usefixtures("installation")
def test_plan_never_shows_the_seed():
    result = runner.invoke(app, ["plan", "AD-01"])

    assert "82914" not in result.output


@pytest.mark.usefixtures("installation")
def test_plan_writes_the_run_files(tmp_path):
    out = tmp_path / "out"
    out.mkdir()

    result = runner.invoke(app, ["plan", "AD-01", "--out", str(out)])

    assert result.exit_code == 0
    assert sorted(path.name for path in out.iterdir()) == ["inventory.yml", "run.auto.tfvars.json"]


@pytest.mark.usefixtures("installation")
def test_plan_into_a_missing_directory_exits_with_error_code(tmp_path):
    result = runner.invoke(app, ["plan", "AD-01", "--out", str(tmp_path / "absent")])

    assert result.exit_code == EXIT_ERROR
    assert "is not a directory" in flat(result.output)


def test_plan_that_does_not_fit_exits_one_and_says_what_is_missing(
    installation, valid_installation
):
    valid_installation["resources"]["nodes"][0]["ram_gb"] = 12
    installation()

    result = runner.invoke(app, ["plan", "AD-01"])

    assert result.exit_code == EXIT_FAILED
    assert "MiB short" in flat(result.output)


@pytest.mark.usefixtures("installation")
@pytest.mark.parametrize("args", [["AD-99"], ["AD-02"], ["AD-01", "--placement", "distributed"]])
def test_plan_that_cannot_be_made_exits_with_error_code(args):
    result = runner.invoke(app, ["plan", *args])

    assert result.exit_code == EXIT_ERROR
    assert "error:" in result.output


@pytest.mark.parametrize(
    "args",
    [
        ["init"],
        ["next"],
        ["finish", "run-1"],
        ["report", "run-1"],
        ["retest", "run-1"],
        ["review", "run-1"],
        ["assistant", "setup"],
        ["assistant", "status"],
        ["assistant", "disable"],
    ],
)
def test_stub_commands_exit_cleanly(args):
    result = runner.invoke(app, args)

    assert result.exit_code == 0
    assert "Not implemented yet" in result.output


# ── deploy ──────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def deployments(monkeypatch, tmp_path):
    """Replace the use cases that change a run; return the calls they received."""
    calls = []

    def _describe(mode, seed):
        hidden = mode in {Mode.blind, Mode.exam}
        return DeployedRun(
            run_id="lab-local-01-0001",
            mode=mode,
            scenario=None if hidden else "AD-01",
            seed=None if hidden else seed,
            state=RunState.VALIDATING,
            logs_dir=tmp_path / "logs",
            gates=(GateResult(gate=Gate.G1, id="vms", verdict=Verdict.PASS, evidence="3 VMs"),),
        )

    def _deploy(request, on_step=None):
        calls.append(request)
        on_step("lab-local-01-0001", "provisioning")
        on_step("lab-local-01-0001", "common")
        return _describe(
            request.mode or Mode.guided, 82914 if request.seed is None else request.seed
        )

    def _resume(run_id, on_step=None):
        calls.append(run_id)
        on_step(run_id, "ad_ds")
        return _describe(Mode.guided, 82914)

    def _destroy(run_id, on_step=None):
        calls.append(("destroy", run_id))
        on_step(run_id, "destruction")
        return DestroyedRun(run_id, unseen_disks=())

    def _reset(run_id, on_step=None):
        calls.append(("reset", run_id))
        on_step(run_id, "destruction")
        return _describe(Mode.guided, 82914)

    monkeypatch.setattr("adlab.service.deploy_run", _deploy)
    monkeypatch.setattr("adlab.service.resume_run", _resume)
    monkeypatch.setattr("adlab.service.destroy_run", _destroy)
    monkeypatch.setattr("adlab.service.reset_run", _reset)
    return calls


def test_deploy_leaves_every_choice_to_the_scenario_by_default(deployments):
    result = runner.invoke(app, ["deploy", "AD-01"])

    assert result.exit_code == 0
    assert deployments == [DeploymentRequest("AD-01")]


def test_deploy_passes_every_choice_on(deployments):
    options = ["--revision", "1", "--mode", "blind", "--seed", "7"]
    options += ["--placement", "distributed", "--variant", "default"]

    result = runner.invoke(app, ["deploy", "AD-01", *options])

    assert result.exit_code == 0
    assert deployments == [
        DeploymentRequest(
            scenario="AD-01",
            revision=1,
            seed=7,
            mode=Mode.blind,
            placement=Placement.distributed,
            variant="default",
        )
    ]


@pytest.mark.usefixtures("deployments")
def test_deploy_shows_its_progress_and_where_it_stopped():
    output = flat(runner.invoke(app, ["deploy", "AD-01"]).output)

    assert "lab-local-01-0001" in output
    assert output.index("provisioning") < output.index("common") < output.index("VALIDATING")
    assert "Seed: 82914" in output
    assert "G1 │ vms │ PASS │ 3 VMs" in output
    assert "access stays closed" in output


@pytest.mark.usefixtures("deployments")
@pytest.mark.parametrize("mode", ["blind", "exam"])
def test_deploy_never_shows_the_seed_in_the_modes_that_hide_it(mode):
    output = runner.invoke(app, ["deploy", "AD-01", "--mode", mode, "--seed", "7134"]).output

    assert "7134" not in output
    assert "Seed" not in output


def test_deploy_resumes_a_run(deployments):
    result = runner.invoke(app, ["deploy", "--resume", "lab-local-01-0001"])

    assert result.exit_code == 0
    assert deployments == ["lab-local-01-0001"]


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["AD-01", "--resume", "lab-local-01-0001"],
        ["--resume", "lab-local-01-0001", "--seed", "0"],
        ["--resume", "lab-local-01-0001", "--variant", "default"],
    ],
)
def test_deploy_takes_a_scenario_or_a_run_but_not_both(deployments, args):
    result = runner.invoke(app, ["deploy", *args])

    assert result.exit_code == EXIT_ERROR
    assert "--resume" in result.output
    assert deployments == []


def test_destroy_names_the_run_it_destroyed(deployments):
    result = runner.invoke(app, ["destroy", "lab-local-01-0001"])

    assert result.exit_code == 0
    assert deployments == [("destroy", "lab-local-01-0001")]
    assert "lab-local-01-0001: destruction" in result.output
    assert "nothing of it is left" in flat(result.output)


def test_destroy_says_what_it_could_not_check(monkeypatch):
    result = DestroyedRun("lab-local-01-0001", unseen_disks=("qemu/1001", "qemu/1002"))
    monkeypatch.setattr("adlab.service.destroy_run", lambda *_args, **_kwargs: result)

    output = flat(runner.invoke(app, ["destroy", "lab-local-01-0001"]).output)

    assert "nothing of it is left" not in output
    assert "disks of qemu/1001, qemu/1002" in output


def test_reset_shows_the_run_that_replaces_the_old_one(deployments):
    result = runner.invoke(app, ["reset", "lab-local-01-0001"])

    assert result.exit_code == 0
    assert deployments == [("reset", "lab-local-01-0001")]
    assert "VALIDATING" in result.output


@pytest.mark.parametrize("args", [["deploy", "AD-01"], ["destroy", "run-1"], ["reset", "run-1"]])
@pytest.mark.parametrize(
    ("error", "code"),
    [
        (DeploymentError("common: refused"), EXIT_FAILED),
        (DestructionError("left behind"), EXIT_FAILED),
        (CapacityError("2 GB missing"), EXIT_FAILED),
        (CatalogError("no scenario"), EXIT_ERROR),
        (RunError("no run"), EXIT_ERROR),
    ],
)
def test_failed_operation_is_told_from_a_refused_request(monkeypatch, args, error, code):
    def _raise(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(f"adlab.service.{args[0]}_run", _raise)

    result = runner.invoke(app, args)

    assert result.exit_code == code
    assert str(error) in result.output


@pytest.mark.parametrize("args", [["deploy", "AD-01"], ["destroy", "run-1"], ["reset", "run-1"]])
@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGHUP])
def test_closed_session_stops_an_operation_like_ctrl_c(monkeypatch, args, number):
    # The engine then stops Terraform or Ansible and marks the run FAILED.
    seen = []

    def _killed(*_args, **_kwargs):
        try:
            os.kill(os.getpid(), number)
            time.sleep(5)
        except KeyboardInterrupt:
            seen.append(number)
        raise DeploymentError("interrupted")

    monkeypatch.setattr(f"adlab.service.{args[0]}_run", _killed)
    before = signal.getsignal(number)

    runner.invoke(app, args)

    assert seen == [number]
    assert signal.getsignal(number) is before


@pytest.mark.parametrize("command", [["deploy", "AD-01"], ["destroy", "lab-local-01-0001"]])
def test_operator_reads_what_a_failure_left_open(monkeypatch, command):
    def _fail(*_args, **_options):
        error = DeploymentError("common: role failed")
        error.add_note("ADMIN_PATH may be open: no answer")
        raise error

    monkeypatch.setattr(f"adlab.service.{command[0]}_run", _fail)

    result = runner.invoke(app, command)

    assert result.exit_code == EXIT_FAILED
    assert "ADMIN_PATH may be open: no answer" in flat(result.output)


# ── vpn ─────────────────────────────────────────────────────────────────────────────────


def test_vpn_export_prints_a_configuration_ready_to_save(monkeypatch):
    """Nothing but the file itself, whatever the terminal: it is piped to a file."""
    config = f"# Save as a file\n[Interface]\nAllowedIPs = {'10.29.10.0/24, ' * 9}\n"
    monkeypatch.setattr(
        "adlab.service.export_access",
        lambda run_id, key: config if (run_id, key) == ("run-1", "a-public-key") else "",
    )

    result = runner.invoke(app, ["vpn", "export", "run-1", "--public-key", "a-public-key"])

    assert result.exit_code == 0
    assert result.output == config


def test_vpn_export_needs_the_students_key():
    assert runner.invoke(app, ["vpn", "export", "run-1"]).exit_code == EXIT_ERROR


def test_vpn_revoke_says_the_student_is_out(monkeypatch):
    revoked = []
    monkeypatch.setattr("adlab.service.revoke_access", revoked.append)

    result = runner.invoke(app, ["vpn", "revoke", "run-1"])

    assert result.exit_code == 0
    assert revoked == ["run-1"]
    assert "run-1: access revoked" in result.output


@pytest.mark.parametrize(
    ("use_case", "command"),
    [
        ("export_access", ["export", "run-1", "--public-key", "x"]),
        ("revoke_access", ["revoke", "run-1"]),
    ],
)
def test_vpn_change_that_failed_exits_with_error_code(monkeypatch, use_case, command):
    def _refuse(*_args):
        msg = "RUN_ALLOWED is still open on the gateway"
        raise ProviderError(msg)

    monkeypatch.setattr(f"adlab.service.{use_case}", _refuse)

    result = runner.invoke(app, ["vpn", *command])

    assert result.exit_code == EXIT_ERROR
    assert "still open" in flat(result.output)
