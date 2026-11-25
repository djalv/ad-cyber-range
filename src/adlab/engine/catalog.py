"""Read and query the scenario catalog (``scenarios/catalog.yaml``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import yaml
from pydantic import ValidationError

from adlab.errors import CatalogError
from adlab.models import Catalog, Family, TrainingLevel

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path


def load_catalog(path: Path) -> list[Family]:
    """Load and validate the catalog file.

    Args:
        path: Location of ``catalog.yaml``.

    Returns:
        The families, in catalog order.

    Raises:
        CatalogError: If the file cannot be read or breaks the catalog contract.
    """
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        catalog = Catalog.model_validate(document)
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise CatalogError(f"cannot load catalog {path}: {exc}") from exc
    return list(catalog.families)


def filter_by_level(families: Iterable[Family], level: TrainingLevel | None) -> list[Family]:
    """Keep only the families of one training level.

    Args:
        families: Families to filter.
        level: Level to keep; ``None`` keeps every family.

    Returns:
        The matching families, in their original order.
    """
    if level is None:
        return list(families)
    return [family for family in families if family.level is level]


def find_family(families: Iterable[Family], scenario_id: str) -> Family | None:
    """Return the family with the given identifier, if the catalog lists it.

    Args:
        families: Families to search.
        scenario_id: Identifier such as ``AD-01``.

    Returns:
        The family, or ``None`` when the identifier is not in the catalog.
    """
    return next((family for family in families if family.id == scenario_id), None)
