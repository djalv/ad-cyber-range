"""Command-line interface: rendering, exit codes and the stub contract."""

import json
import os
import re
import signal
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from adlab.cli.main import EXIT_ERROR, EXIT_FAILED, app
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import (
    CapacityError,
    CatalogError,
    ContainmentError,
    DeploymentError,
    DestructionError,
    ProviderError,
    ReportError,
    RunError,
)
from adlab.models import Mode, Placement, ScenarioManifest
from adlab.preflight import Check, Verdict
from adlab.scoring.facts import Fact
from adlab.service import (
    DeployedRun,
    DeploymentRequest,
    DestroyedRun,
    Fit,
    Handover,
    StudentAccess,
    StudentAccount,
    find_run_status,
)
from adlab.service.remediation import Remediation
from adlab.service.reports import FactSheet, Retest
from adlab.validation.gates import Gate, GateResult
from tests.fakes import SEED
from tests.helpers import flat

runner = CliRunner()
NOON = datetime(2026, 12, 27, 12, tzinfo=UTC)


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


@pytest.mark.usefixtures("installation")
def test_catalog_says_what_fits_this_installation():
    output = flat(runner.invoke(app, ["catalog"]).output)

    assert re.search(r"AD-01 │.*?│ experimental │ yes", output)
    assert re.search(r"AD-42 │.*?│ planned │ -", output)


def test_catalog_says_why_a_family_does_not_fit(installation, valid_installation):
    valid_installation["resources"]["nodes"][0]["ram_gb"] = 12
    installation()

    result = runner.invoke(app, ["catalog"])

    output = flat(result.output)
    assert result.exit_code == 0
    assert re.search(r"AD-01 │.*?│ experimental │ no", output)
    assert re.search(r"AD-01: .*MiB short", output)
    assert "AD-42:" not in output  # "not built yet" is what "planned" says already


READY = [Check("catalog", Verdict.PASS, "42 families", code="check.catalog")]
NOT_READY = [
    *READY,
    Check(
        "tunnel",
        Verdict.FAIL,
        "never [answered]",
        fix="see docs/a-guide.md",
        code="check.tunnel",
    ),
]


@pytest.fixture
def doctor_finds(monkeypatch):
    return lambda checks: monkeypatch.setattr("adlab.service.check_environment", lambda: checks)


def test_doctor_exits_zero_when_ready(doctor_finds):
    doctor_finds(READY)

    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == 0
    assert "PASS" in result.output
    assert "ready" in result.output


def test_doctor_exits_one_and_says_where_to_start(doctor_finds):
    doctor_finds(NOT_READY)

    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == EXIT_FAILED
    assert "never [answered]" in result.output
    assert "tunnel: see docs/a-guide.md" in result.output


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
        manifest = ScenarioManifest.model_validate({**valid_manifest, "mode": mode, "seed": SEED})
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

    assert str(SEED) not in result.output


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


# ── status of a run in trouble, or in use ───────────────────────────────────────────────


def test_status_of_a_stopped_run_offers_the_ways_on(deploy_run, tmp_path):
    deploy_run()
    with RunRegistry(tmp_path).writing() as writer:
        writer.transition("run-0001", RunState.FAILED, "ad_ds: dc01 [refused]")

    output = flat(runner.invoke(app, ["status"]).output)

    assert "Stopped: ad_ds: dc01 [refused]" in output
    for command in ("logs run-0001", "deploy --resume run-0001", "destroy run-0001"):
        assert f"adlab {command}" in output


def test_status_of_a_quarantined_run_only_offers_to_destroy_it(deploy_run, tmp_path):
    deploy_run()
    with RunRegistry(tmp_path).writing() as writer:
        writer.transition("run-0001", RunState.QUARANTINED, "containment: G2 management FAIL")

    output = flat(runner.invoke(app, ["status"]).output)

    assert "adlab destroy run-0001" in output
    assert "--resume" not in output


