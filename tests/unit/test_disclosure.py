"""The six training modes: what each one tells, in everything a student or an operator reads."""

import copy
import json
import re
from base64 import b64encode
from datetime import timedelta

import pytest
import yaml
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import EXIT_ERROR, app
from adlab.engine.disclosure import DISCLOSURES, hides_family
from adlab.errors import CompileError, DeploymentError, ReportError, RunError
from adlab.models import Engagement, Mode
from adlab.scoring import CRITERIA, RUBRIC
from adlab.service import DeploymentRequest
from adlab.service.reports import load_sheet
from adlab.settings import REPO_ROOT, SCENARIOS_DIR, runs_dir
from tests.fakes import FakeLab
from tests.reports import VALID_REPORT, write_report

RUN_ID = FakeLab.RUN_ID
KEY = b64encode(b"student-" * 4).decode()
SEED = 82914
OPEN_MODES = [mode for mode, told in DISCLOSURES.items() if not told.waits_for]
FAMILY = ("AD-01", "Cerberus", "Service accounts", "service-account", "scenario_ad01", "SPN")
CONTRACTS = sorted(SCENARIOS_DIR.glob("AD-*/engagement.yaml"))
AFTER = timedelta(minutes=1)

runner = CliRunner()


@pytest.fixture
def lab_of(lab, backend, monkeypatch):
    """Take AD-01 in one mode up to the start of its engagement."""
    for module in ("access", "engagements", "reports", "deployments"):
        monkeypatch.setattr(f"adlab.service.{module}.build_backend", lambda: backend)

    def _deploy(mode, **choices):
        service.deploy_run(DeploymentRequest("AD-01", mode=mode, seed=SEED, **choices), backend)
        return lab

    return _deploy


@pytest.fixture
def hand_in(backend, tmp_path):
    """Hand in a report about the run some time after its engagement ended."""

    def _hand_in(after=AFTER, **changes):
        document = copy.deepcopy(VALID_REPORT) | changes
        path = write_report(tmp_path / "report.md", document)
        ended_at = service.find_run_status(RUN_ID).history[-1].at
        return service.submit_report(RUN_ID, path, backend, now=ended_at + after)

    return _hand_in


def run(*arguments):
    result = runner.invoke(app, arguments, env={"COLUMNS": "200"})
    return result.output


def finish(backend):
    service.export_access(RUN_ID, KEY, backend)
    service.finish_run(RUN_ID, backend)


def read_contract(backend):
    return service.export_access(RUN_ID, KEY, backend).contract


# ── what every command says ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("mode", OPEN_MODES)
def test_no_output_names_what_the_mode_hides(lab_of, tmp_path, mode):
    lab = lab_of(mode)
    path = write_report(tmp_path / "report.md", VALID_REPORT)
    said = [run("vpn", "export", RUN_ID, "--public-key", KEY)]
    said.append((runs_dir() / RUN_ID / "engagement.md").read_text(encoding="utf-8"))
    said += [run("status"), run("status", RUN_ID, "--json"), run("runs"), run("runs", "--json")]
    said += [run("logs", RUN_ID), run("finish", RUN_ID), run("report", RUN_ID, str(path))]
    said += [run("report", RUN_ID, "--export", str(tmp_path / "kept")), run("status")]
    said += [file.read_text(encoding="utf-8") for file in (tmp_path / "kept").iterdir()]

    text = "\n".join(said)

    assert "Traceback" not in text
    assert "UNKNOWN" not in text  # the whole way was walked
    assert ("AD-01" in text) is not hides_family(mode)
    assert re.search(rf"\b{SEED}\b", text) is None  # its digits may appear within a digest
    if hides_family(mode):
        assert [word for word in (*FAMILY, lab.record.variant) if word in text] == []


