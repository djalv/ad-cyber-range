"""``scripts/lab-bridge.sh``: the lab's bridge, made on the Proxmox host behind a rollback timer."""

import os
import subprocess

import pytest

from adlab.settings import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts/lab-bridge.sh"
MANAGEMENT = """auto vmbr0
iface vmbr0 inet static
\taddress 192.0.2.10/24
\tbridge-ports eno1
"""
# Every command that would touch a host writes down what it was asked for.
FAKE = '#!/bin/sh\necho "$(basename "$0") $*" >> "$FAKE/calls"\n'
FAKE_IP = """#!/bin/sh
case "$*" in
  "link show vmbr1") test -e "$FAKE/exists" ;;
  "-brief address show vmbr1") echo "vmbr1 UP $(cat "$FAKE/address")" ;;
  "-d link show vmbr1") echo "bridge addrgenmode $(cat "$FAKE/addrgen")" ;;
esac
"""


@pytest.fixture
def host(tmp_path, monkeypatch):
    """A host in a directory: its interfaces file and the commands the script may run."""
    for name in ("ifup", "ifdown", "systemd-run", "systemctl"):
        (tmp_path / name).write_text(FAKE)
    (tmp_path / "ip").write_text(FAKE_IP)
    for command in tmp_path.iterdir():
        command.chmod(0o755)
    (tmp_path / "address").write_text("")
    (tmp_path / "addrgen").write_text("none")
    (tmp_path / "interfaces").write_text(MANAGEMENT)
    monkeypatch.setenv("FAKE", str(tmp_path))
    monkeypatch.setenv("INTERFACES", str(tmp_path / "interfaces"))
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    return tmp_path


def run(*args):
    command = [SCRIPT, *args]
    return subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603


def calls(host):
    log = host / "calls"
    return [line.split()[0] for line in log.read_text().splitlines()] if log.exists() else []


def test_without_arguments_it_only_shows_the_bridge(host):
    result = run()

    assert result.returncode == 0
    assert "iface vmbr1 inet manual" in result.stdout
    assert (host / "interfaces").read_text() == MANAGEMENT
    assert calls(host) == []


def test_rollback_is_armed_before_anything_changes(host):
    result = run("--apply")

    assert result.returncode == 0, result.stderr
    assert calls(host) == ["systemd-run", "ifup"]
    text = (host / "interfaces").read_text()
    assert text.startswith(MANAGEMENT)
    assert "\tipv6-addrgen off\n" in text
    assert (host / "interfaces.before-adlab").read_text() == MANAGEMENT


def test_only_the_labs_bridge_is_brought_up(host):
    run("--apply")

    assert "ifup vmbr1" in (host / "calls").read_text().splitlines()


def test_rollback_restores_the_file(host):
    run("--apply")
    timer = (host / "calls").read_text().splitlines()[0]

    undo = ["/bin/sh", "-c", timer.partition("sh -c ")[2]]
    subprocess.run(undo, check=True)  # noqa: S603  # what the timer would run

    assert calls(host)[-1] == "ifdown"
    assert (host / "interfaces").read_text() == MANAGEMENT


def test_failed_timer_stops_everything(host):
    (host / "systemd-run").write_text("#!/bin/sh\nexit 1\n")

    assert run("--apply").returncode != 0
    assert (host / "interfaces").read_text() == MANAGEMENT
    assert calls(host) == []


@pytest.mark.parametrize("trace", ["exists", "interfaces", "interfaces.new"])
def test_bridge_or_pending_change_that_exists_is_left_alone(host, trace):
    with (host / trace).open("a") as file:
        file.write("auto vmbr1\n")
    before = (host / "interfaces").read_text()

    result = run("--apply")

    assert result.returncode == 1
    assert "nothing changed" in result.stderr
    assert (host / "interfaces").read_text() == before
    assert calls(host) == []


@pytest.mark.parametrize(
    ("file", "content"),
    [("address", "10.29.10.9/24"), ("address", "fe80::1/64"), ("addrgen", "eui64")],
)
def test_bridge_with_an_address_is_left_to_the_rollback(host, file, content):
    (host / file).write_text(content)

    result = run("--apply")

    assert result.returncode == 1
    assert "undone" in result.stderr
    assert "systemctl" not in calls(host)


def test_keeping_it_disarms_the_rollback(host):
    (host / "exists").touch()

    assert run("--keep").returncode == 0
    assert "systemctl stop adlab-rollback.timer" in (host / "calls").read_text()


def test_nothing_is_kept_once_it_was_undone(host):
    (host / "exists").touch()
    (host / "systemctl").write_text("#!/bin/sh\nexit 3\n")

    result = run("--keep")

    assert result.returncode == 1
    assert "nothing to keep" in result.stderr
