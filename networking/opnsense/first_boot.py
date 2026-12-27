#!/usr/bin/env python3
"""Make a new gateway import its configuration at its first boot (plan day 51).

Run it on the Proxmox host, as root, right after the gateway's VM was started:

    first_boot.py /var/run/qemu-server/VMID.serial0

OPNsense waits 7 seconds on the serial console for somebody who wants to import a configuration.
This answers, and names the CD that build_media.py made. If nobody answers, OPNsense comes up with
the configuration of its image: a password everybody knows, and a DHCP server on 192.168.1.1. So
the VM's network cards stay unplugged until this script has succeeded.
"""

from __future__ import annotations

import argparse
import re
import socket
import sys
import time
from pathlib import Path

DEVICE = "cd0"
PROMPT = "start the configuration importer"
SELECT = "Select device to import from"
IMPORTED = "Restoring config.xml...done"
FAILED = r"could not be found|could not be mounted|No known partition layout"
UP = " (amd64) ***"  # the end of the banner, once everything has started
POLL_SECONDS = 0.2


class BootError(Exception):
    """The gateway does not have its configuration."""


class Console:
    """A serial console, read until something expected appears."""

    def __init__(self, path: Path, timeout: float) -> None:
        self._timeout = timeout
        self._seen = ""
        self._line = _connect(path, timeout)

    def wait_for(self, *texts: str) -> str:
        """Read until one of some texts appears.

        Args:
            texts: The texts.

        Returns:
            The one that appeared first.

        Raises:
            BootError: If a CD error, or nothing expected, appears in time.
        """
        pattern = re.compile("|".join([*map(re.escape, texts), FAILED]))
        deadline = time.monotonic() + self._timeout
        while (found := pattern.search(self._seen)) is None:
            left = deadline - time.monotonic()
            if left <= 0:
                msg = f"nothing on the console said {' or '.join(map(repr, texts))}"
                raise BootError(msg)
            self._line.settimeout(left)
            try:
                data = self._line.recv(4096)
            except TimeoutError:
                continue
            if not data:
                msg = "the console was closed, and nothing was imported"
                raise BootError(msg)
            self._seen += data.decode(errors="replace")
        if found[0] not in texts:
            msg = f"the CD cannot be used: {found[0]}"
            raise BootError(msg)
        return found[0]

    def send(self, text: str) -> None:
        """Type something.

        Args:
            text: The keys.
        """
        self._line.sendall(text.encode())


def main() -> int:
    """Drive the importer.

    Returns:
        The exit code.
    """
    parser = argparse.ArgumentParser(description="Import a new gateway's configuration.")
    parser.add_argument("socket", type=Path)
    parser.add_argument("--timeout", type=float, default=300, help="seconds to wait for each step")
    options = parser.parse_args()
    try:
        _import(Console(options.socket, options.timeout))
    except (BootError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        print("stop the VM and keep its network cards unplugged", file=sys.stderr)
        return 1
    print("imported: the gateway is up with its own configuration")
    return 0


def _import(console: Console) -> None:
    if console.wait_for(PROMPT, UP) == UP:
        msg = "the gateway started without importing anything"
        raise BootError(msg)
    console.send(" ")
    console.wait_for(SELECT)
    console.send(f"{DEVICE}\r")
    console.wait_for(IMPORTED)
    console.wait_for(UP)


def _connect(path: Path, timeout: float) -> socket.socket:
    line = socket.socket(socket.AF_UNIX)
    deadline = time.monotonic() + timeout
    while True:
        try:
            line.connect(str(path))
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(POLL_SECONDS)
        else:
            return line


if __name__ == "__main__":
    sys.exit(main())
