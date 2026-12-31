"""The Ansible adapter, through the real ansible-runner and a stand-in ansible-playbook."""

import json
import os
import signal
import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from adlab.engine.ports import DocumentRead, Pin
from adlab.errors import HostsUnreachableError, ProviderError
from adlab.providers.ansible import AnsibleConfigurator

pytest.importorskip("ansible_runner")

# Stands in for ansible-playbook with ansible-runner's callback plugin: it records its call, sends
# $FAKE/events.json the way the plugin does and exits with $FAKE/rc. If $FAKE/worker exists, it
# starts a worker in a session of its own, as ansible-core does, and stops it when told to stop.
FAKE_PLAYBOOK = """#!{python}
import base64, json, os, signal, subprocess, sys, time, uuid
from pathlib import Path

fake = Path(os.environ["FAKE"])
call = {{"pid": os.getpid(), "argv": sys.argv[1:], "cwd": os.getcwd(), "env": dict(os.environ)}}
(fake / "call.json").write_text(json.dumps(call))
events = Path(os.environ["AWX_ISOLATED_DATA_DIR"]) / "job_events"
events.mkdir(exist_ok=True)


def stop(*_):
    worker.kill()
    sys.exit(1)


if (fake / "worker").exists():
    worker = subprocess.Popen(["sleep", "60"], start_new_session=True)
    (fake / "worker").write_text(str(worker.pid))
    signal.signal(signal.SIGTERM, stop)
if (fake / "stubborn").exists():
    signal.signal(signal.SIGTERM, signal.SIG_IGN)


def token(document):
    data = base64.b64encode(json.dumps(document).encode()).decode()
    return "\\x1b[K" + data + "\\x1b[%dD" % len(data) + "\\x1b[K"


if (fake / "answers.json").exists():
    inventory = Path(sys.argv[sys.argv.index("-i") + 1])
    names = {{"gate_identity": "gate-identity.json", "activity": "activity.json"}}
    name = names.get(Path(sys.argv[-1]).stem, "gate-scenario.json")
    (inventory.parent / name).write_text((fake / "answers.json").read_text())
for event in json.loads((fake / "events.json").read_text()):
    event = {{"pid": os.getpid(), "uuid": str(uuid.uuid4()), **event}}
    text = event.pop("stdout")
    (events / (event["uuid"] + "-partial.json")).write_text(json.dumps(event))
    print(token({{"uuid": event["uuid"]}}) + text + token({{}}), flush=True)
while (fake / "hang").exists():
    time.sleep(0.05)
sys.exit(int((fake / "rc").read_text()))
"""


class ListLog:
    """A phase log kept in memory."""

    def __init__(self):
        self.lines = []

    def write(self, text):
        self.lines.append(text)


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """Install a stand-in ansible-playbook; return a function that sets what it does."""
    directory = tmp_path / "fake"
    directory.mkdir()
    program = directory / "ansible-playbook"
    program.write_text(FAKE_PLAYBOOK.format(python=sys.executable), encoding="utf-8")
    program.chmod(0o755)
    monkeypatch.setenv("FAKE", str(directory))
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")

    def _set(events=(), code=0):
        (directory / "events.json").write_text(json.dumps(list(events)), encoding="utf-8")
        (directory / "rc").write_text(str(code), encoding="utf-8")
        return directory

    _set()
    yield _set
    worker = directory / "worker"
    if worker.exists() and is_running(worker.read_text(encoding="utf-8")):
        os.kill(int(worker.read_text(encoding="utf-8")), signal.SIGKILL)


@pytest.fixture
def run_dir(tmp_path):
    path = tmp_path / "run-0001"
    (path / "secrets").mkdir(parents=True)
    (path / "inventory.yml").write_text("all: {}\n", encoding="utf-8")
    for name in ("admin-passwords.yml", "credentials.yml", "identity-passwords.yml"):
        (path / "secrets" / name).write_text("{}\n", encoding="utf-8")
    return path


@pytest.fixture
def configurator(tmp_path):
    project = tmp_path / "ansible"
    project.mkdir()
    return AnsibleConfigurator(project)


def stats(dark=(), failures=()):
    data = {"dark": dict.fromkeys(dark, 1), "failures": dict.fromkeys(failures, 1)}
    return {"event": "playbook_on_stats", "stdout": "PLAY RECAP", "event_data": data}


def failed(task, host, **extra):
    data = {"task": task, "host": host, "res": {"msg": "Hunter2 is too short"}, **extra}
    return {"event": "runner_on_failed", "stdout": f"fatal: [{host}]", "event_data": data}


