"""Use case: prepare the provider from an approved plan (``adlab install``, ADR-0034)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, replace
from typing import TYPE_CHECKING

from adlab.discovery.proxmox import ProxmoxDiscovery
from adlab.engine.installer import (
    BUILDER_TOKEN,
    USERS,
    Action,
    Change,
    Comparison,
    Item,
    Kind,
    compare,
    list_wanted,
)
from adlab.engine.runs import RunRegistry
from adlab.errors import InstallationError, ProviderError
from adlab.networking.controller import Controller
from adlab.preflight import Check, Verdict
from adlab.providers.packer import Packer
from adlab.providers.proxmox_admin import ProxmoxAdministrator
from adlab.providers.proxmox_api import ProxmoxApi
from adlab.providers.proxmox_images import ProxmoxImages
from adlab.providers.secret_store import AgeSecretStore
from adlab.service.images import ImageWorkshop
from adlab.service.journal import PLATFORM, Entry, Outcome, Phase, make_entry
from adlab.service.scenarios import load_installation
from adlab.service.wizard import choose_node, choose_provider, choose_resources
from adlab.settings import PACKER_DIR, installation_path, runs_dir

if TYPE_CHECKING:
    from collections.abc import Iterable
    from contextlib import AbstractContextManager

    from adlab.engine.ports import (
        ControllerSurvey,
        HostAdministrator,
        HostDiscovery,
        HostNode,
        ImageBuilder,
        ImageHost,
        SecretStore,
    )
    from adlab.models import Installation
    from adlab.service.steps import StepListener

PLAN_ID_LENGTH = 12
NOTHING = Comparison((), (), ())
BRIDGE_GUIDE = "docs/guides/proxmox-host.md, The lab bridge"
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
    image_host: ImageHost
    image_builder: ImageBuilder


@dataclass(frozen=True)
class InstallationPlan:
    """What would be done to a host, or to the gateway.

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

    @property
    def licenses(self) -> tuple[str, ...]:
        """The terms the operator has to accept, because a build uses the media they are for."""
        terms = (
            change.wanted.values.get("license")
            for change in self.changes
            if change.wanted.kind is Kind.IMAGE and change.action is Action.CREATE
        )
        return tuple(dict.fromkeys(term for term in terms if term))


def make_plan(
    installation_id: str, endpoint: str, result: Comparison, checks: tuple[Check, ...] = ()
) -> InstallationPlan:
    """Make a plan that somebody can approve, by an id that follows everything it says.

    Args:
        installation_id: The installation.
        endpoint: What would be changed.
        result: The differences, with everything that blocks them.
        checks: What the host is fit for; the id does not follow them.

    Returns:
        The plan.
    """
    changes = [asdict(change) for change in result.changes]
    content = (installation_id, endpoint, changes, result.blockers, result.notes)
    digest = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
    return InstallationPlan(
        plan_id=digest[:PLAN_ID_LENGTH],
        installation_id=installation_id,
        endpoint=endpoint,
        changes=result.changes,
        blockers=result.blockers,
        notes=result.notes,
        checks=checks,
    )


def require_approved(plan: InstallationPlan, plan_id: str, command: str) -> None:
    """Refuse to go on unless a plan is the one that was approved and nothing is against it.

    Args:
        plan: The plan, made again just now.
        plan_id: The one that somebody approved.
        command: The command that shows it.

    Raises:
        InstallationError: If it is another one, or something forbids it.
    """
    if plan.plan_id != plan_id:
        msg = f"{plan_id} is not the plan any more: look at it again ({command} --plan)"
        raise InstallationError(msg)
    if plan.blockers:
        raise InstallationError("; ".join(plan.blockers))


def open_installer(user: str, secret: str, endpoint: str = "") -> InstallerTools:
    """Sign in to the installation's host as an administrator.

    Args:
        user: An account such as ``root@pam``, or an API token as ``USER@REALM!TOKEN``.
        secret: Its password, or the token's secret. It is not kept.
        endpoint: The host, while there is no installation file yet; the file's one if empty.

    Returns:
        What the installer uses.

    Raises:
        InstallationError: If there is no valid installation file.
        ProviderError: If the host does not accept them.
    """
    if not endpoint:
        endpoint = load_installation(installation_path()).deployment.targets[0].endpoint
    api = ProxmoxApi.sign_in(endpoint, user, secret)
    return InstallerTools(
        administrator=ProxmoxAdministrator(api),
        discovery=ProxmoxDiscovery(api),
        controller=Controller(),
        store=AgeSecretStore(),
        image_host=ProxmoxImages(api),
        image_builder=Packer(PACKER_DIR, endpoint),
    )


