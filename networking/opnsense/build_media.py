#!/usr/bin/env python3
r"""Build the CD with a new gateway's first configuration (plan day 51, ADR-0023).

Run it on the controller. It makes everything that must differ between two installations: the root
password, the web UI's certificate and the SSH host keys. The password goes to the secret store and
only its hash to the CD. The directory gets three files:

    gateway-config.iso  what OPNsense imports at its first boot; it holds private keys, so
                        delete every copy once the gateway answers
    gateway.pem         the certificate, for OPNSENSE_CERTIFICATE
    known_hosts         the SSH host keys, so that the first connection is already verified

Example:
    networking/opnsense/build_media.py --address 192.168.1.241/24 --router 192.168.1.1 \
        --hostname opnsense --domain neto-lab.lan --admin-key ~/.ssh/id_ed25519.pub ~/gateway
"""

from __future__ import annotations

import argparse
import base64
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import uuid
from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from pathlib import Path
from string import Template
from xml.sax.saxutils import escape

TEMPLATE = Path(__file__).with_name("config.template.xml")
SECRET = "OPNSENSE_ROOT_PASSWORD"  # noqa: S105  # its name in the store
LAB_NETWORKS = (IPv4Network("10.29.0.0/16"), IPv4Network("10.220.0.0/24"))
CERTIFICATE_DAYS = "825"
# All three: if one is missing, OPNsense makes new ones.
HOST_KEYS = {"rsa": "3072", "ecdsa": "256", "ed25519": "256"}
NAME = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*")


class MediaError(Exception):
    """The CD cannot be built; the message says why, without any secret."""


def main() -> int:
    """Build the CD.

    Returns:
        The exit code.
    """
    os.umask(0o077)
    options = _parse_arguments()
    try:
        _check(options)
        with tempfile.TemporaryDirectory() as directory:
            password = secrets.token_urlsafe(24)
            _build(options, password, Path(directory))
            _run("adlab-secrets", "set", SECRET, text=f"{password}\n")
            options.directory.mkdir(parents=True, exist_ok=True)
            for file in ("gateway-config.iso", "gateway.pem", "known_hosts"):
                shutil.move(Path(directory) / file, options.directory / file)
    except (MediaError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"{options.directory}: ready; the root password is in the store as {SECRET}")
    return 0


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a new gateway's configuration CD.")
    parser.add_argument("--address", type=IPv4Interface, required=True, help="WAN, as IP/PREFIX")
    parser.add_argument("--router", type=IPv4Address, required=True)
    parser.add_argument("--hostname", required=True)
    parser.add_argument("--domain", required=True)
    parser.add_argument(
        "--admin-key", type=Path, required=True, action="append", help="may be given again"
    )
    parser.add_argument("directory", type=Path)
    return parser.parse_args()


def _check(options: argparse.Namespace) -> None:
    address, router = options.address, options.router
    if router not in address.network or router == address.ip:
        msg = f"the router {router} must be another machine of {address.network}"
        raise MediaError(msg)
    if any(address.network.overlaps(network) for network in LAB_NETWORKS):
        msg = f"{address.network} overlaps the lab or its VPN"
        raise MediaError(msg)
    for name in (options.hostname, options.domain):
        if not NAME.fullmatch(name):
            msg = f"{name!r} is not a host name"
            raise MediaError(msg)
    if SECRET in _run("adlab-secrets", "list").split():
        msg = f"the store already has {SECRET}: it may be the password of a gateway in use"
        raise MediaError(msg)


def _build(options: argparse.Namespace, password: str, directory: Path) -> None:
    conf = directory / "cd/conf"
    (conf / "sshd").mkdir(parents=True)
    host = str(options.address.ip)
    known = [_make_host_key(conf / "sshd", kind, size) for kind, size in HOST_KEYS.items()]
    (directory / "known_hosts").write_text("".join(f"{host} {key}\n" for key in known))
    key = _make_certificate(directory / "gateway.pem", f"{options.hostname}.{options.domain}", host)
    values = {
        "hostname": options.hostname,
        "domain": options.domain,
        "address": host,
        "prefix": str(options.address.network.prefixlen),
        "router": str(options.router),
        "password_hash": _run("openssl", "passwd", "-6", "-stdin", text=password).strip(),
        "admin_keys": _encode("".join(f"{p.read_text().strip()}\n" for p in options.admin_key)),
        "cert_id": secrets.token_hex(7)[:13],
        "certificate": _encode((directory / "gateway.pem").read_text()),
        "certificate_key": _encode(key),
        **{name: str(uuid.uuid4()) for name in ("gateway", "vlan10", "vlan20", "vlan30")},
    }
    template = Template(TEMPLATE.read_text())
    text = template.substitute({name: escape(value) for name, value in values.items()})
    (conf / "config.xml").write_text(text)
    iso = directory / "gateway-config.iso"
    # -R keeps the file modes: OPNsense copies them.
    _run("xorriso", "-as", "mkisofs", "-quiet", "-R", "-o", str(iso), str(directory / "cd"))


def _make_host_key(directory: Path, kind: str, size: str) -> str:
    file = directory / f"ssh_host_{kind}_key"
    _run("ssh-keygen", "-q", "-t", kind, "-b", size, "-N", "", "-C", "gateway", "-f", str(file))
    return " ".join(file.with_suffix(".pub").read_text().split()[:2])


def _make_certificate(file: Path, name: str, address: str) -> str:
    key = _run("openssl", "genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256")
    request = ("openssl", "req", "-x509", "-key", "/dev/stdin", "-days", CERTIFICATE_DAYS)
    names = f"subjectAltName=DNS:{name},IP:{address}"
    file.write_text(_run(*request, "-subj", f"/CN={name}", "-addext", names, text=key))
    return key


def _encode(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


def _run(*command: str, text: str = "") -> str:
    try:
        result = subprocess.run(  # noqa: S603  # fixed programs, no shell
            command, input=text, capture_output=True, text=True, check=False, timeout=60
        )
    except (OSError, subprocess.SubprocessError) as exc:
        msg = f"cannot run {command[0]}: {type(exc).__name__}"
        raise MediaError(msg) from None  # the exception may quote what was sent
    if result.returncode:
        msg = f"{command[0]} {command[1]} failed: {result.stderr.strip()}"
        raise MediaError(msg)
    return result.stdout


if __name__ == "__main__":
    sys.exit(main())
