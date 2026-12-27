"""What the operator asks a run to be, and what the run is then made from."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.errors import CompileError
from adlab.models import HARDENED_VARIANT
from adlab.service.gates import name_gate_playbook
from adlab.service.scenarios import load_installation, load_scenario
from adlab.settings import ANSIBLE_DIR, installation_path

if TYPE_CHECKING:
    from adlab.engine.runs import RunRecord
    from adlab.models import FamilyDefinition, Installation, Mode, Placement, ScenarioManifest

BOOTSTRAP_PHASE = "bootstrap"  # before a family's own phases, in every run
RANDOM_SEEDS = 1_000_000_000


@dataclass(frozen=True)
class DeploymentRequest:
    """What the operator chooses about a run (R02); ``None`` leaves it to the scenario.

    Attributes:
        scenario: The family's identifier, e.g. ``AD-01``.
        revision: The revision it must be at.
        seed: Seed of the run's names and people; random if ``None``.
        mode: Disclosure level.
        placement: How the VMs are spread over the nodes.
        variant: The exercise variant; the safe one unless another is chosen (ADR-0025).
    """

    scenario: str
    revision: int | None = None
    seed: int | None = None
    mode: Mode | None = None
    placement: Placement | None = None
    variant: str = HARDENED_VARIANT


def load_request(
    request: DeploymentRequest,
) -> tuple[ScenarioManifest, FamilyDefinition, Installation]:
    """Load what a new run is made from, refusing a request that cannot be deployed.

    Args:
        request: What the operator chose.

    Returns:
        The manifest with those choices in it, the family's definition and the installation.

    Raises:
        AdlabError: If the request names something that does not exist or is not built yet.
    """
    manifest, family = load_scenario(request.scenario)
    manifest = apply_choices(manifest, request)
    _require_variant(family, request.variant)
    require_playbooks(family)
    return manifest, family, load_installation(installation_path())


def repeat_request(record: RunRecord) -> DeploymentRequest:
    """Ask again for the exercise of a run.

    Args:
        record: The run.

    Returns:
        The request that gives the same names, people and variant.
    """
    return DeploymentRequest(
        scenario=record.scenario,
        revision=record.revision,
        seed=record.seed,
        mode=record.mode,
        placement=record.placement,
        variant=record.variant,
    )


def apply_choices(manifest: ScenarioManifest, request: DeploymentRequest) -> ScenarioManifest:
    """Put what the operator chose in the scenario's manifest.

    Args:
        manifest: The scenario's own.
        request: The choices.

    Returns:
        The run's manifest, always with a seed.

    Raises:
        CompileError: If the scenario is at another revision.
    """
    if request.revision not in {None, manifest.revision}:
        msg = f"{manifest.scenario} is at revision {manifest.revision}, not {request.revision}"
        raise CompileError(msg)
    placement = request.placement or manifest.topology.placement
    return manifest.model_copy(
        update={
            "seed": secrets.randbelow(RANDOM_SEEDS) if request.seed is None else request.seed,
            "mode": request.mode or manifest.mode,
            "topology": manifest.topology.model_copy(update={"placement": placement}),
        }
    )


def _require_variant(family: FamilyDefinition, variant: str) -> None:
    if variant not in family.variants:
        known = ", ".join(family.variants)
        msg = f"{family.family} has no variant {variant!r}; it has {known}"
        raise CompileError(msg)


def require_playbooks(family: FamilyDefinition) -> None:
    """Refuse a family whose lab is not written yet, before anything is created.

    Args:
        family: The family's definition.

    Raises:
        CompileError: If one of its phases or its own checks have no playbook.
    """
    for name in (BOOTSTRAP_PHASE, *family.phases, name_gate_playbook(family.family)):
        path = ANSIBLE_DIR / "playbooks" / f"{name}.yml"
        if not path.exists():
            msg = f"{family.family}: there is no {path}"
            raise CompileError(msg)