def run(configurator, run_dir, log=None):
    configurator.run_playbook("common", run_dir, {"adlab_variant": "default"}, log or ListLog())


def test_playbook_gets_the_runs_inventory_secrets_and_variables(fake, configurator, run_dir):
    run(configurator, run_dir)

    call = json.loads((fake() / "call.json").read_text(encoding="utf-8"))
    secrets = run_dir / "secrets"
    assert call["cwd"] == str(configurator.project_dir)  # ansible.cfg lives there
    assert call["argv"] == [
        "-e",
        f"@{secrets}/credentials.yml",
        "-e",
        f"@{secrets}/admin-passwords.yml",
        "-e",
        f"@{secrets}/identity-passwords.yml",
        "-e",
        '{"adlab_variant": "default"}',
        "-i",
        f"{run_dir}/inventory.yml",
        "playbooks/common.yml",
    ]


def test_secret_store_never_reaches_ansible(fake, configurator, run_dir, monkeypatch):
    # ansible-runner copies the whole environment to a file; Ansible needs none of the tokens.
    names = ("PROXMOX_VE_API_TOKEN", "WINDOWS_BUILD_PASSWORD")
    for name in names:
        monkeypatch.setenv(name, "Hunter2")
    monkeypatch.setenv("ADLAB_PRIVATE_DIR", "/private")

    run(configurator, run_dir)

    env = json.loads((fake() / "call.json").read_text(encoding="utf-8"))["env"]
    assert "Hunter2" not in env.values()
    assert env["ADLAB_PRIVATE_DIR"] == "/private"


@pytest.mark.parametrize("code", [0, 2])
def test_runner_leaves_nothing_in_the_runs_directory(fake, configurator, run_dir, code):
    # Its artifacts hold every event unmasked.
    before = sorted(run_dir.rglob("*"))
    fake([failed("Join", "app01"), stats(failures=["app01"])] if code else [], code)

    if code:
        with pytest.raises(ProviderError):
            run(configurator, run_dir)
    else:
        run(configurator, run_dir)

    assert sorted(run_dir.rglob("*")) == before


def test_what_ansible_says_goes_to_the_log(fake, configurator, run_dir):
    fake([{"event": "runner_on_ok", "stdout": "ok: [dc01]", "event_data": {}}, stats()])
    log = ListLog()

    run(configurator, run_dir, log)

    assert log.lines == ["ok: [dc01]", "PLAY RECAP"]


def test_failure_names_the_task_and_host_but_not_the_message(fake, configurator, run_dir):
    ignored = failed("Probe", "ws01", ignore_errors=True)
    fake([failed("Join the domain", "app01"), ignored, stats(failures=["app01"])], 2)

    with pytest.raises(ProviderError) as caught:
        run(configurator, run_dir)

    assert str(caught.value) == "playbook common failed: task 'Join the domain' on app01"


def test_host_that_does_not_answer_is_told_apart(fake, configurator, run_dir):
    fake([stats(dark=["ws01", "app01"])], 4)

    with pytest.raises(HostsUnreachableError, match="no answer from app01, ws01"):
        run(configurator, run_dir)


def test_failure_outranks_a_host_that_does_not_answer(fake, configurator, run_dir):
    fake([failed("Join", "app01"), stats(dark=["ws01"], failures=["app01"])], 4)

    with pytest.raises(ProviderError) as caught:
        run(configurator, run_dir)

    assert not isinstance(caught.value, HostsUnreachableError)


def test_failure_before_any_task_is_still_an_error(fake, configurator, run_dir):
    fake([], 1)

    with pytest.raises(ProviderError, match=r"playbook common failed$"):
        run(configurator, run_dir)


@pytest.fixture
def interrupt():
    """Press Ctrl+C one second from now."""
    timer = threading.Timer(1.0, os.kill, [os.getpid(), signal.SIGINT])
    timer.start()
    yield
    timer.cancel()


