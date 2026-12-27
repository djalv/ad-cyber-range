"""Use case: prepare the provider from an approved plan (``adlab install``, ADR-0034)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, replace
from typing import TYPE_CHECKING

from adlab.discovery.proxmox import ProxmoxDiscovery
from adlab.engine.installer import USERS, Action, Change, Item, Kind, compare, list_wanted
from adlab.engine.runs import RunRegistry
from adlab.errors import InstallationError, ProviderError
from adlab.networking.controller import Controller
from adlab.preflight import Check, Verdict
from adlab.providers.proxmox_admin import ProxmoxAdministrator
from adlab.providers.proxmox_api import ProxmoxApi
from adlab.providers.secret_store import AgeSecretStore
from adlab.service.scenarios import load_installation
from adlab.service.wizard import choose_node, choose_provider, choose_resources
from adlab.settings import installation_path, runs_dir

if TYPE_CHECKING:
    from collections.abc import Iterable

    from adlab.engine.ports import (
        ControllerSurvey,
        HostAdministrator,
        HostDiscovery,
        HostNode,
        SecretStore,
    )

PLAN_ID_LENGTH = 12
# Without these there is no host to install on; the rest is only told, or is what the plan makes.
REQUIRED_CHECKS = frozenset({"topology", "node", "storage"})
# The secret, as the tool that reads it from the environment expects it.
SECRET_FORMATS = {
    "PROXMOX_VE_API_TOKEN": "{token}={secret}",  # Terraform and the engine
    "PROXMOX_TOKEN": "{secret}",  # Packer, which reads the token's name apart
}


@dataclass(frozen=True)
class InstallerTools:
    """What an installation reads and changes, with an administrator's credentials."""

    administrator: HostAdministrator
    discovery: HostDiscovery
    controller: ControllerSurvey
    store: SecretStore


@dataclass(frozen=True)
class InstallationPlan:
    """What would be done to a host.

    Attributes:
        plan_id: Changes when anything below does, except the checks.
        blockers: Why it may not be applied.
        notes: What the operator should know, and nobody will change.
        checks: What the host is fit for.
    """

    plan_id: str
    installation_id: str
    endpoint: str
    changes: tuple[Change, ...]
    blockers: tuple[str, ...]
    notes: tuple[str, ...]
    checks: tuple[Check, ...]

    @property
    def is_applicable(self) -> bool:
        """Whether there is something the installer can do, and nothing against it."""
        by_hand = Action.BY_HAND
        return not self.blockers and any(change.action is not by_hand for change in self.changes)


def open_installer(user: str, secret: str) -> InstallerTools:
    """Sign in to the installation's host as an administrator.

    Args:
        user: An account such as ``root@pam``, or an API token as ``USER@REALM!TOKEN``.
        secret: Its password, or the token's secret. It is not kept.

    Returns:
        What the installer uses.

    Raises:
        InstallationError: If there is no valid installation file.
        ProviderError: If the host does not accept them.
    """
    target = load_installation(installation_path()).deployment.targets[0]
    api = ProxmoxApi.sign_in(target.endpoint, user, secret)
    return InstallerTools(
        administrator=ProxmoxAdministrator(api),
        discovery=ProxmoxDiscovery(api),
        controller=Controller(),
        store=AgeSecretStore(),
    )


def plan_installation(tools: InstallerTools) -> InstallationPlan:
    """Compare the host with what the installation file needs; change nothing.

    Args:
        tools: What to read it with.

    Returns:
        The plan; without changes, the host is ready.

    Raises:
        InstallationError: If there is no valid installation file.
        ProviderError: If the host or the secret store cannot be read.
    """
    installation = load_installation(installation_path())
    target = installation.deployment.targets[0]
    host = tools.discovery.describe_host()
    step = choose_node(host, tools.controller)
    checks = (
        *choose_provider(host).checks,
        *(check for check in step.checks if check.name != "pool"),  # the plan makes it
        *choose_resources(host, step.choice).checks,
    )
    blockers = [
        f"{check.name}: {check.detail}"
        for check in checks
        if check.name in REQUIRED_CHECKS and check.verdict is not Verdict.PASS
    ]
    if step.choice and step.choice.name != target.node:
        blockers.append(f"the installation is on {target.node}, and this is {step.choice.name}")
    wanted = list_wanted(target.node, target.storage)
    found = _list_found(wanted, tools, step.choice)
    result = compare(wanted, found, installation.installation_id)
    blockers += result.blockers
    content = (
        installation.installation_id,
        host.endpoint,
        [asdict(change) for change in result.changes],
        blockers,
        result.notes,
    )
    digest = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
    return InstallationPlan(
        plan_id=digest[:PLAN_ID_LENGTH],
        installation_id=installation.installation_id,
        endpoint=host.endpoint,
        changes=result.changes,
        blockers=tuple(blockers),
        notes=result.notes,
        checks=checks,
    )


def apply_installation(plan_id: str, tools: InstallerTools) -> InstallationPlan:
    """Do what an approved plan says, and nothing else.

    Args:
        plan_id: The plan somebody approved.
        tools: What to change the host with.

    Returns:
        What is left: only what has to be done by hand.

    Raises:
        InstallationError: If the plan is another one now, or something forbids it.
        ProviderError: If the host or the store refuses a change. What was done stays, and the next
            plan holds only the rest.
        RunLockedError: If another operation is under way.
    """
    with RunRegistry(runs_dir()).writing():
        plan = plan_installation(tools)
        if plan.plan_id != plan_id:
            msg = f"{plan_id} is not the plan any more: look at it again (adlab install --plan)"
            raise InstallationError(msg)
        if plan.blockers:
            raise InstallationError("; ".join(plan.blockers))
        for change in plan.changes:
            if change.action is not Action.BY_HAND:
                _apply(change, tools)
        left = plan_installation(tools)
    if left.is_applicable:
        names = [c.wanted.name for c in left.changes if c.action is not Action.BY_HAND]
        msg = f"the host accepted every change, but these are still missing: {', '.join(names)}"
        raise ProviderError(msg)
    return left


def _apply(change: Change, tools: InstallerTools) -> None:
    secret = tools.administrator.apply(change)
    if secret is not None:
        name = change.wanted.values["secret"]
        value = SECRET_FORMATS[name].format(token=change.wanted.name, secret=secret)
        tools.store.save(name, value)


def _list_found(
    wanted: Iterable[Item], tools: InstallerTools, node: HostNode | None
) -> tuple[Item, ...]:
    stored = tools.store.list_names()
    secrets = {
        item.name: item.values["secret"]
        for item in wanted
        if item.kind is Kind.TOKEN and item.values["secret"] in stored
    }
    items = (
        replace(item, values={**item.values, "secret": secrets.get(item.name, "")})
        if item.kind is Kind.TOKEN
        else item
        for item in tools.administrator.list_items(USERS)
    )
    bridges = (
        Item(
            Kind.BRIDGE,
            bridge.name,
            {
                "addresses": ", ".join(bridge.addresses),
                "ports": ", ".join(bridge.ports),
                "vlan aware": "yes" if bridge.is_vlan_aware else "no",
            },
        )
        for bridge in (node.bridges if node else ())
    )
    return (*items, *bridges)
