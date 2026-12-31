"""Use case: remove the installation from its provider, from its own plan (``adlab uninstall``)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from adlab.engine.installer import Action, Kind, list_wanted
from adlab.engine.removal import compare_removal, compare_templates
from adlab.engine.runs import RunRegistry
from adlab.errors import ProviderError
from adlab.service.image_catalog import list_records, load_definitions, mark_removed
from adlab.service.installer import (
    SECRET_FORMATS,
    InstallationPlan,
    list_found,
    list_run_blockers,
    list_unfinished_work,
    make_plan,
    require_approved,
)
from adlab.service.journal import PLATFORM, Phase, make_entry
from adlab.service.scenarios import load_installation
from adlab.settings import installation_path, runs_dir

if TYPE_CHECKING:
    from collections.abc import Iterable

    from adlab.engine.installer import Change, Comparison
    from adlab.engine.ports import ImageHost
    from adlab.models.image import ImageRecord
    from adlab.service.installer import InstallerTools

COMMAND = "uninstall"
POOL = "adlab"


def plan_uninstallation(tools: InstallerTools) -> InstallationPlan:
    """Find what of the installation would be removed from the host; change nothing.

    Args:
        tools: What to read it with.

    Returns:
        The plan, with a note for each thing that stays.

    Raises:
        ImageError: If the image catalog cannot be read.
        InstallationError: If there is no valid installation file.
        ProviderError: If the host or the secret store cannot be read.
    """
    return _make_plan(tools, list_unfinished_work())


def apply_uninstallation(plan_id: str, tools: InstallerTools) -> InstallationPlan:
    """Remove what an approved plan says, and nothing else.

    Args:
        plan_id: The plan somebody approved.
        tools: What to change the host with.

    Returns:
        What stays, as notes.

    Raises:
        InstallationError: If the plan is another one now, a run exists, or it stopped half-way;
            the next plan holds only the rest.
        ProviderError: If the host cannot be read.
        RunLockedError: If another operation is under way.
    """
    with RunRegistry(runs_dir()).writing():
        plan = plan_uninstallation(tools)
        require_approved(plan, plan_id, f"adlab {COMMAND}")
        with PLATFORM.phase(make_entry(plan_id, Phase.IMAGES, command=COMMAND)):
            _destroy_templates(plan.changes, tools.image_host)
        with PLATFORM.phase(make_entry(plan_id, Phase.HOST, command=COMMAND)):
            for change in plan.changes:
                if change.wanted.kind not in {Kind.IMAGE, Kind.RECORD}:
                    tools.administrator.apply(change)
        with PLATFORM.phase(make_entry(plan_id, Phase.VERIFICATION, command=COMMAND)):
            left = _make_plan(tools)
            if left.changes:
                names = ", ".join(change.wanted.name for change in left.changes)
                msg = f"the host accepted every change, but these are still there: {names}"
                raise ProviderError(msg)
        return left


def _make_plan(tools: InstallerTools, others: Iterable[Change] = ()) -> InstallationPlan:
    installation = load_installation(installation_path())
    target = installation.deployment.targets[0]
    templates = _compare_templates(target.node, tools.image_host)
    host = tools.discovery.describe_host()
    node = next((node for node in host.nodes if node.name == target.node), None)
    wanted = list_wanted(target.node, target.storage)
    gone = {f"qemu/{change.wanted.values['vm']}" for change in templates.changes}
    guests = tools.administrator.list_guests(POOL)
    accounts = compare_removal(
        wanted,
        list_found(wanted, tools, node),
        installation.installation_id,
        [f"{name} ({ref})" for ref, name in guests.items() if ref not in gone],
    )
    result = replace(
        accounts,
        changes=(*others, *templates.changes, *accounts.changes),
        blockers=list_run_blockers(),
        notes=(*templates.notes, *accounts.notes, *_list_what_stays_elsewhere()),
    )
    return make_plan(installation.installation_id, host.endpoint, result)


def _compare_templates(node: str, host: ImageHost) -> Comparison:
    records = _list_records(node)
    bases = {image: item.base_vm_id for image, item in load_definitions().items()}
    ids = {record.vm_id for record in records} | set(bases.values())
    found = {vm_id: host.find_template(node, vm_id) for vm_id in sorted(ids)}
    templates = {vm_id: settings for vm_id, settings in found.items() if settings is not None}
    return compare_templates(records, bases, templates)


def _destroy_templates(changes: Iterable[Change], host: ImageHost) -> None:
    node = load_installation(installation_path()).deployment.targets[0].node
    for change in changes:
        if change.wanted.kind is Kind.IMAGE and change.action is Action.REMOVE:
            host.destroy_template(node, int(change.wanted.values["vm"]))
    for record in _list_records(node):  # one that an interrupted removal destroyed is among them
        if record.removed_at is None and host.find_template(node, record.vm_id) is None:
            mark_removed(record)


def _list_records(node: str) -> tuple[ImageRecord, ...]:
    return tuple(record for record in list_records() if record.node == node)


def _list_what_stays_elsewhere() -> tuple[str, ...]:
    secrets = " and ".join(SECRET_FORMATS)
    return (
        "the gateway stays, with its policy and with both ways into the lab closed: remove its VM "
        "by hand if nobody needs it",
        f"on the controller, {installation_path()}, the records in {runs_dir().parent} and the "
        f"secret store stay; {secrets} are of no use without their tokens",
    )