def is_running(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").split()[2] != "Z"
    except FileNotFoundError:
        return False


@pytest.mark.usefixtures("interrupt")
def test_interrupted_playbook_is_stopped_and_the_signal_handlers_return(
    fake, configurator, run_dir
):
    before = signal.getsignal(signal.SIGINT)
    (fake() / "hang").touch()

    with pytest.raises(KeyboardInterrupt):
        run(configurator, run_dir)

    assert signal.getsignal(signal.SIGINT) is before


@pytest.mark.usefixtures("interrupt")
def test_interrupted_playbook_takes_its_workers_with_it(fake, configurator, run_dir):
    # A worker left behind would go on changing its host while a resumed deployment does the same.
    directory = fake([stats()])
    (directory / "hang").touch()
    (directory / "worker").touch()

    with pytest.raises(KeyboardInterrupt):
        run(configurator, run_dir)

    assert not is_running((directory / "worker").read_text(encoding="utf-8"))


def test_playbook_that_never_ends_is_stopped_with_its_workers(
    fake, configurator, run_dir, monkeypatch
):
    monkeypatch.setattr("adlab.providers.ansible.PLAYBOOK_TIMEOUT_SECONDS", 1)
    directory = fake([stats()])
    (directory / "hang").touch()
    (directory / "worker").touch()

    with pytest.raises(ProviderError, match="playbook common took longer than 1 s"):
        run(configurator, run_dir)

    assert not is_running((directory / "worker").read_text(encoding="utf-8"))


@pytest.fixture
def bystander():
    """The pid of a process that this one did not start itself: a child of its child."""
    command = ["sh", "-c", "sleep 30 & echo $!; wait"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as parent:  # noqa: S603
        pid = int(parent.stdout.readline())
        yield pid
        if is_running(pid):
            os.kill(pid, signal.SIGKILL)


@pytest.mark.usefixtures("interrupt")
def test_forged_event_cannot_make_the_engine_signal_another_process(
    fake, configurator, run_dir, bystander
):
    # Events travel in Ansible's output, which also quotes what the lab's hosts say.
    (fake([{**stats(), "pid": bystander}]) / "hang").touch()

    with pytest.raises(KeyboardInterrupt):
        run(configurator, run_dir)

    assert is_running(bystander)


@pytest.mark.usefixtures("interrupt")
def test_playbook_that_ignores_the_request_to_stop_is_killed(
    fake, configurator, run_dir, monkeypatch
):
    monkeypatch.setattr("adlab.providers.ansible.STOP_SECONDS", 1)
    directory = fake([stats()])
    (directory / "hang").touch()
    (directory / "stubborn").touch()

    with pytest.raises(KeyboardInterrupt):
        run(configurator, run_dir)

    assert not is_running(json.loads((directory / "call.json").read_text())["pid"])


def test_missing_ansible_is_reported(configurator, run_dir, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(ProviderError, match="ansible-playbook is not on PATH"):
        run(configurator, run_dir)


@pytest.mark.usefixtures("fake")
def test_missing_runner_extra_says_how_to_install_it(configurator, run_dir, monkeypatch):
    monkeypatch.setitem(sys.modules, "ansible_runner", None)

    with pytest.raises(ProviderError, match=r"adlab\[runner\]"):
        run(configurator, run_dir)


# ── gates ───────────────────────────────────────────────────────────────────────────────

HOST_ANSWER = {
    "domain": "polaris.test",
    "domain_addresses": ["10.29.30.10"],
    "domain_controllers": ["dc01.polaris.test"],
    "clock_offset_seconds": 0.01,
    "secure_channel": None,
    "failed_dcdiag": [],
    "users": ["ana.silva"],
}


def test_identity_is_what_the_playbook_wrote_down(fake, configurator, run_dir):
    (fake() / "answers.json").write_text(json.dumps({"dc01": HOST_ANSWER}), encoding="utf-8")

    hosts = configurator.collect_identity(run_dir, ListLog())

    assert hosts["dc01"].domain == "polaris.test"
    assert hosts["dc01"].failed_dcdiag == ()
    assert hosts["dc01"].users == ("ana.silva",)
    assert not (run_dir / "gate-identity.json").exists()


@pytest.mark.usefixtures("fake")
def test_answers_of_an_earlier_gate_are_never_read_again(configurator, run_dir):
    stale = run_dir / "gate-identity.json"
    stale.write_text(json.dumps({"dc01": HOST_ANSWER}), encoding="utf-8")

    with pytest.raises(ProviderError, match="no answers"):
        configurator.collect_identity(run_dir, ListLog())


@pytest.mark.parametrize("answers", ["Hunter2", '{"dc01": {"domain": ["Hunter2"]}}'])
def test_unusable_answers_are_reported_without_quoting_them(fake, configurator, run_dir, answers):
    (fake() / "answers.json").write_text(answers, encoding="utf-8")

    with pytest.raises(ProviderError, match="answers") as caught:
        configurator.collect_identity(run_dir, ListLog())

    assert "Hunter2" not in str(caught.value)


ANSWER = {"passed": True, "evidence": "HTTP 200"}


def test_scenario_answers_are_what_its_playbook_wrote_down(fake, configurator, run_dir):
    document = {"services": {"application": ANSWER}, "curriculum": {"artifact": ANSWER}}
    (fake() / "answers.json").write_text(json.dumps(document), encoding="utf-8")

    answers = configurator.collect_answers("gate_ad01", run_dir, {"adlab_variant": "x"}, ListLog())

    assert answers.services["application"].passed is True
    assert answers.curriculum["artifact"].evidence == "HTTP 200"
    assert not (run_dir / "gate-scenario.json").exists()


@pytest.mark.parametrize("answers", ["Hunter2", '{"services": {}}', '{"services": ["Hunter2"]}'])
def test_unusable_scenario_answers_are_reported_without_quoting_them(
    fake, configurator, run_dir, answers
):
    (fake() / "answers.json").write_text(answers, encoding="utf-8")

    with pytest.raises(ProviderError, match="answers") as caught:
        configurator.collect_answers("gate_ad01", run_dir, {}, ListLog())

    assert "Hunter2" not in str(caught.value)


def test_scenario_answers_may_name_what_only_looks_wrong(fake, configurator, run_dir):
    document = {"services": {}, "curriculum": {}, "look_alikes": ["gmsa-web"]}
    (fake() / "answers.json").write_text(json.dumps(document), encoding="utf-8")

    answers = configurator.collect_answers("gate_ad01", run_dir, {"adlab_variant": "x"}, ListLog())

    assert answers.look_alikes == ("gmsa-web",)


OPENED = datetime(2026, 12, 31, 10, 0, 0, 250_000, tzinfo=UTC)
READ = {"account": "POLARIS\\svc-example", "is_system": False, "source": "10.220.0.10", "count": 3}


def test_activity_is_what_the_playbook_wrote_down(fake, configurator, run_dir):
    app01 = {"objects": ["Contracts"], "reads": [READ], "covers_window": True}
    dc01 = {"objects": ["SG-OPS"], "reads": None, "covers_window": None}
    (fake() / "answers.json").write_text(json.dumps({"app01": app01, "dc01": dc01}))

    hosts = configurator.collect_activity(run_dir, OPENED, OPENED + timedelta(hours=1), ListLog())

    assert hosts["app01"].reads == (DocumentRead(**READ),)
    assert hosts["dc01"].reads is None
    assert not (run_dir / "activity.json").exists()


def test_activity_is_asked_for_in_the_times_windows_understands(fake, configurator, run_dir):
    directory = fake()
    (directory / "answers.json").write_text("{}")

    configurator.collect_activity(run_dir, OPENED, OPENED + timedelta(hours=1), ListLog())

    arguments = json.loads((directory / "call.json").read_text())["argv"]
    variables = json.loads(arguments[len(arguments) - arguments[::-1].index("-e")])
    assert variables["adlab_opened_at"] == "2026-12-31T10:00:00.250Z"
    assert variables["adlab_closed_at"] == "2026-12-31T11:00:00.250Z"


@pytest.fixture
def galaxy(fake, configurator):
    """Install a stand-in ansible-galaxy; return a function that sets what it lists."""
    program = fake() / "ansible-galaxy"
    program.write_text('#!/bin/sh\ncat "$FAKE/collections.json"\n', encoding="utf-8")
    program.chmod(0o755)
    (configurator.project_dir / "collections").mkdir()
    requirements = configurator.project_dir / "collections/requirements.yml"
    requirements.write_text(
        "collections:\n  - {name: microsoft.ad, version: 1.12.1}\n"
        "  - {name: ansible.windows, version: 2.8.0}\n",
        encoding="utf-8",
    )

    def _list(*paths):
        listed = {
            f"/path/{n}": {name: {"version": version} for name, version in found.items()}
            for n, found in enumerate(paths)
        }
        (fake() / "collections.json").write_text(json.dumps(listed), encoding="utf-8")

    return _list


def test_pins_compare_the_requirements_with_the_installed_collections(galaxy, configurator):
    galaxy({"microsoft.ad": "1.12.1"}, {"microsoft.ad": "1.9.0", "community.general": "10.7.9"})

    assert configurator.list_pins() == (
        Pin("microsoft.ad", "1.12.1", "1.12.1"),  # the first path is the one Ansible loads
        Pin("ansible.windows", "2.8.0", None),
    )


@pytest.mark.usefixtures("galaxy")
def test_collections_that_cannot_be_listed_are_an_error(fake, configurator):
    (fake() / "collections.json").write_text("Hunter2", encoding="utf-8")

    with pytest.raises(ProviderError, match="collections"):
        configurator.list_pins()
