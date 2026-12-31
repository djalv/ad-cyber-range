"""What the operator asks a run to be, and what the run is then made from."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.engine.disclosure import DISCLOSURES, hides_family
from adlab.errors import CompileError
from adlab.models import HARDENED_VARIANT
from adlab.service.gates import name_gate_playbook
from adlab.service.scenarios import load_engagement, load_installation, load_scenario
from adlab.service.steps import BOOTSTRAP_PHASE
from adlab.settings import ANSIBLE_DIR, installation_path

if TYPE_CHECKING:
    from adlab.engine.runs import RunRecord
    from adlab.models import FamilyDefinition, Installation, Mode, Placement, ScenarioManifest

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
        variant: The exercise variant (ADR-0025). ``None`` is the safe one, or one drawn from the
            family's exercises in the modes that hide it (ADR-0045).
    """

    scenario: str
    revision: int | None = None
    seed: int | None = None
    mode: Mode | None = None
    placement: Placement | None = None
    variant: str | None = None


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
    require_open(manifest.mode)
    if request.variant is not None:
        _require_variant(family, request.variant)
    if hides_family(manifest.mode):
        _require_blind_terms(request.scenario)
    require_playbooks(family)
    return manifest, family, load_installation(installation_path())


def require_open(mode: Mode) -> None:
    """Refuse a mode that needs something that is not built yet.

    Args:
        mode: The disclosure level of a new run.

    Raises:
        CompileError: If no run can start in it.
    """
    missing = DISCLOSURES[mode].waits_for
    if missing:
        msg = f"the {mode.value} mode is not open yet: it needs {missing}"
        raise CompileError(msg)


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


def choose_variant(request: DeploymentRequest, family: FamilyDefinition, mode: Mode) -> str:
    """Choose the variant of a new run.

    Args:
        request: What the operator chose.
        family: The family's definition.
        mode: The run's disclosure level.

    Returns:
        The one that was asked for; the safe one if none was; in a mode that hides the family,
        one of its exercises, which the operator is not told.
    """
    if request.variant is not None:
        return request.variant
    exercises = [name for name in family.variants if name != HARDENED_VARIANT]
    if hides_family(mode) and exercises:
        return secrets.choice(exercises)
    return HARDENED_VARIANT


def _require_blind_terms(scenario: str) -> None:
    if load_engagement(scenario).blind is None:
        msg = f"{scenario} has no contract for the modes that hide it: `blind` in engagement.yaml"
        raise CompileError(msg)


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
