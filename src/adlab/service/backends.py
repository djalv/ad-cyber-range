"""The adapters an operation on a run uses."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from adlab.__about__ import __version__
from adlab.networking.controller import Controller
from adlab.networking.opnsense import OpnsenseGateway
from adlab.networking.probe import SshProber
from adlab.providers.alarm import SystemdAlarm
from adlab.providers.ansible import AnsibleConfigurator
from adlab.providers.checkout import describe_commit
from adlab.providers.proxmox import ProxmoxProvisioner, build_api
from adlab.providers.proxmox_survey import ProxmoxSurvey
from adlab.providers.secret_store import INSTRUCTOR_KEY, AgeSecretStore
from adlab.settings import ANSIBLE_DIR, REPO_ROOT, RUN_STACK_DIR

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from adlab.engine.ports import (
        AccessGateway,
        Alarm,
        Configurator,
        Prober,
        Provisioner,
        RunSurvey,
        Sealer,
    )


TOOLS = ("terraform", "ansible-playbook")


@dataclass(frozen=True)
class Backend:
    """The adapters behind the engine's ports.

    Attributes:
        sealer: Seals what is confidential in a run's directory.
        instructor: Seals a run's answer key, with a key of its own.
        versions: Asks for the version of the code and of each tool that is no adapter's pin.
        secrets: Their own credentials, which no log may show.
    """

    provisioner: Provisioner
    configurator: Configurator
    prober: Prober
    gateway: AccessGateway
    survey: RunSurvey
    sealer: Sealer
    instructor: Sealer
    alarm: Alarm
    versions: Callable[[], Mapping[str, str]] = dict
    secrets: tuple[str, ...] = field(default=(), repr=False)


def build_backend() -> Backend:
    """Build the installation's own adapters.

    Returns:
        The adapters.

    Raises:
        ProviderError: If their credentials are not in the environment.
    """
    provisioner = ProxmoxProvisioner.from_environment(RUN_STACK_DIR)
    return Backend(
        provisioner,
        AnsibleConfigurator(ANSIBLE_DIR),
        SshProber(),
        OpnsenseGateway.from_environment(),
        ProxmoxSurvey(build_api()),
        AgeSecretStore(),
        AgeSecretStore(INSTRUCTOR_KEY),
        SystemdAlarm(),
        _list_versions,
        provisioner.secrets,
    )


def _list_versions() -> dict[str, str]:
    found = {
        "adlab": __version__,
        "code": describe_commit(REPO_ROOT),
        **Controller().list_tools(TOOLS),
    }
    return {name: version for name, version in found.items() if version}
