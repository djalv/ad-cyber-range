"""Phase logs: one owner-only file per phase of a run, with the run's secrets masked."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import TYPE_CHECKING, TextIO

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

MASK = "********"
LOG_SUFFIX = ".log"
PRIVATE_FILE = 0o600
PRIVATE_DIR = 0o700


class SecretMask:
    """Replaces known secrets in text; more can be added as the run learns them.

    It is the last line of defense: a secret should not reach a log in the first place
    (``no_log`` in Ansible, ``sensitive`` in Terraform).
    """

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        self._secrets: list[str] = []
        self.add(secrets)

    def add(self, secrets: Iterable[str]) -> None:
        """Mask more secrets from now on.

        Args:
            secrets: The values; empty ones are ignored.
        """
        known = {*self._secrets, *secrets} - {""}
        # The longest first: masking a part would leave the rest of the longer secret readable.
        self._secrets = sorted(known, key=len, reverse=True)

    def apply(self, text: str) -> str:
        """Mask every known secret in a text.

        Args:
            text: The text to clean.

        Returns:
            The text with ``********`` in place of each secret.
        """
        for secret in self._secrets:
            text = text.replace(secret, MASK)
        return text


class PhaseLog:
    """One phase's open log; :meth:`PhaseLogs.open` hands it out."""

    def __init__(self, stream: TextIO, mask: SecretMask) -> None:
        self._stream = stream
        self._mask = mask

    def write(self, text: str) -> None:
        """Append text, ending it with a line break if it has none.

        Args:
            text: One or more whole lines: a secret split over two calls would not be masked.
        """
        self._stream.write(self._mask.apply(text).rstrip("\n") + "\n")
        self._stream.flush()  # the operator follows a phase while it runs


class PhaseLogs:
    """The logs of one run, ``<directory>/<phase>.log``."""

    def __init__(self, directory: Path, mask: SecretMask) -> None:
        self.directory = directory
        self._mask = mask

    @contextmanager
    def open(self, phase: str) -> Iterator[PhaseLog]:
        """Open a phase's log; a phase that runs again adds to what it logged before.

        Args:
            phase: The phase's name.

        Yields:
            The log, open until the block ends.
        """
        self.directory.mkdir(mode=PRIVATE_DIR, exist_ok=True)
        path = self.directory / f"{phase}{LOG_SUFFIX}"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, PRIVATE_FILE)
        with os.fdopen(fd, "a", encoding="utf-8") as stream:
            yield PhaseLog(stream, self._mask)
