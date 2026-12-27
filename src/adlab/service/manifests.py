"""Use case: validate the scenario files (``adlab validate``, CI and pre-commit)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.settings import SCENARIOS_DIR, SCHEMAS_DIR
from adlab.validation.manifest_check import load_contracts
from adlab.validation.manifest_check import validate_manifests as validate_manifest_paths

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from adlab.validation.manifest_check import ManifestResult


def validate_manifests(
    targets: Sequence[Path] = (), schemas_dir: Path = SCHEMAS_DIR
) -> list[ManifestResult]:
    """Validate manifests and family definitions against their contracts.

    Args:
        targets: Scenario files or directories; empty validates every repository scenario.
        schemas_dir: Directory with the JSON Schemas; defaults to the repository's.

    Returns:
        One result per file found.

    Raises:
        SchemaError: If a schema itself is missing or invalid.
    """
    return validate_manifest_paths(targets or (SCENARIOS_DIR,), load_contracts(schemas_dir))