def test_status_of_a_stopped_run_warns_about_logs_that_give_the_family_away(deploy_run, tmp_path):
    deploy_run("blind")
    with RunRegistry(tmp_path).writing() as writer:
        writer.transition("run-0001", RunState.FAILED, "phase 5 of 9: failed")

    assert "adlab logs run-0001 --reveal" in flat(runner.invoke(app, ["status"]).output)


def test_status_of_a_deployment_that_may_be_running_offers_nothing(deploy_run):
    deploy_run()

    output = runner.invoke(app, ["status"]).output

    assert "Stopped" not in output
    assert "adlab destroy" not in output


@pytest.mark.parametrize(
    ("access", "expected"),
    [
        (StudentAccess(is_open=False, opened_at=None, minutes_left=None), "Access: closed"),
        (StudentAccess(is_open=True, opened_at=None, minutes_left=None), "Access: open"),
        (StudentAccess(True, NOON, 95), "Access: open since 12:00 UTC, 1 h 35 min left"),
        (StudentAccess(True, NOON, 0), "Access: open since 12:00 UTC, 0 h 00 min left"),
        (StudentAccess(True, NOON, -62), "the engagement ended 1 h 02 min ago"),
    ],
)
def test_status_shows_the_access_and_the_time_left(deploy_run, monkeypatch, access, expected):
    deploy_run()
    status = replace(find_run_status("run-0001"), access=access)
    monkeypatch.setattr("adlab.service.find_run_status", lambda _run_id: status)

    output = flat(runner.invoke(app, ["status"]).output)

    assert expected in output
    assert ("adlab vpn revoke run-0001" in output) is ("ended" in expected)


# ── logs ────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def logged(deploy_run, tmp_path):
    """A run with the logs of two phases."""

    def _log(mode="guided"):
        deploy_run(mode)
        directory = tmp_path / "run-0001/logs"
        directory.mkdir()
        for age, phase in enumerate(("ad_ds", "common")):
            path = directory / f"{phase}.log"
            path.write_text(f"[{phase}] {'said ' * 40}\n", encoding="utf-8")
            os.utime(path, (NOON.timestamp() - age * 60, NOON.timestamp() - age * 60))

    return _log


def test_logs_lists_the_phases_the_last_one_at_the_end(logged):
    logged()

    result = runner.invoke(app, ["logs", "run-0001"])

    assert result.exit_code == 0
    assert "common │ 2026-12-27 11:59:00 │ │ ad_ds │ 2026-12-27 12:00:00" in flat(result.output)


def test_logs_shows_a_phase_as_it_was_written(logged):
    logged()

    result = runner.invoke(app, ["logs", "run-0001", "ad_ds"])

    assert result.exit_code == 0
    assert result.output == f"[ad_ds] {'said ' * 40}\n"


@pytest.mark.parametrize("state", [RunState.FINISHED, RunState.REMEDIATING])
def test_finish_says_that_nothing_is_open(monkeypatch, state):
    finished = []

    def _finish(run_id):
        finished.append(run_id)
        return state

    monkeypatch.setattr("adlab.cli.main.service.finish_run", _finish)

    result = runner.invoke(app, ["finish", "lab-local-01-0001"])

    assert result.exit_code == 0
    assert finished == ["lab-local-01-0001"]
    assert f"{state.value}, nothing is left open" in result.output


def test_finish_that_is_not_certain_fails(monkeypatch):
    def _finish(_run_id):
        raise ProviderError("RUN_ALLOWED is still open on the gateway")

    monkeypatch.setattr("adlab.cli.main.service.finish_run", _finish)

    result = runner.invoke(app, ["finish", "lab-local-01-0001"])

    assert result.exit_code == 2
    assert "still open" in flat(result.output)


