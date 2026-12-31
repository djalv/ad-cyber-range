"""Handing a report in: what is refused, what the lab is asked, and the facts that stay."""

import copy
import json
import time
from base64 import b64encode

import pytest
import yaml

from adlab import service
from adlab.engine.states import RunState
from adlab.errors import ProviderError, ReportError, RunError
from adlab.models import Mode
from adlab.service import DeploymentRequest
from adlab.settings import REPO_ROOT, runs_dir
from tests.fakes import FakeLab
from tests.reports import BODY, VALID_REPORT, write_report

RUN_ID = FakeLab.RUN_ID
KEY = b64encode(b"student-" * 4).decode()
TEMPLATE = REPO_ROOT / "docs/templates/report.md"


@pytest.fixture
def finish(lab, backend):
    """Take AD-01 to the end of its engagement; the calls start again from none."""

    def _finish(mode=Mode.guided):
        service.deploy_run(DeploymentRequest("AD-01", mode=mode, variant="default"), backend)
        service.export_access(RUN_ID, KEY, backend)
        service.finish_run(RUN_ID, backend)
        lab.calls.clear()
        return lab

    return _finish


@pytest.fixture
def document(lab):
    """A report that cites the document of the run's own app01, once the run exists."""

    def _document():
        found = copy.deepcopy(VALID_REPORT)
        secrets = lab.read_confidential("secrets/target-artifact.yml").replace("!unsafe ", "")
        identifiers = yaml.safe_load(secrets)["target_artifact_ids"]
        found["answers"][1]["documents"] = [identifiers["app01"]]
        return found

    return _document


@pytest.fixture
def submit(backend, tmp_path):
    def _submit(document, body=BODY):
        path = write_report(tmp_path / "report.md", document, body)
        return service.submit_report(RUN_ID, path, backend)

    return _submit


def read_facts():
    return json.loads((runs_dir() / RUN_ID / "facts.json").read_text(encoding="utf-8"))


def verdicts(sheet):
    return {fact.id: fact.verdict.value for fact in sheet.facts}


# ── the facts ───────────────────────────────────────────────────────────────────────────


def test_facts_of_a_report_are_written_down_without_a_secret(finish, document, submit):
    lab = finish()

    sheet = submit(document())

    assert set(verdicts(sheet).values()) == {"PASS"}
    written = read_facts()
    assert written["run_id"] == RUN_ID
    assert [fact["id"] for fact in written["facts"]] == list(verdicts(sheet))
    text = json.dumps(written)
    assert document()["answers"][1]["documents"][0] not in text
    for name in ("admin-passwords", "identity-passwords"):
        passwords = lab.read_confidential(f"secrets/{name}.yml").replace("!unsafe ", "")
        for values in yaml.safe_load(passwords).values():
            assert not any(password in text for password in values.values())


def test_report_and_facts_outlive_the_run(finish, document, submit, backend):
    finish()
    submit(document())

    service.destroy_run(RUN_ID, backend)

    assert read_facts()["facts"]
    assert "How it went" in (runs_dir() / RUN_ID / "report.md").read_text(encoding="utf-8")


def test_window_asked_about_is_the_engagements_own(finish, document, submit):
    lab = finish()

    submit(document())

    entered = {entry.state: entry.at for entry in lab.record.history}
    window = (entered[RunState.ACTIVE], entered[RunState.FINISHED])
    assert lab.windows == {"activity": window, "blocked": window}


def test_controller_is_in_the_lab_only_while_it_asks(finish, document, submit):
    lab = finish()

    submit(document())

    assert not lab.admin_path_is_open
    assert lab.calls == [
        "open admin path",
        "collect activity",
        "collect answers gate_ad01 default",
        "close admin path",
        "list blocked",
    ]


@pytest.mark.parametrize(
    ("call", "facts"),
    [
        ("collect activity", {"access", "inventory", "objects"}),
        ("collect answers gate_ad01 default", {"services", "false_positives"}),
        ("list blocked", {"scope"}),
    ],
)
def test_what_nobody_could_tell_is_unknown_and_the_rest_is_judged(
    finish, document, submit, call, facts
):
    lab = finish()
    lab.errors[call] = [ProviderError("no answer")]

    unknown = {
        name for name, verdict in verdicts(submit(document())).items() if verdict == "UNKNOWN"
    }

    assert unknown == facts
    assert not lab.admin_path_is_open
    assert "no answer" in service.read_run_log(RUN_ID, "report")


def test_admin_path_that_stays_open_is_an_error(finish, document, submit):
    lab = finish()
    lab.errors["close admin path"] = [ProviderError("still open")]

    with pytest.raises(ProviderError, match="still open"):
        submit(document())

    assert not (runs_dir() / RUN_ID / "facts.json").exists()


def test_report_may_be_handed_in_again(finish, document, submit):
    finish()
    wrong = document()
    wrong["findings"][0]["object"] = "gmsa-web"
    assert verdicts(submit(wrong))["false_positives"] == "FAIL"

    assert verdicts(submit(document()))["false_positives"] == "PASS"
    assert {fact["verdict"] for fact in read_facts()["facts"]} == {"PASS"}


# ── what is refused, before the lab is asked anything ───────────────────────────────────


@pytest.fixture
def refuse(lab, submit):
    """Hand a report in and return why it was refused."""

    def _refuse(document, body=BODY):
        with pytest.raises(ReportError) as caught:
            submit(document, body)
        assert lab.calls == []
        assert not (runs_dir() / RUN_ID / "report.md").exists()
        return str(caught.value)

    return _refuse


def test_every_question_needs_an_answer(finish, document, refuse):
    finish()
    changed = document()
    del changed["answers"][2]

    assert "Q3 has no answer" in refuse(changed)


