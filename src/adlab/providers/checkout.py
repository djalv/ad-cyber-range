"""The checkout the code runs from."""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

GIT_TIMEOUT_SECONDS = 30


def describe_commit(directory: Path) -> str:
    """Name the commit a directory is at.

    Args:
        directory: A directory of the checkout.

    Returns:
        The commit, marked if a file was changed since; empty if this is not a checkout.
    """
    command = ["git", "describe", "--always", "--dirty", "--exclude=*"]
    try:
        result = subprocess.run(  # noqa: S603  # fixed arguments, no shell
            command,
            cwd=directory,
            capture_output=True,
            text=True,
            check=True,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip()