@pytest.fixture
def report(monkeypatch, tmp_path):
    """Hand a report in to an imaginary run; the facts are the ones given."""

    def _report(*facts, options=()):
        now = datetime(2026, 12, 31, 12, tzinfo=UTC)
        sheet = FactSheet(
            run_id="lab-local-01-0001",
            report_sha256="0" * 64,
            collected_at=now,
            opened_at=now,
            closed_at=now,
            minutes_allowed=150,
            facts=facts,
        )

        def _submit(run_id, path, on_step):
            assert (run_id, path.name) == ("lab-local-01-0001", "report.md")
            if on_step is not None:
                on_step(run_id, "report")
            return sheet

        monkeypatch.setattr("adlab.cli.main.service.submit_report", _submit)
        command = ["report", "lab-local-01-0001", str(tmp_path / "report.md"), *options]
        return runner.invoke(app, command)

    return _report


def fact(verdict, evidence):
    return Fact(dimension="validation", id="false_positives", verdict=verdict, evidence=evidence)


def test_report_shows_the_facts_and_that_they_are_no_score(report):
    result = report(fact(Verdict.FAIL, "F-01 is about a [legitimate] object"))

    assert result.exit_code == 0  # the comparison went well, whatever it says
    assert "false positives" in result.output
    assert "[legitimate]" in result.output
    assert "not a score" in flat(result.output)
    assert "UNKNOWN" not in result.output


def test_report_says_what_to_do_about_what_nobody_could_tell(report):
    result = report(fact(Verdict.UNKNOWN, "nobody said"))

    assert "adlab logs lab-local-01-0001 report" in flat(result.output)


def test_report_as_json_is_the_fact_sheet(report):
    result = report(fact(Verdict.PASS, "none"), options=["--json"])

    assert json.loads(result.stdout)["facts"][0]["verdict"] == "PASS"


def test_refused_report_is_an_error(monkeypatch, tmp_path):
    def _refuse(*_args, **_options):
        raise ReportError("Q3 has no answer")

    monkeypatch.setattr("adlab.cli.main.service.submit_report", _refuse)

    result = runner.invoke(app, ["report", "lab-local-01-0001", str(tmp_path / "report.md")])

    assert result.exit_code == EXIT_ERROR
    assert "Q3 has no answer" in result.output


def test_remediate_keeps_the_configuration_apart_from_the_password(monkeypatch):
    account = StudentAccount("adm-assessor", "polaris.test", "Lent-Hunter2")
    closes_at = datetime(2026, 12, 31, 15, tzinfo=UTC)

    def _open(run_id, public_key, on_step):
        assert public_key == "a-key"
        on_step(run_id, "remediation")
        return Remediation("[Interface]\n", account, closes_at)

    monkeypatch.setattr("adlab.cli.main.service.open_remediation", _open)

    result = runner.invoke(app, ["remediate", "lab-local-01-0001", "--public-key", "a-key"])

    assert result.exit_code == 0
    assert result.stdout == "[Interface]\n"
    assert "Lent-Hunter2" in result.stderr
    assert "2026-12-31 15:00 UTC" in flat(result.stderr)
    assert "adlab retest lab-local-01-0001" in flat(result.stderr)


def test_boundary_that_leaks_has_its_own_exit_code(monkeypatch):
    def _leak(*_args, **_options):
        raise ContainmentError("G2 egress FAIL")

    monkeypatch.setattr("adlab.cli.main.service.open_remediation", _leak)

    result = runner.invoke(app, ["remediate", "lab-local-01-0001", "--public-key", "a-key"])

    assert result.exit_code == EXIT_FAILED
    assert "G2 egress FAIL" in result.output


@pytest.fixture
def retest(monkeypatch):
    """Check the fix of an imaginary run; the verdict of its services is the one given."""

    def _retest(verdict, *options, is_account_deleted=True):
        now = datetime(2026, 12, 31, 12, tzinfo=UTC)
        works = Fact(dimension="retest", id="services", verdict=verdict, evidence="HTTP 503")
        result = Retest(
            opened_at=now, retested_at=now, is_account_deleted=is_account_deleted, facts=(works,)
        )

        def _run(run_id, on_step):
            if on_step is not None:
                on_step(run_id, "retest")
            return result

        monkeypatch.setattr("adlab.cli.main.service.retest_run", _run)
        return runner.invoke(app, ["retest", "lab-local-01-0001", *options])

    return _retest


