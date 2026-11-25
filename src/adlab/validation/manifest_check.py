"""Static validation of scenario manifests: JSON Schema plus model invariants.

It needs no infrastructure, so CI and pre-commit can run it on every change (gate G0).
Presentation (printing, exit codes) belongs to the interface layer: ``adlab validate``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError as JsonSchemaError
from pydantic import ValidationError

from adlab.errors import ManifestError, SchemaError
from adlab.models import ScenarioManifest

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

MANIFEST_FILENAMES = frozenset({"manifest.yaml", "manifest.yml"})
TEMPLATE_DIRNAME = "_template"  # the copyable template is not a real family


@dataclass(frozen=True)
class ManifestResult:
    """Outcome of validating one manifest file.

    Attributes:
        path: Manifest that was validated.
        errors: Problems found; empty when the manifest is valid.
    """

    path: Path
    errors: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        """Whether the manifest passed every check."""
        return not self.errors


def load_schema_validator(schema_path: Path) -> Draft202012Validator:
    """Load a JSON Schema and build a validator for it.

    Args:
        schema_path: Location of a Draft 2020-12 JSON Schema.

    Returns:
        A validator bound to that schema.

    Raises:
        SchemaError: If the file cannot be read or is not a valid Draft 2020-12 schema.
    """
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
    except (OSError, json.JSONDecodeError, JsonSchemaError) as exc:
        raise SchemaError(f"invalid schema {schema_path}: {exc}") from exc
    return Draft202012Validator(schema)


def find_manifests(target: Path) -> list[Path]:
    """List the manifest files under a path.

    Args:
        target: A manifest file, or a directory searched recursively.

    Returns:
        Sorted manifest paths; ``target`` itself when it is a file.
    """
    if target.is_file():
        return [target]
    return sorted(
        path
        for path in target.rglob("*.y*ml")
        if path.name in MANIFEST_FILENAMES and TEMPLATE_DIRNAME not in path.parts
    )


def validate_manifest_file(path: Path, validator: Draft202012Validator) -> ManifestResult:
    """Validate one manifest against the schema and the model invariants.

    Args:
        path: Manifest file to validate.
        validator: Validator built by :func:`load_schema_validator`.

    Returns:
        The result; parse errors are reported in it instead of being raised.
    """
    try:
        document = _load_mapping(path)
    except ManifestError as exc:
        return ManifestResult(path, (str(exc),))
    return ManifestResult(path, (*_schema_errors(document, validator), *_model_errors(document)))


def validate_manifests(
    targets: Iterable[Path], validator: Draft202012Validator
) -> list[ManifestResult]:
    """Validate every manifest found under the given paths.

    Args:
        targets: Manifest files or directories.
        validator: Validator built by :func:`load_schema_validator`.

    Returns:
        One result per manifest found, in discovery order.
    """
    return [
        validate_manifest_file(path, validator)
        for target in targets
        for path in find_manifests(target)
    ]


def _load_mapping(path: Path) -> dict[str, object]:
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ManifestError(f"cannot parse YAML: {exc}") from exc
    if not isinstance(document, dict):
        raise ManifestError("top-level document must be a mapping")
    return document


def _schema_errors(document: dict[str, object], validator: Draft202012Validator) -> list[str]:
    errors = sorted(validator.iter_errors(document), key=lambda error: list(error.path))
    return [f"schema[{_location(error.path)}]: {error.message}" for error in errors]


def _model_errors(document: dict[str, object]) -> list[str]:
    # The model adds cross-field invariants the schema cannot express (egress, forests...).
    try:
        ScenarioManifest.model_validate(document)
    except ValidationError as exc:
        return [f"model[{_location(error['loc'], '.')}]: {error['msg']}" for error in exc.errors()]
    return []


def _location(parts: Iterable[object], separator: str = "/") -> str:
    return separator.join(str(part) for part in parts) or "<root>"
