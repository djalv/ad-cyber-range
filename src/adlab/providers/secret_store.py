"""The controller's secret store: ``scripts/adlab-secrets.sh``, one file encrypted with age."""

from __future__ import annotations

import subprocess
from hashlib import sha256

from adlab.errors import ProviderError

COMMAND = "adlab-secrets"
TIMEOUT_SECONDS = 30


class AgeSecretStore:
    """Lists the names in the store and adds to it; it has no use for the values."""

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


def _run(*arguments: str, text: str = "") -> str:
    try:
        result = subprocess.run(  # noqa: S603  # fixed arguments, no shell
            [COMMAND, *arguments],
            input=text,
            capture_output=True,
            text=True,
            check=False,
            timeout=TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        msg = f"cannot run {COMMAND} {arguments[0]}: {type(exc).__name__}"
        raise ProviderError(msg) from None  # the exception may quote what was sent
    if result.returncode:
        msg = f"{COMMAND} {arguments[0]} failed: {result.stderr.strip()}"
        raise ProviderError(msg)
    return result.stdout
