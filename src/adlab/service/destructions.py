"""Use case: destroy a run and prove that nothing of it is left (gate G6, ADR-0027)."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.engine.ownership import find_leftovers
from adlab.engine.runs import INVENTORY_FILE, SECRETS_DIR, RunRegistry
from adlab.engine.states import ACCESS_OPEN_STATES, RunState
from adlab.errors import AdlabError, DestructionError, ProviderError, RunError
from adlab.service.backends import build_backend
from adlab.service.containment import destroy_own_vms, remove_probes
from adlab.service.gates import HIDDEN_FAMILY_MODES
from adlab.service.steps import Steps
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.runs import RunRecord, RunWriter
    from adlab.service.backends import Backend
    from adlab.service.steps import StepListener

DESTRUCTION_STEP = "destruction"
SCENARIO_SECRETS = "*-secrets.yml"  # what a scenario's role draws for the run


@dataclass(frozen=True)
class DestroyedRun:
    """What a destruction proved.

    Attributes:
        unseen_disks: References of the VMs whose disks the provider does not say it deleted.
    """

    run_id: str
    unseen_disks: tuple[str, ...]


def destroy_run(
    run_id: str, backend: Backend | None = None, on_step: StepListener | None = None
) -> DestroyedRun:
    """Destroy a run's VMs, check that nothing of it is left, and delete its secrets.

    The record, the events and the logs stay. A destruction that stopped can be run again.

    Args:
        run_id: The run to destroy.
        backend: The adapters; the installation's own if ``None``.
        on_step: Called with the run's id and the step's name when it starts.

    Returns:
        The run, now DESTROYED, and what could not be checked.

    Raises:
        AdlabError: If the run cannot be destroyed; nothing was changed.
        DestructionError: If something is left or the destruction stopped; the run is FAILED.
    """
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        record = registry.get(run_id)
        run_dir = registry.root / run_id
        if record.state is RunState.DESTROYED:
            msg = f"run '{run_id}' is already destroyed"
            raise RunError(msg)
        unseen: tuple[str, ...] = ()
        if record.state is not RunState.PLANNED:  # a planned run never reached the provider
            backend = backend or build_backend()
            _enter_destroying(record, writer)
            unseen = _remove_resources(record, writer, run_dir, backend, on_step)
        _delete_secrets(run_dir)
        detail = f"deletion of the disks of {', '.join(unseen)} not confirmed" if unseen else ""
        writer.transition(run_id, RunState.DESTROYED, detail)
        return DestroyedRun(run_id, unseen)


def _enter_destroying(record: RunRecord, writer: RunWriter) -> None:
    if record.state in {RunState.PROVISIONING, RunState.CONFIGURING}:
        # Its process died without a word: say so before going on.
        writer.transition(record.run_id, RunState.FAILED, "interrupted")
    if record.state in ACCESS_OPEN_STATES:
        writer.transition(record.run_id, RunState.FINISHED, "destroyed before it was finished")
    if record.state is not RunState.DESTROYING:
        writer.transition(record.run_id, RunState.DESTROYING)


def _remove_resources(
    record: RunRecord,
    writer: RunWriter,
    run_dir: Path,
    backend: Backend,
    on_step: StepListener | None,
) -> tuple[str, ...]:
    run_id = record.run_id
    provisioner = backend.provisioner
    steps = Steps(run_dir, backend.secrets, on_step)
    steps.hides_reasons = record.mode in HIDDEN_FAMILY_MODES
    try:
        with steps.step(DESTRUCTION_STEP) as log:
            backend.gateway.revoke()
            writer.record_access(run_id, is_open=False)
            backend.gateway.close_admin_path()  # a killed deployment may have left it open
            remove_probes(run_id, run_dir, provisioner, log)
            destroy_own_vms(run_id, run_dir, provisioner, log)
            defined = provisioner.list_defined_vms(run_dir)
            leftovers = find_leftovers(defined, provisioner.take_inventory(defined), run_id)
            writer.record_resources(run_id, leftovers)
            if leftovers:
                msg = f"left behind: {', '.join(leftovers)}; check and remove them by hand"
                raise ProviderError(msg)
            unseen = provisioner.list_unseen_disks(defined, record.history[0].at)
        provisioner.discard_state(run_dir)
    except (AdlabError, OSError, KeyboardInterrupt) as exc:
        detail = steps.describe_failure(exc)
        writer.transition(run_id, RunState.FAILED, detail)
        msg = f"{detail}\nread why: {steps.log_command}\nthen run again: adlab destroy {run_id}"
        raise DestructionError(msg) from exc
    return unseen


def _delete_secrets(run_dir: Path) -> None:
    try:
        if (run_dir / SECRETS_DIR).exists():
            shutil.rmtree(run_dir / SECRETS_DIR)
        for path in (run_dir / INVENTORY_FILE, *run_dir.glob(SCENARIO_SECRETS)):
            path.unlink(missing_ok=True)
    except OSError as exc:
        msg = f"cannot delete the run's secrets in {run_dir}: {exc}"
        raise RunError(msg) from exc
