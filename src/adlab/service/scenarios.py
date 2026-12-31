"""Load what a run is made from: a scenario's files and the installation it runs on."""

from __future__ import annotations

from typing import TYPE_CHECKING

import yaml

from adlab.engine.catalog import find_family, load_catalog
from adlab.engine.migrations import INSTALLATION_STEPS, migrate, needs_migration
from adlab.errors import (
    CatalogError,
    CompileError,
    InstallationError,
    ManifestError,
    VersionError,
)
from adlab.models import Engagement, FamilyDefinition, Installation, ScenarioManifest
from adlab.service.files import load_document, read_file
from adlab.settings import CATALOG_PATH, SCENARIOS_DIR, SCHEMAS_DIR
from adlab.validation.curriculum import CONTRACT_FILE
from adlab.validation.installation_check import find_installation_errors
from adlab.validation.manifest_check import load_schema_validator

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.models import Family

INSTALLATION_SCHEMA = SCHEMAS_DIR / "installation.schema.json"


def load_families() -> list[Family]:
    """Load the repository's catalog.

    Returns:
        The families, in catalog order.

    Raises:
        CatalogError: If the catalog cannot be loaded.
    """
    return load_catalog(CATALOG_PATH)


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
    directory = find_scenario_dir(scenario)
    definition = directory / "family.yaml"
    if not definition.exists():
        msg = f"{scenario} has no family.yaml yet: its topology is not built"
        raise CompileError(msg)
    manifest = load_document(directory / "manifest.yaml", ScenarioManifest, ManifestError)
    return manifest, load_document(definition, FamilyDefinition, ManifestError)


def find_scenario_dir(scenario: str) -> Path:
    """Find the directory with a scenario's files.

    Args:
        scenario: The family's identifier, e.g. ``AD-01``.

    Returns:
        The directory; a planned family may not have one yet.

    Raises:
        CatalogError: If the scenario is not in the catalog.
    """
    entry = find_family(load_families(), scenario)
    if entry is None:
        msg = f"no scenario {scenario!r} in the catalog; `adlab catalog` lists them"
        raise CatalogError(msg)
    return SCENARIOS_DIR / f"{entry.id}-{entry.codename.lower()}"


def load_window(scenario: str) -> int:
    """Load how long a family's engagement lasts.

    Args:
        scenario: The family's identifier, e.g. ``AD-01``.

    Returns:
        Minutes.

    Raises:
        CatalogError: If the scenario is not in the catalog.
        ManifestError: If its contract is missing or gives no window.
    """
    path = find_scenario_dir(scenario) / CONTRACT_FILE
    return load_document(path, Engagement, ManifestError).window.duration_minutes


def read_installation(path: Path) -> str:
    """Read the installation file as this version of adlab writes it.

    Args:
        path: The file.

    Returns:
        Its text: as it is, or migrated if an older version wrote it. It may still be invalid.

    Raises:
        InstallationError: If the file cannot be read, or a newer version wrote it.
    """
    text = read_file(path, InstallationError)
    try:
        document = yaml.safe_load(text)
        if not isinstance(document, dict) or not needs_migration(document, INSTALLATION_STEPS):
            return text
        migrated = migrate(document, INSTALLATION_STEPS)
    except yaml.YAMLError:
        return text  # whoever validates it says where
    except VersionError as exc:
        msg = f"{path}: {exc}"
        raise InstallationError(msg) from exc
    return yaml.safe_dump(migrated, sort_keys=False, allow_unicode=True)


def load_installation(path: Path) -> Installation:
    """Load the installation file.

    Args:
        path: The file.

    Returns:
        The installation.

    Raises:
        InstallationError: If the file is missing or invalid.
        SchemaError: If the schema itself is missing or invalid.
    """
    if not path.exists():
        msg = f"{path} does not exist; adlab init writes it"
        raise InstallationError(msg)
    text = read_installation(path)
    errors = find_installation_errors(text, load_schema_validator(INSTALLATION_SCHEMA))
    if errors:
        msg = f"{path}: {'; '.join(errors)}"
        raise InstallationError(msg)
    return Installation.model_validate(yaml.safe_load(text))
