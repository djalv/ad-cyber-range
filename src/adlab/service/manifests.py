"""Use case: validate scenario manifests (``adlab validate``, CI and pre-commit)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.settings import SCENARIO_SCHEMA_PATH, SCENARIOS_DIR
from adlab.validation.manifest_check import load_schema_validator
from adlab.validation.manifest_check import validate_manifests as validate_manifest_paths

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from adlab.validation.manifest_check import ManifestResult


def validate_manifests(
    targets: Sequence[Path] = (), schema_path: Path = SCENARIO_SCHEMA_PATH
) -> list[ManifestResult]:
    """Validate scenario manifests against the scenario contract.

    Args:
        targets: Manifest files or directories; empty validates every repository scenario.
        schema_path: JSON Schema to validate against; defaults to the repository schema.

    Returns:
        One result per manifest found.

    Raises:
        SchemaError: If the schema itself is missing or invalid.
    """
    validator = load_schema_validator(schema_path)
    return validate_manifest_paths(targets or (SCENARIOS_DIR,), validator)