def test_retest_says_whether_the_fix_works(retest):
    works, breaks = retest(Verdict.PASS), retest(Verdict.FAIL)

    assert works.exit_code == breaks.exit_code == 0  # the check itself went well
    assert "The fix works" in flat(works.output)
    assert "not confirmed" in flat(breaks.output)
    assert "HTTP 503" in breaks.output
    assert "adlab destroy lab-local-01-0001" in flat(works.output)


def test_retest_says_that_the_account_is_still_there(retest):
    result = retest(Verdict.PASS, is_account_deleted=False)

    assert "adlab logs lab-local-01-0001 retest" in flat(result.output)


def test_retest_as_json_holds_its_facts(retest):
    result = retest(Verdict.PASS, "--json")

    assert json.loads(result.stdout)["facts"][0]["id"] == "services"


def test_logs_of_a_hidden_family_need_an_explicit_choice(logged):
    logged("exam")

    refused = runner.invoke(app, ["logs", "run-0001"])
    shown = runner.invoke(app, ["logs", "run-0001", "--reveal"])

    assert refused.exit_code == EXIT_ERROR
    assert "ad_ds" not in refused.output
    assert "ad_ds" in shown.output


def test_run_without_logs_says_so(deploy_run):
    deploy_run()

    assert "no logs yet" in runner.invoke(app, ["logs", "run-0001"]).output


# ── output for scripts ──────────────────────────────────────────────────────────────────


def read_json(*args, code=0):
    result = runner.invoke(app, [*args, "--json"])
    assert result.exit_code == code, result.output
    return json.loads(result.stdout)


def test_version_as_json():
    assert list(read_json("version")) == ["version"]


@pytest.mark.usefixtures("installation")
def test_catalog_as_json():
    families = {family["id"]: family for family in read_json("catalog")["families"]}

    assert len(families) == 42
    assert families["AD-01"] == {
        "id": "AD-01",
        "codename": "Cerberus",
        "level": "fundamental",
        "vms": 3,
        "theme": "Service accounts & Kerberoasting",
        "status": "experimental",
        "fits": True,
        "note": "",
    }
    assert families["AD-42"]["fits"] is None


def test_doctor_as_json(doctor_finds):
    doctor_finds(READY)
    ready = read_json("doctor")
    doctor_finds(NOT_READY)
    not_ready = read_json("doctor", code=EXIT_FAILED)

    assert ready == {
        "ready": True,
        "checks": [
            {
                "name": "catalog",
                "verdict": "PASS",
                "detail": "42 families",
                "mandatory": True,
                "fix": "",
                "code": "check.catalog",
                "subject": "",
            }
        ],
    }
    assert not_ready["ready"] is False


def test_validate_as_json(write_manifest, valid_manifest):
    valid = read_json("validate", str(write_manifest(valid_manifest)))
    valid_manifest["policy"]["egress"] = "allow"
    invalid = read_json("validate", str(write_manifest(valid_manifest)), code=EXIT_FAILED)

    assert (valid["valid"], valid["files"][0]["errors"]) == (True, [])
    assert invalid["valid"] is False
    assert any("egress must be 'deny'" in error for error in invalid["files"][0]["errors"])
    assert invalid["files"][0]["path"].endswith("manifest.yaml")


def test_validate_as_json_of_nothing_is_valid(tmp_path):
    assert read_json("validate", str(tmp_path)) == {"valid": True, "files": []}


