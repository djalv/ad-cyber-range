"""What the controller itself knows of its network: its routes and its tunnel to the gateway."""

from __future__ import annotations

import json
import subprocess
import time
from ipaddress import IPv4Network
from typing import TYPE_CHECKING

from adlab.engine.ports import Route
from adlab.errors import ProviderError

if TYPE_CHECKING:
    from collections.abc import Callable

TUNNEL_INTERFACE = "wg-adlab"  # networking/wireguard/README.md
COMMAND_TIMEOUT_SECONDS = 10


class Controller:
    """Reads the network through ``ip`` and ``wg``; it changes nothing."""

    def __init__(self, now: Callable[[], float] = time.time) -> None:
        self._now = now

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


def _expand(destination: str) -> str:
    return "0.0.0.0/0" if destination == "default" else destination


def _run(*command: str) -> str:
    try:
        result = subprocess.run(  # noqa: S603  # fixed arguments, no shell
            command, capture_output=True, text=True, check=False, timeout=COMMAND_TIMEOUT_SECONDS
        )
    except (OSError, subprocess.SubprocessError) as exc:
        msg = f"cannot run {command[0]}: {exc}"
        raise ProviderError(msg) from exc
    if result.returncode:
        msg = f"{' '.join(command)} failed: {result.stderr.strip()}"
        raise ProviderError(msg)
    return result.stdout
