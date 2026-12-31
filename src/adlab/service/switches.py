"""Use case: switch to the next exercise (``adlab next``, spec §4.1)."""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING

from adlab.engine.compiler import compile_run
from adlab.engine.disclosure import hides_family
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import CapacityError, CatalogError, CompileError, ImageError, RunError
from adlab.models import HARDENED_VARIANT, FamilyStatus
from adlab.service.admission import Room
from adlab.service.backends import build_backend
from adlab.service.deployments import deploy_run
from adlab.service.destructions import destroy_run
from adlab.service.requests import DeploymentRequest, load_request, require_open
from adlab.service.scenarios import load_families, load_installation
from adlab.settings import installation_path, runs_dir

if TYPE_CHECKING:
    from adlab.models import Mode
    from adlab.service.backends import Backend
    from adlab.service.deployments import DeployedRun
    from adlab.service.steps import StepListener

TRAINABLE = frozenset({FamilyStatus.experimental, FamilyStatus.validated})


def next_run(
    mode: Mode,
    variant: str | None = None,
    destroy: str | None = None,
    backend: Backend | None = None,
    on_step: StepListener | None = None,
) -> DeployedRun:
    """Destroy the finished run and deploy a family that was not trained yet.

    The family is the first one of the catalog whose lab is built, that fits the installation and
    that no student has entered here. In the modes that hide it, it is drawn among all of those.

    Args:
        mode: Disclosure level of the new run.
        variant: The exercise variant; ``None`` is the safe one, or a drawn one in the modes that
            hide the family.
        destroy: The active run, to allow destroying it although it is not FINISHED.
        backend: The adapters; the installation's own if ``None``.
        on_step: Called with a run's id and the name of each step that starts.

    Returns:
        The new run, READY for its student.

    Raises:
        AdlabError: If a run is in the way or no family can be next; nothing was changed.
        DestructionError: If the old run could not be destroyed; nothing was deployed.
        DeploymentError: If the deployment stopped half-way; the new run is FAILED.
    """
    require_open(mode)
    registry = RunRegistry(runs_dir())
    active = registry.find_active()
    if destroy is not None and (active is None or active.run_id != destroy):
        msg = f"'{destroy}' is not the active run; nothing was destroyed"
        raise RunError(msg)
    if active is not None and destroy is None and active.state is not RunState.FINISHED:
        msg = (
            f"run '{active.run_id}' is {active.state.value}; to destroy it and go on, add "
            f"--destroy {active.run_id}"
        )
        raise RunError(msg)
    backend = backend or build_backend()
    request = _choose(mode, variant, registry, backend)
    if active is not None:
        destroy_run(active.run_id, backend, on_step)
    return deploy_run(request, backend, on_step)


def _choose(
    mode: Mode, variant: str | None, registry: RunRegistry, backend: Backend
) -> DeploymentRequest:
    room = Room(load_installation(installation_path()), backend.survey, registry.find_active())
    trained = {run.scenario for run in registry.list_runs() if run.activated_at is not None}
    requests = [
        DeploymentRequest(scenario=family.id, mode=mode, variant=variant)
        for family in load_families()
        if family.status in TRAINABLE and family.id not in trained
    ]
    choices: list[DeploymentRequest] = []
    refused: dict[str, CompileError] = {}
    for request in requests:
        try:
            manifest, family, installation = load_request(request)
            run_id = registry.next_run_id(installation.installation_id)
            room.reserve(
                compile_run(run_id, manifest, family, installation, manifest.topology.placement)
            )
        except (CapacityError, ImageError) as exc:
            refused[request.scenario] = exc
        except CompileError:
            continue  # its lab, or that variant of it, is not built yet
        else:
            choices.append(request)
    if choices:
        # The catalog is public, so its order would give a hidden family away.
        return secrets.choice(choices) if hides_family(mode) else choices[0]
    if refused:
        error = type(next(iter(refused.values())))
        raise error("; ".join(f"{scenario}: {exc}" for scenario, exc in refused.items()))
    msg = (
        f"every family with a lab and a variant {variant or HARDENED_VARIANT!r} was trained; "
        "repeat one with "
        "adlab deploy"
    )
    raise CatalogError(msg)
