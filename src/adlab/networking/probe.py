"""Asks a containment probe, over SSH, what its segment can reach (gate G2, ADR-0028)."""

from __future__ import annotations

import re
import subprocess
import time
from typing import TYPE_CHECKING

from adlab.engine.ports import ProbeReport
from adlab.errors import HostsUnreachableError, ProviderError

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from ipaddress import IPv4Address
    from pathlib import Path

    from adlab.engine.ports import Packet

KEY_FILE = "key"
KNOWN_HOSTS_FILE = "known_hosts"
USER = "debian"  # the image's own account
SSH_OPTIONS = (
    "BatchMode=yes",
    "ConnectTimeout=3",
    "IdentitiesOnly=yes",
    "StrictHostKeyChecking=accept-new",  # it was created a moment ago and has no known key yet
)
SSH_CONNECTION_FAILED = 255
# A clone answers about 20 s after it starts.
BOOT_ATTEMPTS = 40
BOOT_RETRY_SECONDS = 3
COMMAND_TIMEOUT_SECONDS = 60

TRACEROUTE_FLAGS = {"tcp": "-T", "udp": "-U", "icmp": "-I"}
# One hop: the packets expire at the gateway. `-q 2`: one lost packet is not a silence.
SCRIPT_START = r"""
try() {
    number=$1; shift
    echo "packet $number $(sudo -n traceroute -n -q 2 -w 2 -f 1 -m 1 "$@" 2>&1 | tail -n 1)"
}
"""
# ff02::1 is every host, the probe itself included; ff02::2 is every router.
SCRIPT_END = r"""
ping -6 -n -q -c 1 -W 2 ff02::1%eth0 >/dev/null 2>&1 && echo "ipv6 working"
ping -6 -n -c 2 -w 3 ff02::2%eth0 2>/dev/null | sed -n 's/.*from \([^ ]*\): .*/ipv6-router \1/p'
ip -6 route show default | sed -n 's/.* via \([^ ]*\) .*/ipv6-router \1/p'
wait
"""
RESULT = re.compile(r"packet (?P<number>\d+) +1 +(?P<answers>(?:\*|\d+\.\d+\.\d+\.\d+).*)")
IPV6_WORKS = "ipv6 working"
IPV6_ROUTER = "ipv6-router "


class SshProber:
    """Drives the probes through ``ssh``, with a key of their own."""

    def create_key(self, directory: Path) -> str:
        """Create the key pair the next probes trust, replacing an earlier one.

        Args:
            directory: Where the private key stays.

        Returns:
            The public key.

        Raises:
            ProviderError: If it cannot be created.
        """
        path = directory / KEY_FILE
        path.unlink(missing_ok=True)
        (directory / KNOWN_HOSTS_FILE).unlink(missing_ok=True)
        options = ["-q", "-t", "ed25519", "-N", "", "-C", "adlab-probe"]
        result = _run(["ssh-keygen", *options, "-f", str(path)])
        if result.returncode:
            msg = f"cannot create the probes' key: {result.stderr.strip()}"
            raise ProviderError(msg)
        return path.with_suffix(".pub").read_text(encoding="utf-8").strip()

    def probe(
        self, address: IPv4Address, directory: Path, packets: Sequence[Packet]
    ) -> ProbeReport:
        """Send packets from a probe, waiting for it to boot first.

        Args:
            address: The probe's address.
            directory: Where its private key is.
            packets: What to send; none goes further than the gateway.

        Returns:
            What it saw. A packet it could not send is not among the answers.

        Raises:
            HostsUnreachableError: If the probe never answers.
            ProviderError: If it cannot do its work.
        """
        options = [f"UserKnownHostsFile={directory / KNOWN_HOSTS_FILE}", *SSH_OPTIONS]
        command = ["ssh", "-F", "none", "-i", str(directory / KEY_FILE)]
        command += [part for option in options for part in ("-o", option)]
        command += [f"{USER}@{address}", "bash -s"]
        script = "\n".join([SCRIPT_START, *_write_attempts(packets), SCRIPT_END])
        for _attempt in range(BOOT_ATTEMPTS):
            result = _run(command, script)
            if result.returncode == 0:
                return _parse_report(result.stdout, packets)
            if result.returncode != SSH_CONNECTION_FAILED:
                msg = f"the containment probe at {address} failed: {result.stderr.strip()}"
                raise ProviderError(msg)
            time.sleep(BOOT_RETRY_SECONDS)
        msg = f"the containment probe at {address} did not answer; is ADMIN_PATH on?"
        raise HostsUnreachableError(msg)


def _write_attempts(packets: Sequence[Packet]) -> Iterator[str]:
    for number, packet in enumerate(packets):
        port = "" if packet.port is None else f"-p {packet.port} "
        yield f"try {number} {TRACEROUTE_FLAGS[packet.protocol]} {port}{packet.address} &"


def _parse_report(output: str, packets: Sequence[Packet]) -> ProbeReport:
    lines = output.splitlines()
    results = (match for match in map(RESULT.fullmatch, lines) if match)
    # traceroute prints * for a packet nobody answered, and the answerer's address otherwise.
    answers = {
        packets[int(match["number"])]: bool(match["answers"].replace("*", "").strip())
        for match in results
    }
    routers = {line.removeprefix(IPV6_ROUTER) for line in lines if line.startswith(IPV6_ROUTER)}
    knows_ipv6 = IPV6_WORKS in lines or routers
    return ProbeReport(answers, tuple(sorted(routers)) if knows_ipv6 else None)


def _run(command: Sequence[str], text: str = "") -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(  # noqa: S603  # fixed arguments, no shell
            command,
            input=text,
            capture_output=True,
            text=True,
            check=False,
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        msg = f"{command[0]} failed: {exc}"
        raise ProviderError(msg) from exc