def describe_change(change: Change) -> tuple[str, ...]:
    """Say what a change means for the operator, beyond its action, kind and name.

    Args:
        change: One change of a plan.

    Returns:
        One sentence for each thing to know; nothing if the name says it all.
    """
    action, wanted, found = change.action, change.wanted, change.found
    if wanted.kind is Kind.IMAGE and action is not Action.ADOPT:
        return tuple(f"{key}: {value}" for key, value in wanted.values.items())
    if action is Action.BY_HAND:
        return (f"run scripts/lab-bridge.sh on the node, see {BRIDGE_GUIDE}",)
    if wanted.kind is Kind.ROLE and found is None:
        return (wanted.values["privs"].replace(",", ", "),)
    if found is None or action is Action.ADOPT:
        return ()
    lines = [
        f"{key}: {found.values.get(key) or 'none'} -> {value or 'none'}"
        for key, value in wanted.values.items()
        if found.values.get(key) != value and key != "secret"
    ]
    if change.is_new_secret:
        lines.append("gets a new secret: the one in use now, if any, stops working")
    return tuple(lines)


def plan_installation(tools: InstallerTools) -> InstallationPlan:
    """Compare the host with what the installation file needs; change nothing.

    Args:
        tools: What to read it with.

    Returns:
        The plan; without changes, the host is ready.

    Raises:
        ImageError: If the image catalog cannot be read.
        InstallationError: If there is no valid installation file.
        ProviderError: If the host or the secret store cannot be read.
    """
    return compare_host(tools, Comparison(list_unfinished_work(), (), ()))


