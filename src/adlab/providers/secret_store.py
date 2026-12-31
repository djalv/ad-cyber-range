"""The controller's secret store: ``scripts/adlab-secrets.sh``, one file encrypted with age."""

from __future__ import annotations

import subprocess
from hashlib import sha256

from adlab.errors import ProviderError

COMMAND = "adlab-secrets"
TIMEOUT_SECONDS = 30


INSTRUCTOR_KEY = "instructor"  # answer keys have one of their own, which opens nothing else


class AgeSecretStore:
    """Adds to the store and seals files; it has no use for the values."""

    def __init__(self, key: str = "") -> None:
        """Choose the key that seals.

        Args:
            key: Its name; empty for the store's own.
        """
        self._key = (key,) if key else ()

    def list_names(self) -> frozenset[str]:
        """List what the store holds.

        Returns:
            The names.

        Raises:
            ProviderError: If the store cannot be read.
        """
        return frozenset(_run("list").split())

    def save(self, name: str, value: str) -> None:
        """Store a secret, in place of the one by that name if there is one.

        Args:
            name: Its name.
            value: The secret; it goes through a pipe, where no other process can read it.

        Raises:
            ProviderError: If the store refuses it.
        """
        _run("set", name, text=f"{value}\n")

    def back_up(self, name: str, content: str) -> None:
        """Keep an encrypted copy of a configuration, next to the store.

        Args:
            name: What to call it; one that exists is never replaced.
            content: The configuration; it goes through a pipe too.

        Raises:
            ProviderError: If there is no copy that decrypts to the same.
        """
        digest = _run("backup", name, text=content).strip()
        if digest != sha256(content.encode()).hexdigest():
            msg = f"the backup {name} does not decrypt to what was sent"
            raise ProviderError(msg)

    def seal(self, content: bytes) -> bytes:
        """Encrypt something.

        Args:
            content: What to encrypt; it goes through a pipe.

        Returns:
            The ciphertext, for a file.

        Raises:
            ProviderError: If there is no key.
        """
        return _pipe("seal", *self._key, content=content)

    def unseal(self, sealed: bytes) -> bytes:
        """Decrypt what :meth:`seal` made.

        Args:
            sealed: The ciphertext.

        Returns:
            The content.

        Raises:
            ProviderError: If it was altered, or was made for another key.
        """
        return _pipe("unseal", *self._key, content=sealed)


def _run(*arguments: str, text: str = "") -> str:
    return _pipe(*arguments, content=text.encode()).decode()


def _pipe(*arguments: str, content: bytes) -> bytes:
    try:
        result = subprocess.run(  # noqa: S603  # fixed arguments, no shell
            [COMMAND, *arguments],
            input=content,
            capture_output=True,
            check=False,
            timeout=TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        msg = f"cannot run {COMMAND} {arguments[0]}: {type(exc).__name__}"
        raise ProviderError(msg) from None  # the exception may quote what was sent
    if result.returncode:
        msg = f"{COMMAND} {arguments[0]} failed: {result.stderr.decode(errors='replace').strip()}"
        raise ProviderError(msg)
    return result.stdout