@pytest.mark.usefixtures("installation")
def test_plan_as_json():
    plan = read_json("plan", "AD-01")

    assert "82914" not in json.dumps(plan)
    assert plan.pop("room")["fits"] is None  # there is no host to ask here
    vms = {vm.pop("name"): vm for vm in plan.pop("vms")}
    assert vms["dc01"].pop("address").startswith("10.29.30.")
    assert vms["dc01"] == {
        "role": "dc",
        "segment": "LAB-IDENTITY",
        "vlan": 30,
        "image": "ws2022-core",
        "cores": 2,
        "memory_mb": 2048,
        "disk_gb": 50,
    }
    assert plan == {
        "run_id": "lab-local-01-0001",
        "scenario": "AD-01",
        "revision": 1,
        "domain": "polaris.test",
        "minutes": 35,
        "memory": [{"node": "pve01", "needed_mb": 8704, "available_mb": 10393}],
    }


def test_status_as_json(deploy_run, tmp_path):
    deploy_run()
    (tmp_path / "run-0001/gates.json").write_text(GATES, encoding="utf-8")

    status = read_json("status")

    assert [entry["state"] for entry in status.pop("history")] == ["PLANNED", "PROVISIONING"]
    assert status.pop("gates")[1] == {
        "gate": "G3",
        "id": "dns",
        "verdict": "UNKNOWN",
        "evidence": "ws01 did not [answer]",
    }
    assert status == {
        "run_id": "run-0001",
        "mode": "guided",
        "scenario": "AD-01",
        "state": "PROVISIONING",
        "access": {"is_open": False, "opened_at": None, "minutes_left": None},
        "failure": "",
        "resumable": True,
        "steps": [],
        "images": {},
        "tools": {},
        "used_resources": [],
        "report_due_at": None,
    }


@pytest.mark.parametrize("mode", ["blind", "exam"])
def test_status_as_json_hides_what_the_mode_hides(deploy_run, tmp_path, mode):
    deploy_run(mode)
    (tmp_path / "run-0001/gates.json").write_text(GATES, encoding="utf-8")

    status = read_json("status")

    assert status["scenario"] is None
    text = json.dumps(status)
    assert not any(private in text for private in ("AD-01", str(SEED), "ws01"))


def test_status_as_json_without_an_active_run_is_null(tmp_path, monkeypatch):
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path))

    assert read_json("status") is None


def test_logs_as_json(logged):
    logged()

    assert read_json("logs", "run-0001") == {
        "run_id": "run-0001",
        "logs": [
            {"phase": "common", "updated_at": "2026-12-27T11:59:00Z"},
            {"phase": "ad_ds", "updated_at": "2026-12-27T12:00:00Z"},
        ],
    }
    assert read_json("logs", "run-0001", "ad_ds") == {
        "run_id": "run-0001",
        "phase": "ad_ds",
        "text": f"[ad_ds] {'said ' * 40}\n",
    }


@pytest.mark.parametrize(
    "args", [["status", "absent-run", "--json"], ["vpn", "export", "run-1", "--public-key", "x"]]
)
def test_errors_never_mix_with_what_a_script_reads(tmp_path, monkeypatch, args):
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path))

    result = runner.invoke(app, args)

    assert result.exit_code == EXIT_ERROR
    assert result.stdout == ""
    assert "error:" in result.stderr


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
        "about 35 min",
    ):
        assert expected in text


@pytest.mark.usefixtures("installation")
def test_plan_says_when_the_host_was_not_asked():
    result = runner.invoke(app, ["plan", "AD-01"])

    assert "Room now: unknown: PROXMOX_VE_ENDPOINT is not set" in flat(result.output)


@pytest.mark.usefixtures("installation")
@pytest.mark.parametrize("options", [[], ["--json"]])
def test_plan_without_room_now_exits_one(monkeypatch, options):
    full = Fit(fits=False, note="pve01: not enough [memory] now")
    monkeypatch.setattr("adlab.service.check_room", lambda _run: full)

    result = runner.invoke(app, ["plan", "AD-01", *options])

    assert result.exit_code == EXIT_FAILED
    assert "not enough [memory] now" in flat(result.output)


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
@pytest.mark.parametrize("args", [["AD-99"], ["AD-42"], ["AD-01", "--placement", "distributed"]])
def test_plan_that_cannot_be_made_exits_with_error_code(args):
    result = runner.invoke(app, ["plan", *args])

    assert result.exit_code == EXIT_ERROR
    assert "error:" in result.output


