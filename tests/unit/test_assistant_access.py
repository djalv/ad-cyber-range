"""Turning the assistant on and off: a person decides, and nothing of it stays (AI-01)."""

import asyncio
import json
import os
import stat
import subprocess
import sys

import pytest
from mcp.client import Client
from mcp.types import Implementation
from typer.testing import CliRunner

from adlab import service
from adlab.assistant.server import build_server
from adlab.cli.main import app
from adlab.models import Role
from adlab.service import DeploymentRequest
from adlab.settings import REPO_ROOT, assistant_dir, runs_dir
from tests.clients import ask
from tests.fakes import SEED, FakeLab

LAUNCHER = str(REPO_ROOT / "scripts/adlab-assistant.sh")
OTHER = {"command": "npx", "args": ["-y", "another-server"]}
runner = CliRunner()


def run(*arguments, answer=None):
    return runner.invoke(app, ["assistant", *arguments], input=answer)


def read_status():
    found = json.loads(run("status", "--json").stdout)
    return {one["role"]: one for one in found["roles"]}


def read_entry(output):
    """The configuration a client is given, in the middle of what is said about it."""
    return json.loads(output[output.index("{") : output.rindex("}") + 1])["mcpServers"]


# ── setup ───────────────────────────────────────────────────────────────────────────────


def test_it_is_off_until_somebody_turns_it_on():
    assert {role: one["enabled"] for role, one in read_status().items()} == {
        "operator": False,
        "student": False,
    }

    result = run("setup", answer="y\n")

    assert result.exit_code == 0, result.output
    assert read_status()["operator"]["enabled"] is True
    assert read_status()["student"]["enabled"] is False
    assert read_status()["operator"]["mode"] == "read-only"


def test_setup_says_what_leaves_before_it_asks():
    result = run("setup", answer="n\n")

    question = result.output.index("[y/N]")
    for said in ("hosted model", "sanitized", "Left out", "passwords", "addresses", "plans"):
        assert said in result.output[:question]
    assert result.exit_code == 1
    assert not assistant_dir().exists()


def test_nobody_at_the_terminal_is_no_consent():
    assert run("setup").exit_code == 1
    assert read_status()["operator"]["enabled"] is False


def test_script_consents_with_an_option():
    result = run("setup", "--yes")

    assert result.exit_code == 0
    assert "hosted model" in result.output
    assert read_status()["operator"]["enabled"] is True


def test_client_gets_a_command_and_no_credential(monkeypatch):
    monkeypatch.setenv("PROXMOX_VE_API_TOKEN", "adlab@pve!runs=0b1c-planted-token")
    monkeypatch.setenv("PROXMOX_VE_ENDPOINT", "https://pve01.example.test:8006")

    result = run("setup", "--yes")

    assert read_entry(result.stdout) == {"adlab": {"command": LAUNCHER, "args": []}}
    for private in ("planted", "pve01", "env"):
        assert private not in json.dumps(read_entry(result.stdout))


def test_client_on_another_machine_goes_through_ssh():
    entry = read_entry(run("setup", "--yes", "--student", "--ssh", "operator@adlab-ctl").stdout)

    assert entry == {
        "adlab-student": {
            "command": "ssh",
            "args": ["-T", "-o", "BatchMode=yes", "operator@adlab-ctl", LAUNCHER, "--student"],
        }
    }


@pytest.mark.parametrize("host", ["-oProxyCommand=id", "a b", "", "host;id", "$(id)"])
def test_name_of_the_controller_cannot_be_an_option_of_ssh(host):
    result = run("setup", "--yes", "--ssh", host)

    assert result.exit_code == 2
    assert read_status()["operator"]["enabled"] is False


def test_configuration_of_the_client_keeps_everything_else(tmp_path):
    config = tmp_path / "mcp.json"
    config.write_text(json.dumps({"theme": "dark", "mcpServers": {"other": OTHER}}))
    config.chmod(0o640)

    result = run("setup", "--yes", "--config", str(config))

    assert result.exit_code == 0, result.output
    assert json.loads(config.read_text()) == {
        "theme": "dark",
        "mcpServers": {"other": OTHER, "adlab": {"command": LAUNCHER, "args": []}},
    }
    assert stat.S_IMODE(config.stat().st_mode) == 0o640
    assert read_status()["operator"]["configs"] == [str(config)]
    assert [path.name for path in tmp_path.glob("mcp.json*")] == ["mcp.json"]