@pytest.mark.parametrize("mode", [mode for mode in OPEN_MODES if hides_family(mode)])
def test_failure_in_a_hidden_mode_says_neither_the_phase_nor_the_family(lab, backend, mode):
    lab.errors["scenario_ad01"] = [CompileError("AD-01 broke on app01")]

    with pytest.raises(DeploymentError) as stopped:
        service.deploy_run(DeploymentRequest("AD-01", mode=mode), backend)

    text = f"{stopped.value}\n{run('status')}\n{run('status', '--json')}\n{run('logs', RUN_ID)}"
    assert "phase" in text
    assert [word for word in (*FAMILY, "app01") if word in text] == []


@pytest.mark.parametrize("mode", OPEN_MODES)
def test_only_guided_says_what_the_exercise_is_about(lab_of, backend, mode):
    lab_of(mode)

    contract = read_contract(backend)

    assert ("## What it is about" in contract) is (mode is Mode.guided)
    assert ("docs/learn/" in contract) is (mode is Mode.guided)


def test_modes_change_nothing_of_the_lab(lab_of, backend):
    definitions = []
    for mode in OPEN_MODES:
        lab = lab_of(mode, variant="hardened")
        definitions.append(
            [{**vm, "tags": []} for vm in copy.deepcopy(lab.definition["vms"]).values()]
        )
        run_id = lab.definition["run_id"]
        service.destroy_run(run_id, backend)

    assert len(definitions) == len(OPEN_MODES)
    assert all(definition == definitions[0] for definition in definitions)


# ── the contract is the briefing ────────────────────────────────────────────────────────


@pytest.mark.parametrize("mode", OPEN_MODES)
def test_contract_always_says_what_a_student_has_to_know(lab_of, backend, mode):
    lab_of(mode)

    contract = read_contract(backend)

    for title in (
        "What the client wants to know",
        "What you may touch",
        "What you start with",
        "What you may not do",
        "How you may try to log on",
        "When to stop",
        "How you are graded",
        "What is kept",
    ):
        assert f"## {title}\n" in contract
    for dimension, points in RUBRIC.items():
        name = dimension.replace("_", " ").capitalize()
        assert f"| {name} | {points} | {CRITERIA[dimension]} |" in contract


def test_red_team_puts_the_business_and_the_discipline_first(lab_of, backend):
    lab_of(Mode.red_team)

    contract = read_contract(backend)

    assert "looks at these first: Objectives, Operational discipline." in contract
    assert contract.index("| Operational discipline |") < contract.index("| Reconnaissance |")


def test_limits_on_logons_say_nothing_about_a_family():
    contracts = [
        Engagement.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        for path in CONTRACTS
    ]

    assert len({contract.authentication for contract in contracts}) == 1


@pytest.mark.parametrize("path", CONTRACTS, ids=lambda path: path.parent.name)
def test_study_text_a_contract_names_exists(path):
    contract = Engagement.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    texts = [entry.partition(",")[0] for entry in contract.guidance.references]

    files = [text for text in texts if not text.startswith("https://")]
    assert files
    assert all((REPO_ROOT / file).is_file() for file in files)


# ── a mode that is not open ─────────────────────────────────────────────────────────────


def test_no_run_starts_in_a_mode_that_waits_for_something(lab, backend):
    with pytest.raises(CompileError, match=r"purple_team mode is not open yet.*telemetry of AD-30"):
        service.deploy_run(DeploymentRequest("AD-01", mode=Mode.purple_team), backend)
    with pytest.raises(CompileError, match="purple_team mode is not open yet"):
        service.next_run(Mode.purple_team, backend=backend)

    assert lab.calls == []


# ── the report's own deadline ───────────────────────────────────────────────────────────


def test_report_is_due_a_day_after_the_end_in_exam(lab_of, backend, hand_in):
    lab_of(Mode.exam)
    assert "Due **24 hours** after the end" in read_contract(backend)
    service.finish_run(RUN_ID, backend)

    status = service.find_run_status(RUN_ID)

    assert status.report_due_at == status.history[-1].at + timedelta(hours=24)
    assert "Report: due by" in run("status")
    with pytest.raises(ReportError, match=r"was due by .* nothing is extended"):
        hand_in(after=timedelta(hours=24, seconds=1))
    hand_in(after=timedelta(hours=24))
    assert service.find_run_status(RUN_ID).report_due_at is None


