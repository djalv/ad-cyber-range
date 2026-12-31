"""Drives Packer, which builds the images on the provider (``packer/``)."""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import TYPE_CHECKING

from adlab.engine.installer import BUILDER_TOKEN
from adlab.engine.ports import Stage
from adlab.errors import ProviderError
from adlab.providers.processes import run_long

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from adlab.engine.ports import ImageBuild, Log

PROGRAMS = ("packer", "xorriso")  # xorriso writes the CD with the answer file
TOKEN_VARIABLE = "PROXMOX_TOKEN"  # noqa: S105  # a variable's name, not a token
PASSWORD_VARIABLE = "WINDOWS_BUILD_PASSWORD"  # noqa: S105  # the same
CREDENTIALS = (TOKEN_VARIABLE, PASSWORD_VARIABLE)
TIMEOUT_SECONDS = 3 * 3600.0  # Windows Update alone may take more than an hour
GIT_TIMEOUT_SECONDS = 30


class Packer:
    """Builds with the ``packer@pve!packer`` token and the build password of the secret store."""

    def __init__(self, definitions: Path, endpoint: str) -> None:
        self._definitions = definitions
        self._endpoint = endpoint

    def list_obstacles(self) -> tuple[str, ...]:
        """Say what is missing on this machine to build anything.

        Returns:
            One sentence for each program or credential; nothing if it is ready.
        """
        programs = (f"{name} is not installed" for name in PROGRAMS if not shutil.which(name))
        credentials = (f"{name} is not set" for name in CREDENTIALS if not os.environ.get(name))
        return (*programs, *credentials)

    def list_secrets(self) -> tuple[str, ...]:
        """List the credentials of the builds.

        Returns:
            The values, which no log may show.
        """
        return tuple(value for name in CREDENTIALS if (value := os.environ.get(name)))

    def get_commit(self) -> str:
        """Name the commit of the definitions.

        Returns:
            The commit, marked if a file was changed since; empty if this is not a checkout.
        """
        command = ["git", "describe", "--always", "--dirty", "--exclude=*"]
        try:
            result = subprocess.run(  # noqa: S603  # fixed arguments, no shell
                command,
                cwd=self._definitions,
                capture_output=True,
                text=True,
                check=True,
                timeout=GIT_TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.SubprocessError):
            return ""
        return result.stdout.strip()

    def build(self, build: ImageBuild, log: Log) -> None:
        """Build an image; Packer destroys what it made if it fails or is interrupted.

        Args:
            build: What to build. A base replaces the one there is, and a release never does.
            log: Where Packer's output goes.

        Raises:
            ProviderError: If Packer is missing, fails or takes too long.
        """
        replace = ["-force"] if build.stage is Stage.BASE else []
        variables = [f"-var={name}={value}" for name, value in build.variables.items()]
        options = ["-color=false", "-timestamp-ui", f"-only={build.stage}.*", *replace, *variables]
        self._run(build, ["init", "."], log)
        self._run(build, ["build", *options, "."], log)

    def _run(self, build: ImageBuild, arguments: Sequence[str], log: Log) -> None:
        environment = {
            **os.environ,
            "PROXMOX_URL": f"{self._endpoint}/api2/json",
            "PROXMOX_USERNAME": BUILDER_TOKEN,
            "PKR_VAR_build_password": os.environ.get(PASSWORD_VARIABLE, ""),
            "CHECKPOINT_DISABLE": "1",  # it asks HashiCorp for news otherwise
        }
        executable = shutil.which("packer")
        if executable is None:
            msg = "packer is not on PATH; build on the controller"
            raise ProviderError(msg)
        directory = self._definitions / build.directory
        command = [executable, *arguments]
        if run_long(command, environment, log.write, TIMEOUT_SECONDS, directory):
            msg = f"packer {arguments[0]} failed for {build.directory}, {build.stage}"
            raise ProviderError(msg)
