"""Use case: browse the scenario catalog."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.catalog import filter_by_level, load_catalog
from adlab.settings import CATALOG_PATH

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.models import Family, TrainingLevel


def list_families(
    level: TrainingLevel | None = None, catalog_path: Path = CATALOG_PATH
) -> list[Family]:
    """List the catalog families, optionally of a single level.

    Args:
        level: Level to keep; ``None`` lists every family.
        catalog_path: Catalog to read; defaults to the repository catalog.

    Returns:
        The families, in catalog order.

    Raises:
        CatalogError: If the catalog cannot be loaded.
    """
    return filter_by_level(load_catalog(catalog_path), level)