def test_configuration_that_does_not_exist_is_made(tmp_path):
    run("setup", "--yes", "--config", str(tmp_path / "new.json"))

    assert list(json.loads((tmp_path / "new.json").read_text())["mcpServers"]) == ["adlab"]


@pytest.mark.parametrize(
    "content", ["// a comment\n{}", "[]", '{"mcpServers": []}', "", "Winter-Is-Here-2027"]
)
def test_configuration_nobody_understands_is_left_alone(tmp_path, content):
    config = tmp_path / "mcp.json"
    config.write_text(content)

    result = run("setup", "--yes", "--config", str(config))

    assert result.exit_code == 2
    assert config.read_text() == content
    assert "Winter" not in result.output
    assert read_status()["operator"]["enabled"] is False


def test_setup_without_the_sdk_says_how_to_get_it(monkeypatch):
    monkeypatch.setattr("adlab.cli.main._has_sdk", lambda: False)

    result = run("setup", "--yes")

    assert result.exit_code == 2
    assert "pip install -e '.[assistant]'" in result.output
    assert read_status()["operator"]["enabled"] is False


def test_students_client_gets_less_and_is_told_so():
    result = run("setup", "--student", answer="y\n")

    asked = result.output[: result.output.index("[y/N]")]
    assert "the contract of a run" in asked
    assert "plans" not in asked
    assert read_entry(result.stdout)["adlab-student"]["args"] == ["--student"]
    assert read_status()["operator"]["enabled"] is False


@pytest.mark.parametrize(("options", "limit"), [([], ""), (["--student"], " --student")])
def test_key_for_ssh_can_be_limited_to_the_assistant(options, limit):
    result = run("setup", "--yes", "--ssh", "adlab-ctl", *options)

    assert f'restrict,command="{LAUNCHER}{limit}"' in result.output
    assert "restrict" not in run("setup", "--yes", *options).output


def test_configuration_stays_with_its_owner(tmp_path, monkeypatch):
    config = tmp_path / "mcp.json"
    config.write_text("{}")
    owners = []
    monkeypatch.setattr("adlab.service.files.os.fchown", lambda *given: owners.append(given[1:]))

    run("setup", "--yes", "--config", str(config))

    assert owners == [(config.stat().st_uid, config.stat().st_gid)]


def test_planted_link_is_not_written_through(tmp_path):
    victim = tmp_path / "victim"
    victim.write_text("root's")
    folder = tmp_path / "home"
    folder.mkdir()
    config = folder / "mcp.json"
    config.write_text("{}")
    (folder / f".mcp.json.{os.getpid()}.draft").symlink_to(victim)

    assert run("setup", "--yes", "--config", str(config)).exit_code == 0

    assert victim.read_text() == "root's"
    assert "adlab" in config.read_text()


def test_interrupted_change_leaves_the_old_file_and_no_draft(tmp_path, monkeypatch):
    config = tmp_path / "mcp.json"
    config.write_text("{}")

    def _fail(*_args):
        raise OSError("disk full")

    monkeypatch.setattr("adlab.service.files.os.fsync", _fail)

    assert run("setup", "--yes", "--config", str(config)).exit_code == 2

    assert config.read_text() == "{}"
    assert [path.name for path in tmp_path.iterdir()] == ["mcp.json"]


def test_linked_configuration_stays_a_link(tmp_path):
    (tmp_path / "dotfiles").mkdir()
    real = tmp_path / "dotfiles/mcp.json"
    real.write_text("{}")
    link = tmp_path / "mcp.json"
    link.symlink_to(real)

    run("setup", "--yes", "--config", str(link))

    assert link.is_symlink()
    assert list(json.loads(real.read_text())["mcpServers"]) == ["adlab"]
    run("disable")
    assert json.loads(real.read_text()) == {"mcpServers": {}}


def test_configuration_that_cannot_be_written_turns_nothing_on(tmp_path):
    result = run("setup", "--yes", "--config", str(tmp_path / "missing/mcp.json"))

    assert result.exit_code == 2
    assert "error.assistant-config" in result.output
    assert read_status()["operator"]["enabled"] is False


