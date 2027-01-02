"""How a document that an older version of adlab wrote becomes one of this version.

A step takes a document one version up. The version a document has now is one more than the number
of its steps, so whoever changes a model adds a step here and never edits an old one.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.states import RunState, access_allowed
from adlab.errors import VersionError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from typing import Any

    Document = Mapping[str, Any]
    Step = Callable[[Document], Document]

VERSION = "schema_version"


def _write_the_access_down(record: Document) -> Document:
    """Version 2 of a run's record says whether the access is open, and what the run holds."""
    entered = {entry["state"] for entry in record["history"]}
    # fail-closed (ADR-0012): what the first version left out may have been open.
    may_be_open = access_allowed(RunState(record["state"])) or RunState.ACTIVE.value in entered
    is_gone = record["state"] == RunState.DESTROYED.value
    return {"access_open": may_be_open and not is_gone, "reservations": [], **record}


def _keep_what_the_run_was(record: Document) -> Document:
    """Version 3 says with what a run was built and how each step went; version 2 did not know."""
    unknown: Document = {"images": {}, "tools": {}, "steps": []}
    return {**unknown, "used_resources": record.get("resources", []), **record}


def _give_each_failure_a_code(record: Document) -> Document:
    """Version 4 says what stopped a step with a code; what version 3 wrote has none."""
    return {**record, "steps": [{"code": "", **step} for step in record["steps"]]}


RUN_STEPS: tuple[Step, ...] = (
    _write_the_access_down,
    _keep_what_the_run_was,
    _give_each_failure_a_code,
)
INSTALLATION_STEPS: tuple[Step, ...] = ()  # installation.yaml is still in its first version


def needs_migration(document: Document, steps: Sequence[Step]) -> bool:
    """Tell whether an older version wrote a document.

    Args:
        document: The document, as it was read.
        steps: The steps of its kind.

    Returns:
        Whether there is a step to take. One without a usable version is its validator's business.

    Raises:
        VersionError: If a newer version wrote it.
    """
    version, current = document.get(VERSION), 1 + len(steps)
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        return False
    if version > current:
        msg = f"it has version {version}, and this adlab knows up to {current}: update the code"
        raise VersionError(msg)
    return version < current


def migrate(document: Document, steps: Sequence[Step]) -> dict[str, Any]:
    """Bring a document to the version of today.

    Args:
        document: The document, as it was read; it stays as it is.
        steps: The steps of its kind, from the first version on.

    Returns:
        The document in its new version, or an equal one if there is nothing to do.

    Raises:
        VersionError: If a newer version wrote it.
    """
    if not needs_migration(document, steps):
        return dict(document)
    for step in steps[document[VERSION] - 1 :]:
        document = step(document)
    return {**document, VERSION: 1 + len(steps)}
