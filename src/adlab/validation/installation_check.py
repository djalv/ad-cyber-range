"""Static validation of the installation file: its JSON Schema, then what this version supports.

The errors never quote a value: somebody may have pasted a credential where a reference goes.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import yaml
from pydantic import ValidationError

from adlab.models import Installation

if TYPE_CHECKING:
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import ValidationError as JsonSchemaValidationError

# Their messages name properties, not values.
SAFE_MESSAGES = frozenset({"required", "additionalProperties"})


def find_installation_errors(text: str, validator: Draft202012Validator) -> tuple[str, ...]:
    """Find what is wrong in an installation file.

    Args:
        text: The file's content.
        validator: The validator of ``schemas/installation.schema.json``.

    Returns:
        The problems, without quoting any value; empty if the file is valid.
    """
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        return (f"not valid YAML{f' (line {mark.line + 1})' if mark else ''}",)
    return find_document_errors(document, validator)


def find_document_errors(document: object, validator: Draft202012Validator) -> tuple[str, ...]:
    """Find what is wrong in the content of an installation file.

    Args:
        document: The content, as it was parsed.
        validator: The validator of ``schemas/installation.schema.json``.

    Returns:
        The problems, without quoting any value; empty if the content is valid.
    """
    if not isinstance(document, dict):
        return ("the file must be a mapping",)
    errors = sorted(validator.iter_errors(document), key=lambda error: list(map(str, error.path)))
    if errors:
        return tuple(map(_describe, errors))
    try:
        Installation.model_validate(document)
    except ValidationError as exc:
        return tuple(
            f"{'.'.join(map(str, error['loc'])) or 'the file'}: {error['msg']}"
            for error in exc.errors()
        )
    return ()


def _describe(error: JsonSchemaValidationError) -> str:
    where = "/".join(map(str, error.path)) or "the file"
    if error.validator in SAFE_MESSAGES:
        return f"{where}: {error.message}"
    return f"{where}: must satisfy {error.validator} {json.dumps(error.validator_value)}"
