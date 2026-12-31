"""The secrets only the operator can bring, and their way into the secret store.

The installer makes the tokens of Proxmox itself. These come from somewhere else.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.networking.opnsense import KEY_VARIABLE, SECRET_VARIABLE
from adlab.providers.packer import PASSWORD_VARIABLE

if TYPE_CHECKING:
    from collections.abc import Mapping

    from adlab.engine.ports import SecretStore


@dataclass(frozen=True)
class OperatorSecret:
    """A secret an installation needs.

    Attributes:
        name: As the store and the environment call it.
        step: The step of the wizard that asks for it.
    """

    name: str
    label: str
    step: str


OPERATOR_SECRETS = (
    OperatorSecret(
        PASSWORD_VARIABLE,
        "Password for the image builds: make one up, nobody types it",
        "resources",
    ),
    OperatorSecret(KEY_VARIABLE, "Key of the gateway's API user, if there is one", "firewall"),
    OperatorSecret(SECRET_VARIABLE, "Its secret", "firewall"),
)


def list_missing_secrets(store: SecretStore) -> tuple[OperatorSecret, ...]:
    """List the secrets that are not in the store yet.

    Args:
        store: The store.

    Returns:
        The secrets, in the order of the wizard's steps.

    Raises:
        ProviderError: If the store cannot be read.
    """
    stored = store.list_names()
    return tuple(secret for secret in OPERATOR_SECRETS if secret.name not in stored)


def store_secrets(store: SecretStore, values: Mapping[str, str]) -> None:
    """Put what the operator typed in the store.

    Args:
        store: The store.
        values: The secrets by name; an empty one was not given, and is left out.

    Raises:
        ProviderError: If the store refuses one.
    """
    for name, value in values.items():
        if value:
            store.save(name, value)