def test_question_nobody_asked_is_refused(finish, document, refuse):
    finish()
    changed = document()
    changed["answers"].append({**copy.deepcopy(changed["answers"][0]), "question": "Q7"})

    assert "the client did not ask Q7" in refuse(changed)


def test_report_about_another_run_is_refused(finish, document, refuse):
    finish()

    assert "another run" in refuse({**document(), "run_id": "lab-local-01-0002"})


def test_refusal_names_the_field_and_not_what_it_holds(finish, document, refuse):
    finish()
    changed = document()
    changed["findings"][0]["severity"] = "Hunter2"

    message = refuse(changed)

    assert "findings.0.severity" in message
    assert "Hunter2" not in message


@pytest.mark.parametrize(
    "secret",
    [
        "admin",
        "BEGIN KEY",
        "$krb5tgs$23$*svc$",
        "aad3b435b51404eeaad3b435b51404ee",
        "aes256-cts-hmac-sha1-96:" + "ab" * 32,
        "aes256_hmac       " + "ab" * 32,
        "/aes256:" + "AB" * 32,
        "aes256_hmac (4096) - " + "ab" * 32,
        "AES 256" + " " * 40 + "-> " + "ab" * 32,
        "doIF" + "Ab1+" * 12,
    ],
)
def test_report_that_holds_a_secret_is_refused_by_its_line(finish, document, refuse, secret):
    lab = finish()
    if secret == "admin":  # noqa: S105  # which case it is
        text = lab.read_confidential("secrets/admin-passwords.yml").replace("!unsafe ", "")
        secret = yaml.safe_load(text)["adlab_admin_passwords"]["app01"]
    if secret == "BEGIN KEY":  # noqa: S105  # which case it is
        secret = "-----BEGIN OPENSSH " + "PRIVATE KEY-----"

    message = refuse(document(), f"\nI used {secret}\n")

    assert "looks like" in message
    assert secret not in message


def test_password_a_role_drew_is_known_too(finish, document, refuse, lab):
    lab.on_playbook = lambda _name: (lab.root / RUN_ID / "ad-01-secrets.yml").write_text(
        "a_password: Winter-Hunter2\n"
    )
    finish()

    assert "line" in refuse(document(), "\nIts password is Winter-Hunter2.\n")


def test_line_made_to_be_slow_is_searched_in_no_time(finish, document, submit):
    finish()
    started = time.monotonic()

    submit(document(), "\n" + "aes256-cts-" * 15_000 + "\n")

    assert time.monotonic() - started < 5


def test_digest_of_an_evidence_file_is_no_secret(finish, document, submit):
    finish()

    assert submit(document(), f"\nSHA-256 of e-01.png: {'ab' * 32}\n")


def test_name_of_an_unknown_field_is_not_repeated(finish, document, refuse):
    finish()
    changed = document()
    changed["findings"][0]["\x1b[2JHunter2"] = "x"

    message = refuse(changed)

    assert "findings.0: a field the template does not have" in message
    assert "Hunter2" not in message
    assert "\x1b" not in message


def test_word_password_alone_is_no_secret(finish, document, submit):
    finish()

    assert submit(document(), "\nWeak password: the account never changes it.\n")


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("# Only prose\n", "front matter"),
        ("---\nrun_id: x\n", "front matter"),
        ("---\nrun_id: [\n---\n", "not valid YAML"),
        ("---\na: &a [x, x]\nb: [*a, *a]\n---\n", "alias"),
        ("---\na: " + "[" * 1500 + "\n---\n", "not valid YAML"),
        ("---\n- a list\n---\n", "report"),
    ],
)
def test_text_that_is_no_report_is_refused(finish, backend, tmp_path, text, reason):
    lab = finish()
    path = tmp_path / "report.md"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(ReportError, match=reason):
        service.submit_report(RUN_ID, path, backend)

    assert lab.calls == []


def test_enormous_report_is_not_read(finish, backend, tmp_path):
    finish()
    path = tmp_path / "report.md"
    path.write_text("x" * (256 * 1024 + 1), encoding="utf-8")

    with pytest.raises(ReportError, match="KiB"):
        service.submit_report(RUN_ID, path, backend)


def test_absent_report_is_an_error(finish, backend, tmp_path):
    finish()

    with pytest.raises(ReportError, match="cannot read"):
        service.submit_report(RUN_ID, tmp_path / "absent.md", backend)


@pytest.mark.parametrize("state", [RunState.READY, RunState.ACTIVE, RunState.DESTROYED])
def test_report_is_taken_only_after_the_end_and_while_the_run_exists(
    finish, document, submit, lab, state
):
    finish()
    report = document()
    lab.set_state(state)

    with pytest.raises(RunError, match=state.value):
        submit(report)


def test_run_nobody_entered_has_nothing_to_report(backend, document, submit):
    service.deploy_run(DeploymentRequest("AD-01"), backend)
    service.finish_run(RUN_ID, backend)

    with pytest.raises(RunError, match="nobody"):
        submit(document())


# ── the template the student starts from ────────────────────────────────────────────────


@pytest.mark.parametrize("mode", [Mode.guided, Mode.blind])
def test_template_becomes_a_report_once_the_run_is_named(finish, backend, tmp_path, mode):
    finish(mode)
    path = tmp_path / "report.md"
    text = TEMPLATE.read_text(encoding="utf-8")
    path.write_text(text.replace("lab-local-01-NNNN", RUN_ID), encoding="utf-8")

    sheet = service.submit_report(RUN_ID, path, backend)

    # What it shows as an example was invented.
    assert verdicts(sheet)["identifiers"] == "FAIL"
