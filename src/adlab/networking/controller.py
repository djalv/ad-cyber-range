"""What the controller knows of itself: its network, its tunnel to the gateway and its tools."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import time
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from typing import TYPE_CHECKING

from adlab.engine.ports import Route, Uplink
from adlab.errors import ProviderError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

TUNNEL_INTERFACE = "wg-adlab"  # networking/wireguard/README.md
COMMAND_TIMEOUT_SECONDS = 10
RESOLV_CONF = Path("/etc/resolv.conf")
OUTSIDE = "192.0.2.1"  # a documentation address: the question is only which way it would go
VERSION = re.compile(r"\d+(?:\.\d+)+")
VERSION_ARGUMENTS = {
    "terraform": "version",
    "ansible-playbook": "--version",
    "age": "--version",
    "wg": "--version",
}


class Controller:
    """Asks ``ip``, ``wg``, the resolver and the tools themselves; it changes nothing."""

    def __init__(
        self, now: Callable[[], float] = time.time, resolv_conf: Path = RESOLV_CONF
    ) -> None:
        self._now = now
        self._resolv_conf = resolv_conf

    def list_routes(self) -> tuple[Route, ...]:
        """List the IPv4 routes of the main table.

        Returns:
            The routes; one that only refuses traffic leads nowhere and is left out.

        Raises:
            ProviderError: If they cannot be read.
        """
        output = _run("ip", "-json", "-4", "route", "show")
        try:
            return tuple(
                Route(IPv4Network(_expand(entry["dst"])), entry["dev"])
                for entry in json.loads(output)
                if "dev" in entry
            )
        except (ValueError, KeyError, TypeError) as exc:
            msg = "ip gave an unexpected answer"
            raise ProviderError(msg) from exc

    def get_handshake_age(self) -> float | None:
        """Tell how long ago the gateway last answered the controller's tunnel.

        Returns:
            Seconds; ``None`` if it never did.

        Raises:
            ProviderError: If the tunnel cannot be read.
        """
        fields = _run("wg", "show", TUNNEL_INTERFACE, "latest-handshakes").split()
        try:
            last = int(fields[-1]) if fields else 0
        except ValueError as exc:
            msg = "wg gave an unexpected answer"
            raise ProviderError(msg) from exc
        return self._now() - last if last else None

    def get_uplink(self) -> Uplink:
        """Find the controller's way out, without sending anything.

        Returns:
            Its own address there and the router's.

        Raises:
            ProviderError: If there is none or it cannot be read.
        """
        output = _run("ip", "-json", "-4", "route", "get", OUTSIDE)
        try:
            (route,) = json.loads(output)
            return Uplink(IPv4Address(route["prefsrc"]), IPv4Address(route["gateway"]))
        except KeyError as exc:
            msg = "the controller has no default route"
            raise ProviderError(msg) from exc
        except (ValueError, TypeError) as exc:
            msg = "ip gave an unexpected answer"
            raise ProviderError(msg) from exc

    def get_gateway_address(self) -> IPv4Address:
        """Find the address the controller's tunnel goes to.

        Returns:
            The gateway's address on the outside.

        Raises:
            ProviderError: If the tunnel cannot be read or has no peer with an address.
        """
        output = _run("wg", "show", TUNNEL_INTERFACE, "endpoints")
        try:
            return IPv4Address(output.split()[-1].rpartition(":")[0])
        except (IndexError, ValueError) as exc:
            msg = f"{TUNNEL_INTERFACE} has no address for the gateway"
            raise ProviderError(msg) from exc

    def resolve(self, host_name: str) -> IPv4Address:
        """Look a name up the way every program here does.

        Args:
            host_name: The name, or an address, which stays as it is.

        Returns:
            Its first IPv4 address.

        Raises:
            ProviderError: If it has none.
        """
        try:
            found = socket.getaddrinfo(host_name, None, socket.AF_INET, socket.SOCK_STREAM)
        except OSError as exc:
            msg = f"cannot resolve {host_name}: {exc}"
            raise ProviderError(msg) from exc
        return IPv4Address(found[0][4][0])

    def list_resolvers(self) -> tuple[str, ...]:
        """List the DNS servers of the system.

        Returns:
            Their addresses, in the order they are asked.

        Raises:
            ProviderError: If the system's file cannot be read.
        """
        try:
            lines = self._resolv_conf.read_text(encoding="utf-8").splitlines()
        except (OSError, ValueError) as exc:
            msg = f"cannot read {self._resolv_conf}: {exc}"
            raise ProviderError(msg) from exc
        fields = [line.split() for line in lines]
        return tuple(words[1] for words in fields if len(words) > 1 and words[0] == "nameserver")

    def list_tools(self, names: Iterable[str]) -> dict[str, str | None]:
        """Ask each tool for its version.

        Args:
            names: The commands.

        Returns:
            The versions: empty if a tool does not say, ``None`` if it is not installed.

        Raises:
            ProviderError: If a tool that is there does not run.
        """
        return {name: _find_version(name) for name in names}


def _expand(destination: str) -> str:
    return "0.0.0.0/0" if destination == "default" else destination


def _find_version(name: str) -> str | None:
    if shutil.which(name) is None:
        return None
    if name not in VERSION_ARGUMENTS:
        return ""
    found = VERSION.search(_run(name, VERSION_ARGUMENTS[name]).partition("\n")[0])
    return found[0] if found else ""


def _run(*command: str) -> str:
    # Terraform would ask the Internet for a newer version of itself.
    environment = {**os.environ, "CHECKPOINT_DISABLE": "1"}
    try:
        result = subprocess.run(  # noqa: S603  # fixed arguments, no shell
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=COMMAND_TIMEOUT_SECONDS,
            env=environment,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        msg = f"cannot run {command[0]}: {exc}"
        raise ProviderError(msg) from exc
    if result.returncode:
        msg = f"{' '.join(command)} failed: {result.stderr.strip()}"
        raise ProviderError(msg)
    return result.stdout
