"""What closes a conversation about a run, and the bundle an issue may take along."""

import json
import stat

import pytest
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import app
from adlab.errors import DeploymentError, ProviderError, RunError
from adlab.models import Mode, Retry, Verdict
from adlab.preflight import Check
from adlab.service.requests import DeploymentRequest
from tests.clients import ask
from tests.fakes import SEED, FakeLab

RUN_ID = FakeLab.RUN_ID
HYPERVISOR = "192.168.1.50"
GATES = tuple(f"gate.g{number}" for number in range(6))
runner = CliRunner()


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    """What the checks of the environment found."""
    checks = [Check("catalog", Verdict.PASS, "42 families", code="check.catalog")]
    monkeypatch.setattr("adlab.service.diagnostics.check_environment", lambda: checks)
    return checks


@pytest.fixture
def deploy(lab, backend):
    """Deploy AD-01; with an error, a step stops with it."""

    def _deploy(error=None, step="ad_ds", **choices):
        request = DeploymentRequest("AD-01", seed=SEED, **choices)
        if error is None:
            return service.deploy_run(request, backend)
        lab.errors[step] = [error]
        with pytest.raises(DeploymentError):
            service.deploy_run(request, backend)
        return None

    return _deploy


def steps(summary):
    return [remedy.id for remedy in summary.next_steps]


# ── the summary (spec §14.8) ────────────────────────────────────────────────────────────


@pytest.mark.usefixtures("lab")
def test_without_a_run_the_next_step_is_to_choose_one():
    summary = service.summarize_session()

    assert (summary.run_id, summary.state, summary.operation) == (None, "", None)
    assert steps(summary) == ["deploy-a-family"]


def test_ready_run_says_what_passed_and_who_comes_next(deploy):
    deploy()

    summary = service.summarize_session()

    assert (summary.run_id, summary.profile, summary.mode) == (RUN_ID, "AD-01", Mode.guided)
    assert (summary.state, summary.passed, summary.pending) == ("READY", GATES, ())
    assert steps(summary) == ["let-the-student-in"]
    assert "adlab vpn export" in summary.briefing


def test_failed_run_says_what_is_pending_and_the_ways_out(deploy):
    deploy(ProviderError("the forest did not answer"))

    summary = service.summarize_session(RUN_ID)

    assert summary.operation.retry is Retry.AFTER_APPROVAL
    assert "gate.g4" in summary.pending
    assert not set(summary.passed) & set(summary.pending)
    assert set(summary.passed) | set(summary.pending) == set(GATES)
    assert "resume-the-run" in steps(summary)


def test_quarantined_run_is_kept_closed(lab, deploy):
    lab.open_addresses.add(HYPERVISOR)
    with pytest.raises(DeploymentError):
        deploy()

    summary = service.summarize_session(RUN_ID)

    assert (summary.state, summary.operation.retry) == ("QUARANTINED", Retry.NEVER)
    assert "gate.g2" in summary.pending
    assert steps(summary)[0] == "keep-it-closed"
    assert "resume-the-run" not in steps(summary)


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_hidden_family_is_not_in_the_summary(deploy, mode):
    deploy(mode=mode)

    summary = service.summarize_session()

    assert summary.profile is None
    assert "AD-01" not in summary.model_dump_json()
    assert str(SEED) not in summary.model_dump_json()


def test_run_nobody_can_read_is_said_to_be_so(lab, deploy):
    deploy()
    (lab.root / RUN_ID / "run.json").write_text("{", encoding="utf-8")

    summary = service.summarize_session()

    assert summary.state == ""
    assert summary.pending == ("error.run",)
    assert summary.next_steps


def test_client_gets_the_same_summary(deploy):
    deploy()

    (answer,) = ask(("get_summary", {}))

    expected = service.summarize_session().model_dump(mode="json")
    assert json.loads(answer.content[0].text) == expected


# ── the bundle (spec §14.9) ─────────────────────────────────────────────────────────────


def export(path, *options, **invocation):
    return runner.invoke(
        app, ["diagnostics", "export", "--output", str(path), *options], **invocation
    )


def test_bundle_has_versions_codes_phase_profile_and_evidence(deploy, tmp_path):
    deploy(ProviderError("the forest did not answer"))
    path = tmp_path / "bundle.json"

    result = export(path, input="y\n")

    assert result.exit_code == 0, result.output
    bundle = json.loads(path.read_text(encoding="utf-8"))
    assert {"adlab", "python"} <= set(bundle["versions"])
    assert bundle["profile"] == "AD-01"
    operation = bundle["operation"]
    assert (operation["phase"], operation["error"]) == ("ad_ds", "error.provider")
    assert "the forest did not answer" in [one["evidence"] for one in bundle["diagnostics"]]
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_every_line_is_shown_before_it_is_written(deploy, tmp_path):
    deploy()
    path = tmp_path / "bundle.json"

    result = export(path, input="y\n")

    assert path.read_text(encoding="utf-8").strip() in result.output
    assert "nothing was sent" in " ".join(result.output.split())


@pytest.mark.usefixtures("lab")
@pytest.mark.parametrize("answer", ["n\n", "\n", ""])
def test_without_a_yes_nothing_is_written(tmp_path, answer):
    path = tmp_path / "bundle.json"

    result = export(path, input=answer)

    assert result.exit_code == 1
    assert not path.exists()


@pytest.mark.usefixtures("lab")
def test_file_that_exists_is_never_replaced(tmp_path):
    path = tmp_path / "bundle.json"
    path.write_text("mine", encoding="utf-8")

    result = export(path, "--yes")

    assert result.exit_code == 2
    assert path.read_text(encoding="utf-8") == "mine"


def test_no_planted_secret_is_in_the_bundle(lab, deploy, environment, tmp_path):
    # Put together here, so that no scanner takes them for real ones.
    ticket, digest = "$krb5" + "tgs$23$*svc$LAB$" + "a" * 64, "aad3b435" * 4 + ":" + "31d6cfe0" * 4
    environment.append(Check("gateway", Verdict.FAIL, f"said {digest}", code="check.gateway-api"))
    deploy(ProviderError(f"password=Winter2027! {ticket} at 10.29.30.139"))
    path = tmp_path / "bundle.json"

    assert export(path, "--yes").exit_code == 0

    text = path.read_text(encoding="utf-8")
    for planted in ("Winter2027!", ticket, digest, "10.29.30.139", str(lab.root)):
        assert planted not in text


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_hidden_family_is_not_in_the_bundle(deploy, mode):
    deploy(ProviderError("dc01 did not answer"), mode=mode)

    text = service.build_bundle().model_dump_json()

    assert not [word for word in ("AD-01", "ad_ds", "dc01", str(SEED)) if word in text]


@pytest.mark.usefixtures("lab")
def test_text_that_still_looks_like_a_secret_is_not_written(tmp_path):
    bundle = service.build_bundle()
    ticket = "$krb5" + "tgs$23$*svc$LAB$" + "a" * 64
    planted = bundle.model_copy(update={"versions": {"adlab": ticket}})

    with pytest.raises(RunError, match="secret"):
        service.write_bundle(planted, tmp_path / "bundle.json")

    assert not (tmp_path / "bundle.json").exists()
