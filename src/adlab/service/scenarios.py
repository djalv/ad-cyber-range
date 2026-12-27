"""Load what a run is made from: a scenario's files and the installation it runs on."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.catalog import find_family, load_catalog
from adlab.errors import CatalogError, CompileError, InstallationError, ManifestError
from adlab.models import FamilyDefinition, Installation, ScenarioManifest
from adlab.service.files import load_document
from adlab.settings import CATALOG_PATH, SCENARIOS_DIR, SCHEMAS_DIR

if TYPE_CHECKING:
    from pathlib import Path

EXAMPLE_INSTALLATION = SCHEMAS_DIR / "installation.example.yaml"


def load_scenario(scenario: str) -> tuple[ScenarioManifest, FamilyDefinition]:
    """Load a scenario's manifest and family definition.

    Args:
        scenario: The family's identifier, e.g. ``AD-01``.

    Returns:
        Both documents.

    Raises:
        CatalogError: If the scenario is not in the catalog.
        CompileError: If its topology is not built yet.
        ManifestError: If one of its files is invalid.
    """
    entry = find_family(load_catalog(CATALOG_PATH), scenario)
    if entry is None:
        msg = f"no scenario {scenario!r} in the catalog; `adlab catalog` lists them"
        raise CatalogError(msg)
    directory = SCENARIOS_DIR / f"{entry.id}-{entry.codename.lower()}"
    definition = directory / "family.yaml"
    if not definition.exists():
        msg = f"{entry.id} has no family.yaml yet: its topology is not built"
        raise CompileError(msg)
    manifest = load_document(directory / "manifest.yaml", ScenarioManifest, ManifestError)
    return manifest, load_document(definition, FamilyDefinition, ManifestError)


def load_installation(path: Path) -> Installation:
    """Load the installation file.

    Args:
        path: The file.

    Returns:
        The installation.

    Raises:
        InstallationError: If the file is missing or invalid.
    """
    if not path.exists():
        msg = f"{path} does not exist; copy {EXAMPLE_INSTALLATION} there and set your nodes"
        raise InstallationError(msg)
    return load_document(path, Installation, InstallationError)