@pytest.mark.parametrize(
    "args",
    [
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
            state=RunState.READY,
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

    def _next(mode, variant, destroy, on_step=None):
        calls.append(("next", mode, variant, destroy))
        on_step("lab-local-01-0002", "provisioning")
        return _describe(mode, 82914)

    monkeypatch.setattr("adlab.service.next_run", _next)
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
def test_deploy_shows_its_progress_and_what_comes_next():
    output = flat(runner.invoke(app, ["deploy", "AD-01"]).output)

    assert "lab-local-01-0001" in output
    assert output.index("provisioning") < output.index("common") < output.index("READY")
    assert "Seed: 82914" in output
    assert "G1 │ vms │ PASS │ 3 VMs" in output
    assert "adlab vpn export lab-local-01-0001" in output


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


def test_next_leaves_the_choice_of_family_to_the_engine(deployments):
    result = runner.invoke(app, ["next"])

    assert result.exit_code == 0
    assert deployments == [("next", Mode.blind, None, None)]
    assert "READY" in result.output


def test_next_passes_every_choice_on(deployments):
    options = ["--mode", "guided", "--variant", "default", "--destroy", "lab-local-01-0001"]

    result = runner.invoke(app, ["next", *options])

    assert result.exit_code == 0
    assert deployments == [("next", Mode.guided, "default", "lab-local-01-0001")]


def test_destroy_names_the_run_it_destroyed(deployments):
    result = runner.invoke(app, ["destroy", "lab-local-01-0001"])

    assert result.exit_code == 0
    assert deployments == [("destroy", "lab-local-01-0001")]
    assert "lab-local-01-0001: destruction" in result.output
    assert "nothing of it is left" in flat(result.output)


def test_destroy_says_which_disks_may_be_left(monkeypatch):
    result = DestroyedRun("lab-local-01-0001", unseen_disks=("qemu/1001", "qemu/1002"))
    monkeypatch.setattr("adlab.service.destroy_run", lambda *_args, **_kwargs: result)

    output = flat(runner.invoke(app, ["destroy", "lab-local-01-0001"]).output)

    assert "nothing of it is left" not in output
    assert "disks of qemu/1001, qemu/1002" in output


def test_reset_shows_the_run_that_replaces_the_old_one(deployments):
    result = runner.invoke(app, ["reset", "lab-local-01-0001"])

    assert result.exit_code == 0
    assert deployments == [("reset", "lab-local-01-0001")]
    assert "READY" in result.output


@pytest.mark.parametrize(
    "args", [["deploy", "AD-01"], ["destroy", "run-1"], ["reset", "run-1"], ["next"]]
)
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


@pytest.mark.parametrize(
    "args", [["deploy", "AD-01"], ["destroy", "run-1"], ["reset", "run-1"], ["next"]]
)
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


def test_vpn_export_keeps_the_file_to_save_apart_from_the_account(monkeypatch):
    """The output is piped to a file: nothing but the configuration, whatever the terminal."""
    config = f"# Save as a file\n[Interface]\nAllowedIPs = {'10.29.10.0/24, ' * 9}\n"
    account = StudentAccount(user="assessor", domain="polaris.test", password="a#fake+Passw0rd")  # noqa: S106
    monkeypatch.setattr(
        "adlab.service.export_access",
        lambda run_id, key: Handover(
            f"{config}# {run_id} {key}\n", account, "# Engagement", Path("runs/run-1/engagement.md")
        ),
    )

    result = runner.invoke(app, ["vpn", "export", "run-1", "--public-key", "a-public-key"])

    assert result.exit_code == 0
    assert result.stdout == f"{config}# run-1 a-public-key\n"
    for text in ("assessor", "polaris.test", "a#fake+Passw0rd", "runs/run-1/engagement.md"):
        assert text in result.stderr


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
