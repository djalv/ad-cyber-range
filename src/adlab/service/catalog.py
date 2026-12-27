"""Use case: browse the scenario catalog."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.engine.catalog import filter_by_level
from adlab.errors import CapacityError, CompileError, InstallationError
from adlab.models import FamilyStatus
from adlab.service.plans import plan_run
from adlab.service.scenarios import load_families

if TYPE_CHECKING:
    from adlab.models import Family, TrainingLevel


@dataclass(frozen=True)
class Fit:
    """Whether a family fits this installation.

    Attributes:
        fits: ``None`` when nobody can tell yet.
        note: Why it does not, or why nobody can tell.
    """

    fits: bool | None
    note: str = ""


def list_families(level: TrainingLevel | None = None) -> list[Family]:
    """List the catalog families, optionally of a single level.

    Args:
        level: Level to keep; ``None`` lists every family.

    Returns:
        The families, in catalog order.

    Raises:
        CatalogError: If the catalog cannot be loaded.
    """
    return filter_by_level(load_families(), level)


def check_fit(family: Family) -> Fit:
    """Tell whether a family fits this installation, with no other run on it.

    Args:
        family: The family.

    Returns:
        The answer; a family that is only planned has none.

    Raises:
        ManifestError: If the family's files are invalid.
    """
    if family.status is FamilyStatus.planned:
        return Fit(None, "not built yet")
    try:
        plan_run(family.id)
    except CapacityError as exc:
        return Fit(fits=False, note=str(exc))
    except (CompileError, InstallationError) as exc:
        return Fit(None, str(exc))
    return Fit(fits=True)
