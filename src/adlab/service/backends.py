"""The adapters an operation on a run uses."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from adlab.networking.opnsense import OpnsenseGateway
from adlab.networking.probe import SshProber
from adlab.providers.ansible import AnsibleConfigurator
from adlab.providers.proxmox import ProxmoxProvisioner
from adlab.settings import ANSIBLE_DIR, RUN_STACK_DIR

if TYPE_CHECKING:
    from adlab.engine.ports import AccessGateway, Configurator, Prober, Provisioner


@dataclass(frozen=True)
class Backend:
    """The adapters behind the engine's ports.

    Attributes:
        secrets: Their own credentials, which no log may show.
    """

    provisioner: Provisioner
    configurator: Configurator
    prober: Prober
    gateway: AccessGateway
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
        provisioner.secrets,
    )
