"""What the operator agreed to for the assistant: one file for each identity (ADR-0058)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import ValidationError

from adlab.models.assistant import AssistantConsent
from adlab.settings import assistant_dir

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.models.roles import Role


def consent_path(role: Role) -> Path:
    """Say where the consent for an identity is.

    Args:
        role: Whom the clients work for.

    Returns:
        The file, which exists only while somebody agrees.
    """
    return assistant_dir() / f"{role.value}.json"


def load_consent(role: Role) -> AssistantConsent | None:
    """Read what was agreed to, as it is now.

    Args:
        role: Whom the clients work for.

    Returns:
        The consent; ``None`` if there is none, or none that can be read.
    """
    try:
        return AssistantConsent.model_validate_json(consent_path(role).read_bytes())
    except (OSError, ValidationError):
        return None