def compare_host(
    tools: InstallerTools, others: Comparison = NOTHING, *, has_new_token: bool = False
) -> InstallationPlan:
    """Make the plan of an installation; change nothing.

    Args:
        tools: What to read the host with.
        others: What the same plan does before it touches the host, and what is against it.
        has_new_token: Whether the builder's token got a secret that this process does not have.

    Returns:
        The plan.

    Raises:
        ImageError: If the image catalog cannot be read.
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
    found = list_found(wanted, tools, step.choice)
    result = compare(wanted, found, installation.installation_id)
    workshop = _open_workshop(installation, tools)
    has_new_token = has_new_token or _renews_builder_token(result.changes)
    images, notes = (
        ((), ()) if blockers else workshop.plan(step.choice, has_new_token=has_new_token)
    )
    result = replace(
        result,
        changes=(*others.changes, *result.changes, *images),
        blockers=(*others.blockers, *blockers, *result.blockers),
        notes=(*result.notes, *notes),
    )
    return make_plan(installation.installation_id, host.endpoint, result, checks)


def apply_installation(
    plan_id: str,
    tools: InstallerTools,
    *,
    accepts_licenses: bool = False,
    on_step: StepListener | None = None,
) -> InstallationPlan:
    """Do what an approved plan says, and nothing else.

    Args:
        plan_id: The plan somebody approved.
        tools: What to change the host with.
        accepts_licenses: Whether the operator accepts the license terms of the plan.
        on_step: Called with a release and the name of each step of its build that starts.

    Returns:
        What is left: what has to be done by hand, and an image that nothing holds up any more.

    Raises:
        InstallationError: If the plan is another one now, something forbids it, or it stopped
            half-way. What was done stays, the next plan holds only the rest, and nobody is let
            into the lab until one ends.
        ProviderError: If the host cannot be read.
        RunLockedError: If another operation is under way.
    """
    with RunRegistry(runs_dir()).writing():
        plan = plan_installation(tools)
        require_approved(plan, plan_id, "adlab install")
        require_licenses(plan, is_accepted=accepts_licenses)
        return prepare_host(plan, tools, "install", on_step)


def require_licenses(plan: InstallationPlan, *, is_accepted: bool) -> None:
    """Refuse to go on unless the terms of a plan's media were accepted.

    Args:
        plan: The plan.
        is_accepted: Whether the operator accepted them.

    Raises:
        InstallationError: If a build needs terms that nobody accepted.
    """
    if plan.licenses and not is_accepted:
        msg = f"the license terms were not accepted: {'; '.join(plan.licenses)}"
        raise InstallationError(msg)


def list_run_blockers() -> tuple[str, ...]:
    """Say why the platform may not change under its runs.

    Returns:
        The run to destroy first; nothing if there is none.

    Raises:
        RunError: If a run's record is unusable.
    """
    active = RunRegistry(runs_dir()).find_active()
    return () if active is None else (f"destroy the run {active.run_id} first",)


def list_unfinished_work() -> tuple[Change, ...]:
    """Say whether the last change of the provider ended, as a line of the next plan.

    Whoever approves a plan with it has the whole host verified, even if nothing else is missing.

    Returns:
        The line; nothing if the last change ended.

    Raises:
        ProviderError: If the record of the changes cannot be read.
    """
    unfinished = PLATFORM.find_unfinished()
    if not unfinished:
        return ()
    last = unfinished[-1]
    wanted = Item(Kind.RECORD, f"adlab {last.command}", {"state": "verified"})
    found = replace(wanted, values={"state": f"stopped in {last.phase.value}"})
    return (Change(Action.CHANGE, wanted, found),)


def prepare_host(
    plan: InstallationPlan,
    tools: InstallerTools,
    command: str,
    on_step: StepListener | None = None,
) -> InstallationPlan:
    """Do what an approved plan says on the host, phase by phase, and read it back.

    Args:
        plan: The plan; the caller holds the installation lock.
        tools: What to change the host with.
        command: The command that applies it, for the record.
        on_step: Called with a release and the name of each step of its build that starts.

    Returns:
        What is left.

    Raises:
        InstallationError: If a phase failed. Nobody is let into the lab until another plan ends.
    """

    def phase(step: Phase) -> AbstractContextManager[None]:
        return PLATFORM.phase(make_entry(plan.plan_id, step, command=command))

    with phase(Phase.HOST):
        for change in plan.changes:
            if change.action is not Action.BY_HAND and change.wanted.kind not in {
                Kind.IMAGE,
                Kind.RECORD,
            }:
                _apply(change, tools, make_entry(plan.plan_id, Phase.SECRET, command=command))
    with phase(Phase.IMAGES):
        installation = load_installation(installation_path())
        _open_workshop(installation, tools).make(plan.changes, on_step)
    with phase(Phase.VERIFICATION):
        left = compare_host(tools, has_new_token=_renews_builder_token(plan.changes))
        planned = {c.wanted.name for c in plan.changes if c.action is not Action.BY_HAND}
        names = [c.wanted.name for c in left.changes if c.wanted.name in planned]
        if names:
            msg = f"the host accepted every change, but these are still missing: {', '.join(names)}"
            raise ProviderError(msg)
    return left


def _renews_builder_token(changes: Iterable[Change]) -> bool:
    return any(change.is_new_secret and change.wanted.name == BUILDER_TOKEN for change in changes)


def _open_workshop(installation: Installation, tools: InstallerTools) -> ImageWorkshop:
    return ImageWorkshop(installation, tools.image_host, tools.image_builder, tools.controller)


def _apply(change: Change, tools: InstallerTools, entry: Entry) -> None:
    if not change.is_new_secret:
        tools.administrator.apply(change)
        return
    # The old secret stops working when the host answers, and only this process knows the new one.
    name = change.wanted.values["secret"]
    entry = entry.model_copy(update={"detail": name})
    PLATFORM.record(entry)
    secret = tools.administrator.apply(change)
    tools.store.save(name, SECRET_FORMATS[name].format(token=change.wanted.name, secret=secret))
    PLATFORM.record(entry.model_copy(update={"outcome": Outcome.DONE}))


def _list_lost_secrets() -> set[str]:
    """List the secrets that a token got and the store may not have: it may still show the old."""
    last = {
        entry.detail: entry.outcome
        for entry in PLATFORM.find_unfinished()
        if entry.phase is Phase.SECRET
    }
    return {name for name, outcome in last.items() if outcome is not Outcome.DONE}


def list_found(
    wanted: Iterable[Item], tools: InstallerTools, node: HostNode | None
) -> tuple[Item, ...]:
    """Describe what a host has of the things an installation needs, whoever they belong to.

    Args:
        wanted: What an installation needs.
        tools: What to read the host and the store with.
        node: The node as it was discovered; ``None`` if it was not.

    Returns:
        The items; a token says under which name the store has its secret.

    Raises:
        ProviderError: If the host, the store or the record of the changes cannot be read.
    """
    stored = tools.store.list_names() - _list_lost_secrets()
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
