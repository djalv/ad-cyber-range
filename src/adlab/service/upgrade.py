"""Use case: bring an installation to the version of the code (``adlab upgrade``)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import yaml

from adlab.engine.installer import Action, Change, Comparison, Item, Kind
from adlab.engine.migrations import RUN_STEPS, VERSION
from adlab.engine.runs import RECORD_FILE, RunRegistry
from adlab.engine.states import RunState
from adlab.errors import InstallationError
from adlab.service.files import read_file, write_private
from adlab.service.installer import (
    InstallationPlan,
    compare_host,
    list_run_blockers,
    list_unfinished_work,
    prepare_host,
    require_approved,
    require_licenses,
)
from adlab.service.journal import PLATFORM, Phase, make_entry
from adlab.service.scenarios import read_installation
from adlab.service.vault import discard_confidential, list_readable_runs
from adlab.settings import images_dir, installation_path, runs_dir

if TYPE_CHECKING:
    from adlab.engine.ports import SecretStore
    from adlab.engine.runs import RunWriter
    from adlab.service.installer import InstallerTools
    from adlab.service.steps import StepListener

COMMAND = "upgrade"


def plan_upgrade(tools: InstallerTools) -> InstallationPlan:
    """Find what this version of the code needs changed; change nothing.

    Args:
        tools: What to read the host with.

    Returns:
        The plan: the files an older version wrote or left behind, and what ``adlab install``
        would do.

    Raises:
        ImageError: If the image catalog cannot be read.
        InstallationError: If there is no valid installation file.
        ProviderError: If the host or the secret store cannot be read.
        RunError: If a run's record is unusable.
    """
    changes = (*_list_outdated_files(), *list_unfinished_work())
    return compare_host(tools, Comparison(changes, list_run_blockers(), ()))


def apply_upgrade(
    plan_id: str,
    tools: InstallerTools,
    *,
    accepts_licenses: bool = False,
    on_step: StepListener | None = None,
) -> InstallationPlan:
    """Do what an approved plan says, after an encrypted backup of the installation's files.

    Args:
        plan_id: The plan somebody approved.
        tools: What to change the host with.
        accepts_licenses: Whether the operator accepts the license terms of the plan.
        on_step: Called with a release and the name of each step of its build that starts.

    Returns:
        What is left.

    Raises:
        InstallationError: If the plan is another one now, a run exists, or it stopped half-way.
            The next plan holds only the rest, and nobody is let into the lab until one ends.
        ProviderError: If the host cannot be read.
        RunLockedError: If another operation is under way.
    """
    with RunRegistry(runs_dir()).writing() as writer:
        plan = plan_upgrade(tools)
        require_approved(plan, plan_id, f"adlab {COMMAND}")
        require_licenses(plan, is_accepted=accepts_licenses)
        with PLATFORM.phase(make_entry(plan_id, Phase.FILES, command=COMMAND)):
            _back_up(tools.store)
            _migrate_files(writer)
        return prepare_host(plan, tools, COMMAND, on_step)


def _list_outdated_files() -> list[Change]:
    changes = []
    path = installation_path()
    if path.exists():
        old, new = read_file(path, InstallationError), read_installation(path)
        if old != new:
            versions = [str(yaml.safe_load(text)[VERSION]) for text in (old, new)]
            changes.append(_change_version(path.name, *versions))
    outdated = RunRegistry(runs_dir()).list_outdated()
    if outdated:
        name = "1 run record" if len(outdated) == 1 else f"{len(outdated)} run records"
        versions = sorted({str(version) for version in outdated.values()})
        changes.append(_change_version(name, ", ".join(versions), str(1 + len(RUN_STEPS))))
    left_behind = _list_left_behind()
    if left_behind:
        count = "1 destroyed run" if len(left_behind) == 1 else f"{len(left_behind)} destroyed runs"
        files = Item(Kind.RECORD, f"confidential files of {count}", {})
        changes.append(Change(Action.REMOVE, files, files))
    return changes


def _list_left_behind() -> tuple[str, ...]:
    """List the destroyed runs that older versions left more of than the record (ADR-0044)."""
    registry = RunRegistry(runs_dir())
    destroyed = {run.run_id for run in registry.list_runs() if run.state is RunState.DESTROYED}
    return tuple(name for name in list_readable_runs(registry.root) if name in destroyed)


def _change_version(name: str, old: str, new: str) -> Change:
    wanted, found = (Item(Kind.RECORD, name, {"schema version": text}) for text in (new, old))
    return Change(Action.CHANGE, wanted, found)


def _back_up(store: SecretStore) -> None:
    """Keep every file that describes the installation, by its place next to the runs."""
    home = runs_dir().parent
    paths = [*sorted(runs_dir().glob(f"*/{RECORD_FILE}")), *sorted(images_dir().glob("*.yaml"))]
    files = {path.relative_to(home).as_posix(): path for path in paths}
    files[installation_path().name] = installation_path()
    content = {name: read_file(path, InstallationError) for name, path in files.items()}
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    store.back_up(f"platform-{stamp}.json", json.dumps(content, indent=2))


def _migrate_files(writer: RunWriter) -> None:
    path = installation_path()
    text = read_installation(path)
    if text != read_file(path, InstallationError):
        draft = path.with_suffix(".draft")
        write_private(draft, text)
        draft.replace(path)  # an interruption leaves the old file or the new one
    for run_id in RunRegistry(runs_dir()).list_outdated():
        writer.migrate(run_id)
    for run_id in _list_left_behind():
        discard_confidential(runs_dir() / run_id)
