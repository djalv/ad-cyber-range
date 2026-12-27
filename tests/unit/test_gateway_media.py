"""``networking/opnsense/build_media.py``: a new gateway's first configuration, on a CD."""

import base64
import os
import shutil
import ssl
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

from adlab.settings import REPO_ROOT
from tests.helpers import flat

SCRIPT = REPO_ROOT / "networking/opnsense/build_media.py"
KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIexample admin@controller"
# The image's own configuration has the password everybody knows, a LAN on 192.168.1.1 with a DHCP
# server, and a rule that lets that LAN out.
FAKE_STORE = """#!/bin/sh
case "$1" in
  list) cat "$FAKE/names" ;;
  set) test -e "$FAKE/full" && exit 1; cat > "$FAKE/$2" ;;
esac
"""
FAKE_XORRISO = """#!/bin/sh
while [ "$1" != -o ]; do shift; done
cp -r "$3" "$FAKE/cd"
echo iso > "$2"
"""


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A controller whose secret store and CD writer are imitations; OpenSSL and SSH are real."""
    fake = tmp_path / "fake"
    fake.mkdir()
    for name, text in {"adlab-secrets": FAKE_STORE, "xorriso": FAKE_XORRISO}.items():
        (fake / name).write_text(text)
        (fake / name).chmod(0o755)
    (fake / "names").write_text("PROXMOX_TOKEN\n")
    (tmp_path / "admin.pub").write_text(f"{KEY}\n")
    monkeypatch.setenv("FAKE", str(fake))
    monkeypatch.setenv("PATH", f"{fake}:{os.environ['PATH']}")
    return tmp_path


def build(machine, **changes):
    options = {
        "address": "192.0.2.241/24",
        "router": "192.0.2.1",
        "hostname": "gw",
        "domain": "example.test",
        "admin-key": str(machine / "admin.pub"),
        **changes,
    }
    arguments = [text for name, value in options.items() for text in (f"--{name}", value)]
    command = [sys.executable, str(SCRIPT), *arguments, str(machine / "out")]
    return subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603


@pytest.fixture
def built(machine):
    result = build(machine)
    assert result.returncode == 0, result.stderr
    return machine


@pytest.fixture
def config(built):
    return ET.parse(built / "fake/cd/conf/config.xml").getroot()  # noqa: S314  # our own file


def run(*command, text=""):
    done = subprocess.run(command, input=text, capture_output=True, text=True, check=True)  # noqa: S603
    return done.stdout.strip()


def test_password_is_random_and_only_its_hash_is_on_the_cd(built, config):
    password = (built / "fake/OPNSENSE_ROOT_PASSWORD").read_text().strip()
    found = config.findtext("system/user/password")

    salt = found.split("$")[2]
    assert found == run("openssl", "passwd", "-6", "-salt", salt, "-stdin", text=password)
    assert len(password) >= 24
    assert not [
        f for f in (built / "fake/cd").rglob("*") if f.is_file() and password in f.read_text()
    ]


def test_nobody_else_can_read_what_it_writes(built):
    modes = {stat.S_IMODE(file.stat().st_mode) for file in (built / "out").iterdir()}

    assert modes == {0o600}


def test_secrets_are_never_shown(machine):
    result = build(machine)

    password = (machine / "fake/OPNSENSE_ROOT_PASSWORD").read_text().strip()
    assert password not in result.stdout + result.stderr
    assert "PRIVATE KEY" not in result.stdout + result.stderr


def test_administration_is_on_the_wan_alone(config):
    system = config.find("system")

    assert system.findtext("webgui/protocol") == "https"
    assert system.findtext("webgui/interfaces") == "wan"
    assert system.findtext("webgui/noantilockout") == "1"
    assert system.findtext("ssh/interfaces") == "wan"
    assert system.find("ssh/passwordauth") is None
    assert base64.b64decode(system.findtext("user/authorizedkeys")).decode() == f"{KEY}\n"


def test_the_console_asks_for_the_password(config):
    assert config.find("system/disableconsolemenu") is not None


def test_only_management_from_the_wan_is_let_in(config):
    rules = [
        (
            rule.findtext("type"),
            rule.findtext("interface"),
            rule.findtext("source/network"),
            rule.findtext("destination/network"),
            rule.findtext("destination/port"),
        )
        for rule in config.findall("filter/rule")
    ]

    assert rules == [
        ("pass", "wan", "wan", "(self)", "443"),
        ("pass", "wan", "wan", "(self)", "22"),
    ]
    assert all(rule.findtext("disablereplyto") == "1" for rule in config.findall("filter/rule"))


def test_the_lab_gets_no_way_out_and_no_services(config):
    assert config.findtext("nat/outbound/mode") == "advanced"
    assert config.findtext("dnsmasq/enable") == "0"
    assert config.findtext("unbound/enable") == "0"
    assert config.find("system/ipv6allow") is None


def test_interfaces_follow_the_network_plan(config):
    found = {
        node.findtext("descr"): (
            node.findtext("if"),
            node.findtext("ipaddr"),
            node.findtext("subnet"),
        )
        for node in config.find("interfaces")
    }

    assert found == {
        "WAN": ("vtnet0", "192.0.2.241", "24"),
        "LAB_CLIENT": ("vtnet1_vlan10", "10.29.10.1", "24"),
        "LAB_SERVER": ("vtnet1_vlan20", "10.29.20.1", "24"),
        "LAB_IDENTITY": ("vtnet1_vlan30", "10.29.30.1", "24"),
    }
    assert [vlan.findtext("vlanif") for vlan in config.findall("vlans/vlan")] == [
        "vtnet1_vlan10",
        "vtnet1_vlan20",
        "vtnet1_vlan30",
    ]
    assert not [node for node in config.iter() if node.text in {"dhcp", "dhcp6", "192.168.1.1"}]


def test_router_is_the_default_way_and_the_name_server(config):
    gateway = config.find("OPNsense/Gateways/gateway_item")

    assert gateway.findtext("gateway") == "192.0.2.1"
    assert gateway.findtext("interface") == "wan"
    assert config.findtext("interfaces/wan/gateway") == gateway.findtext("name")
    assert config.findtext("system/dnsserver") == "192.0.2.1"


def test_controller_can_trust_the_certificate_before_the_first_visit(built, config):
    certificate = built / "out/gateway.pem"

    cert = config.find("cert")
    assert base64.b64decode(cert.findtext("crt")).decode() == certificate.read_text()
    assert config.findtext("system/webgui/ssl-certref") == cert.findtext("refid")
    key = base64.b64decode(cert.findtext("prv")).decode()
    public = run("openssl", "x509", "-in", str(certificate), "-noout", "-pubkey")
    assert run("openssl", "pkey", "-pubout", text=key) == public
    ssl.create_default_context(cafile=str(certificate))


def test_certificate_names_the_gateway(built):
    text = run(
        "openssl", "x509", "-in", str(built / "out/gateway.pem"), "-noout", "-ext", "subjectAltName"
    )

    assert "DNS:gw.example.test, IP Address:192.0.2.241" in flat(text)


def test_controller_knows_the_host_keys_before_the_first_visit(built):
    keys = built / "fake/cd/conf/sshd"
    names = {"ssh_host_rsa_key", "ssh_host_ecdsa_key", "ssh_host_ed25519_key"}

    # OPNsense makes all of them again if one of the three is missing.
    assert {file.name for file in keys.iterdir()} == names | {f"{name}.pub" for name in names}
    known = {
        line.split(maxsplit=1)[1] for line in (built / "out/known_hosts").read_text().splitlines()
    }
    assert known == {" ".join(p.read_text().split()[:2]) for p in keys.glob("*.pub")}
    assert (built / "out/known_hosts").read_text().startswith("192.0.2.241 ")


def test_two_gateways_share_nothing(machine):
    build(machine)
    first = (machine / "fake/OPNSENSE_ROOT_PASSWORD").read_text()
    certificate = (machine / "out/gateway.pem").read_text()
    shutil.rmtree(machine / "out")
    shutil.rmtree(machine / "fake/cd")

    build(machine)

    assert (machine / "fake/OPNSENSE_ROOT_PASSWORD").read_text() != first
    assert (machine / "out/gateway.pem").read_text() != certificate


def test_password_of_a_gateway_in_use_is_never_replaced(machine):
    (machine / "fake/names").write_text("OPNSENSE_ROOT_PASSWORD\n")

    result = build(machine)

    assert result.returncode == 1
    assert "OPNSENSE_ROOT_PASSWORD" in result.stderr
    assert not (machine / "out").exists()


def test_cd_whose_password_was_not_stored_is_not_kept(machine):
    (machine / "fake/full").touch()

    result = build(machine)

    assert result.returncode == 1
    assert not list((machine / "out").glob("*"))


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"address": "192.0.2.241"}, "must be another machine"),
        ({"address": "gw"}, "invalid IPv4Interface"),
        ({"address": "10.29.10.9/24", "router": "10.29.10.1"}, "overlaps the lab"),
        ({"address": "10.220.0.9/24", "router": "10.220.0.1"}, "overlaps the lab"),
        ({"router": "198.51.100.1"}, "must be another machine"),
        ({"router": "192.0.2.241"}, "must be another machine"),
        ({"hostname": "gw</hostname>"}, "is not a host name"),
        ({"domain": "example test"}, "is not a host name"),
        ({"admin-key": "/nowhere"}, "No such file"),
    ],
)
def test_settings_that_cannot_work_are_refused(machine, change, reason):
    result = build(machine, **change)

    assert result.returncode in {1, 2}
    assert reason in result.stderr
    assert "Traceback" not in result.stderr
    assert not (machine / "fake/OPNSENSE_ROOT_PASSWORD").exists()