def test_second_client_is_remembered_beside_the_first(tmp_path):
    configs = [str(tmp_path / name) for name in ("one.json", "two.json", "one.json")]
    for config in configs:
        run("setup", "--yes", "--config", config)

    assert read_status()["operator"]["configs"] == configs[:2]
    run("disable")
    assert [json.loads((tmp_path / name).read_text()) for name in ("one.json", "two.json")] == [
        {"mcpServers": {}}
    ] * 2


# ── status ──────────────────────────────────────────────────────────────────────────────


def call(*requests, client="LM Studio", role=Role.OPERATOR):
    async def _call():
        info = Implementation(name=client, version="1.2")
        async with Client(build_server(role), client_info=info) as session:
            return [await session.call_tool(name, arguments) for name, arguments in requests]

    return asyncio.run(_call())


def test_status_has_the_last_call_and_who_made_it():
    run("setup", "--yes")
    assert read_status()["operator"]["last_call"] is None

    call(("get_capabilities", {}), ("get_remediation_options", {"code": "gate.g2"}))

    last = read_status()["operator"]["last_call"]
    assert (last["client"], last["operation"]) == ("LM Studio", "get_remediation_options")
    assert last["is_error"] is False
    assert read_status()["student"]["last_call"] is None
    assert "LM Studio" in run("status").output


def test_client_names_itself_and_is_not_believed():
    run("setup", "--yes")

    call(("rm -rf /\n[red]", {}), client="[bold]Evil[/]\x1b[31m\n" + "x" * 500)

    last = read_status()["operator"]["last_call"]
    assert last["operation"] == ""
    assert last["is_error"] is True
    assert len(last["client"]) <= 100
    assert "\x1b" not in last["client"]
    assert "[bold]Evil" in run("status").output


def test_call_that_cannot_be_recorded_is_answered(monkeypatch):
    run("setup", "--yes")

    def _fail(*_args):
        raise OSError("disk full")

    monkeypatch.setattr("adlab.service.assistant_access.replace_file", _fail)

    (answer,) = call(("get_remediation_options", {"code": "gate.g2"}))

    assert not answer.is_error


@pytest.mark.parametrize("content", ["", "{}", "[1]", '{"role": "root"}'])
def test_broken_record_is_not_a_consent(content):
    run("setup", "--yes")
    (assistant_dir() / "operator.json").write_text(content)

    assert read_status()["operator"]["enabled"] is False
    (answer,) = call(("get_remediation_options", {"code": "gate.g2"}))
    assert answer.is_error


# ── disable ─────────────────────────────────────────────────────────────────────────────


def test_disabling_leaves_nothing_of_it(tmp_path):
    config = tmp_path / "mcp.json"
    config.write_text(json.dumps({"mcpServers": {"other": OTHER}}))
    run("setup", "--yes", "--config", str(config))
    run("setup", "--yes", "--student", "--config", str(config))
    call(("get_capabilities", {}))

    result = run("disable")

    assert result.exit_code == 0, result.output
    assert json.loads(config.read_text()) == {"mcpServers": {"other": OTHER}}
    assert not assistant_dir().exists()
    assert {one["enabled"] for one in read_status().values()} == {False}


def test_client_that_is_connected_gets_no_more_answers():
    run("setup", "--yes")

    async def _ask():
        async with Client(build_server()) as client:
            request = ("get_remediation_options", {"code": "gate.g2"})
            before = await client.call_tool(*request)
            service.disable_assistant()
            return before, await client.call_tool(*request)

    before, after = asyncio.run(_ask())

    assert not before.is_error
    assert after.is_error
    found = json.loads(after.content[0].text)
    assert found["code"] == "error.assistant-off"
    assert "adlab assistant setup" in found["remedies"][0]["text"]
    assert found["remedies"][0]["needs_approval"] is True
    assert not assistant_dir().exists()


def test_consent_for_one_identity_is_none_for_the_other():
    run("setup", "--yes", "--student")

    (answer,) = ask(("get_capabilities", {}), is_on=False)

    assert [path.name for path in assistant_dir().iterdir()] == ["student.json"]
    assert json.loads(answer.content[0].text)["code"] == "error.assistant-off"


def test_disabling_leaves_a_run_alone(lab, backend):
    service.deploy_run(DeploymentRequest("AD-01", seed=SEED), backend)
    run("setup", "--yes")
    before = {path: path.read_bytes() for path in runs_dir().rglob("*") if path.is_file()}
    calls = len(lab.calls)

    assert run("disable").exit_code == 0

    after = {path: path.read_bytes() for path in runs_dir().rglob("*") if path.is_file()}
    assert after == before
    assert len(lab.calls) == calls
    assert service.find_run_status().run_id == FakeLab.RUN_ID