def test_first_report_counts_in_exam_and_the_same_one_may_be_asked_about_again(
    lab_of, backend, hand_in
):
    lab_of(Mode.exam)
    finish(backend)
    hand_in()

    with pytest.raises(ReportError, match="first report counts"):
        hand_in(findings=[])
    again = hand_in(after=timedelta(days=3))

    assert again.report_sha256 == load_sheet(runs_dir() / RUN_ID).report_sha256


def test_refused_report_is_not_the_first_one(lab_of, backend, hand_in):
    lab_of(Mode.exam)
    finish(backend)
    with pytest.raises(ReportError, match="Q1 has no answer"):
        hand_in(answers=VALID_REPORT["answers"][1:])

    assert hand_in().facts


@pytest.mark.parametrize("mode", [mode for mode in OPEN_MODES if mode is not Mode.exam])
def test_other_modes_take_the_last_report_whenever_it_comes(lab_of, backend, hand_in, mode):
    lab_of(mode)
    finish(backend)
    assert service.find_run_status(RUN_ID).report_due_at is None
    first = hand_in()

    last = hand_in(after=timedelta(days=9), findings=[])

    assert last.report_sha256 != first.report_sha256


# ── what outlives the run ───────────────────────────────────────────────────────────────


@pytest.fixture
def reported(lab_of, backend, hand_in):
    lab = lab_of(Mode.guided)
    finish(backend)
    hand_in()
    return lab


def test_export_has_what_the_contract_allows_and_nothing_else(reported, backend, tmp_path):
    service.destroy_run(RUN_ID, backend)

    done = service.export_evidence(RUN_ID, tmp_path / "kept")

    names = {path.name for path in done.directory.iterdir()}
    assert names == {"engagement.md", "report.md", "facts.json", "export.json"}
    manifest = json.loads((done.directory / "export.json").read_text(encoding="utf-8"))
    assert set(manifest["files"]) == names - {"export.json"}
    contract = (done.directory / "engagement.md").read_text(encoding="utf-8")
    assert f"until **{manifest['retained_until']}**" in contract
    assert (done.directory.stat().st_mode & 0o777) == 0o700
    assert reported.state.value == "DESTROYED"


@pytest.mark.usefixtures("reported")
def test_export_refuses_a_report_that_is_not_the_one_it_checked(tmp_path):
    path = runs_dir() / RUN_ID / "report.md"
    path.write_text(path.read_text(encoding="utf-8") + "One more line.\n", encoding="utf-8")

    with pytest.raises(ReportError, match="is not the report that was accepted"):
        service.export_evidence(RUN_ID, tmp_path / "kept")

    assert not (tmp_path / "kept").exists()


@pytest.mark.usefixtures("reported")
def test_export_refuses_what_looks_like_a_secret(tmp_path):
    path = runs_dir() / RUN_ID / "engagement.md"
    path.write_text(f"{path.read_text(encoding='utf-8')}{'0a' * 16}\n", encoding="utf-8")

    with pytest.raises(ReportError, match=r"engagement.md, line \d+ looks like") as refused:
        service.export_evidence(RUN_ID, tmp_path / "kept")

    assert "0a0a" not in str(refused.value)
    assert not (tmp_path / "kept").exists()


@pytest.mark.usefixtures("reported")
def test_export_overwrites_nothing(tmp_path):
    with pytest.raises(RunError, match="does not exist yet"):
        service.export_evidence(RUN_ID, tmp_path)


def test_there_is_nothing_to_export_without_a_report(lab_of, backend, tmp_path):
    lab_of(Mode.guided)
    finish(backend)

    with pytest.raises(RunError, match="has no report yet"):
        service.export_evidence(RUN_ID, tmp_path / "kept")


@pytest.mark.parametrize("arguments", [[], ["report.md", "--export", "kept"]])
def test_report_takes_a_file_or_exports_and_never_both(arguments):
    result = runner.invoke(app, ["report", RUN_ID, *arguments])

    assert result.exit_code == EXIT_ERROR
    assert "either the report or --export" in result.output
