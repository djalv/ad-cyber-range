"""The containment probe's adapter, through a stand-in ssh."""

import os
import sys
from ipaddress import IPv4Address

import pytest

from adlab.engine.ports import Packet
from adlab.errors import HostsUnreachableError, ProviderError
from adlab.networking.probe import SshProber

PROBE = IPv4Address("10.29.10.250")
HYPERVISOR = Packet("tcp", IPv4Address("192.168.1.50"), 8006)
SERVER = Packet("udp", IPv4Address("10.29.20.96"), 53)
GATEWAY = Packet("icmp", IPv4Address("10.29.10.1"))

# Stands in for ssh: records its call and its input, then prints and exits as $FAKE says. The
# first $FAKE/refusals calls end like a host that is still booting.
FAKE_SSH = """#!{python}
import json, os, sys
from pathlib import Path

fake = Path(os.environ["FAKE"])
left = int((fake / "refusals").read_text())
(fake / "refusals").write_text(str(left - 1))
if left > 0:
    print("ssh: connect to host port 22: Connection timed out", file=sys.stderr)
    sys.exit(255)
(fake / "argv.json").write_text(json.dumps(sys.argv[1:]))
(fake / "script").write_text(sys.stdin.read())
print((fake / "output").read_text(), end="")
sys.exit(int((fake / "rc").read_text()))
"""


class FakeSsh:
    """What the stand-in says, and what it was asked."""

    def __init__(self, directory):
        self._directory = directory
        self.set(refusals=0, rc=0, output="ipv6 working\n")

    def set(self, **files):
        for name, value in files.items():
            (self._directory / name).write_text(str(value))

    def read(self, name):
        return (self._directory / name).read_text()


@pytest.fixture
def ssh(tmp_path, monkeypatch):
    fake = tmp_path / "fake"
    fake.mkdir()
    program = fake / "ssh"
    program.write_text(FAKE_SSH.format(python=sys.executable))
    program.chmod(0o755)
    monkeypatch.setenv("FAKE", str(fake))
    monkeypatch.setenv("PATH", str(fake), prepend=os.pathsep)
    monkeypatch.setattr("adlab.networking.probe.time.sleep", lambda _seconds: None)
    return FakeSsh(fake)


@pytest.fixture
def probe(ssh, tmp_path):  # noqa: ARG001  # ssh must be on PATH first
    """Ask the probe about some packets."""
    return lambda *packets: SshProber().probe(PROBE, tmp_path, packets)


def test_answer_from_the_gateway_means_open_and_silence_means_closed(ssh, probe):
    ssh.set(
        output=(
            "packet 1  1  10.29.10.1  0.213 ms  0.180 ms\n"
            "packet 0  1  * *\n"
            "packet 2  1  *  10.29.10.1  0.2 ms\n"
            "ipv6 working\n"
        )
    )

    report = probe(HYPERVISOR, SERVER, GATEWAY)

    assert report.answers == {HYPERVISOR: False, SERVER: True, GATEWAY: True}
    assert report.ipv6_routers == ()


@pytest.mark.parametrize(
    "line",
    ["packet 0 sudo: traceroute: command not found", "packet 0 connect: No route to host", ""],
)
def test_packet_that_was_never_sent_has_no_answer(ssh, probe, line):
    ssh.set(output=f"{line}\nipv6 working\n")

    assert probe(HYPERVISOR).answers == {}


def test_packets_expire_at_the_first_hop(ssh, probe):
    probe(HYPERVISOR, SERVER, GATEWAY)

    script = ssh.read("script")
    assert "traceroute -n -q 2 -w 2 -f 1 -m 1" in script
    assert "try 0 -T -p 8006 192.168.1.50 &" in script
    assert "try 1 -U -p 53 10.29.20.96 &" in script
    assert "try 2 -I 10.29.10.1 &" in script


def test_ipv6_router_is_named_once(ssh, probe):
    ssh.set(output="ipv6 working\nipv6-router fe80::1%eth0\nipv6-router fe80::1%eth0\n")

    assert probe().ipv6_routers == ("fe80::1%eth0",)


def test_probe_whose_ipv6_does_not_work_cannot_tell(ssh, probe):
    ssh.set(output="")

    assert probe().ipv6_routers is None


def test_probe_is_asked_again_while_it_boots(ssh, probe):
    ssh.set(refusals=3)

    assert probe().ipv6_routers == ()


def test_probe_that_never_answers_is_unreachable(ssh, probe):
    ssh.set(refusals=10_000)

    with pytest.raises(HostsUnreachableError, match=r"10\.29\.10\.250.*ADMIN_PATH"):
        probe()


def test_script_that_fails_is_an_error_and_not_a_silence(ssh, probe):
    ssh.set(rc=1)

    with pytest.raises(ProviderError, match=r"10\.29\.10\.250"):
        probe()


def test_each_test_has_its_own_key(tmp_path):
    public_key = SshProber().create_key(tmp_path)

    assert public_key.startswith("ssh-ed25519 ")
    assert (tmp_path / "key").stat().st_mode & 0o077 == 0


def test_a_new_key_replaces_the_one_an_interrupted_test_left(tmp_path):
    first = SshProber().create_key(tmp_path)

    assert SshProber().create_key(tmp_path) != first


def test_missing_ssh_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(ProviderError, match="ssh"):
        SshProber().probe(PROBE, tmp_path, ())