def test_client_whose_configuration_is_gone_or_changed_is_no_obstacle(tmp_path):
    config = tmp_path / "mcp.json"
    run("setup", "--yes", "--config", str(config))
    config.write_text("{ not json")

    result = run("disable")

    assert result.exit_code == 0
    assert str(config) in result.output.replace("\n", "")
    assert config.read_text() == "{ not json"
    assert read_status()["operator"]["enabled"] is False


def test_disabling_twice_is_fine():
    assert run("disable").exit_code == run("disable").exit_code == 0


def test_consent_that_cannot_be_removed_is_an_error(monkeypatch):
    run("setup", "--yes")

    def _fail(_path):
        raise PermissionError("no")

    monkeypatch.setattr("adlab.service.assistant_access.shutil.rmtree", _fail)

    result = run("disable")

    assert result.exit_code == 2
    assert "is off" not in result.output


# ── the server's process, and the script that starts it ─────────────────────────────────


def test_server_does_not_start_for_an_assistant_that_is_off():
    result = run("serve")

    assert result.exit_code == 2
    assert "adlab assistant setup" in result.output


@pytest.mark.parametrize("options", [[], ["--student"]])
def test_script_gives_the_secrets_to_the_operators_server_only(tmp_path, options):
    checkout = tmp_path / "adlab"
    for folder in ("scripts", ".venv/bin", "bin"):
        (checkout / folder).mkdir(parents=True)
    script = checkout / "scripts/adlab-assistant.sh"
    script.write_bytes((REPO_ROOT / "scripts/adlab-assistant.sh").read_bytes())
    (checkout / ".env").write_text("ADLAB_RUNS_DIR=/srv/runs\n")
    (checkout / ".venv/bin/activate").write_text(f'PATH="{checkout}/bin:$PATH"\n')
    programs = {
        "adlab": 'echo "$* runs=$ADLAB_RUNS_DIR token=${PROXMOX_VE_API_TOKEN:-none}"',
        "adlab-secrets": "echo \"export PROXMOX_VE_API_TOKEN='it is secret'\"",
    }
    for name, body in programs.items():
        (checkout / "bin" / name).write_text(f"#!/bin/sh\n{body}\n")
        (checkout / "bin" / name).chmod(0o755)
    link = tmp_path / "link"
    link.symlink_to(script)

    done = subprocess.run(  # noqa: S603  # our own script
        ["/usr/bin/env", "bash", str(link), *options],
        env={"PATH": os.environ["PATH"]},
        capture_output=True,
        text=True,
        check=True,
    )

    token = "none" if options else "it is secret"
    told = " ".join(["assistant serve", *options])
    assert done.stdout == f"{told} runs=/srv/runs token={token}\n"


def test_script_can_be_started():
    assert os.access(LAUNCHER, os.X_OK)


# ── everything works without it (AI-01) ─────────────────────────────────────────────────


@pytest.mark.parametrize(
    "command",
    [
        "version",
        "catalog",
        "doctor",
        "plan AD-01",
        "status",
        "runs",
        "diagnostics show",
        "assistant status",
        "assistant disable",
    ],
)
@pytest.mark.usefixtures("lab")
def test_command_line_needs_neither_the_assistant_nor_its_sdk(command):
    program = (
        "import sys; sys.modules['mcp'] = None\n"
        "from adlab.cli.main import app\n"
        "try: app()\n"
        "finally: print('adlab.assistant.server' in sys.modules, file=sys.stderr)\n"
    )

    done = subprocess.run(  # noqa: S603  # our own command
        [sys.executable, "-c", program, *command.split()],
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT / "src")},
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )

    assert done.returncode in {0, 1}, done.stderr  # 1: the doctor of this machine is not ready
    assert "Traceback" not in done.stderr
    assert done.stderr.endswith("False\n")
    assert not assistant_dir().exists()


def test_run_is_deployed_and_destroyed_without_it(lab, backend):
    service.deploy_run(DeploymentRequest("AD-01", seed=SEED), backend)
    service.destroy_run(FakeLab.RUN_ID, backend)

    assert lab.calls
    assert not assistant_dir().exists()
