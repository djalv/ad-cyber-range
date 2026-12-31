"""A run's answer key: what a report is compared with once the engagement is over (ADR-0021).

It is sealed with a key of its own, so whoever opens the run's other files does not come across it,
and it outlives the run: a report may be reviewed after the machines are gone.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict

from adlab.errors import ProviderError
from adlab.service.files import write_private_bytes

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.ports import Sealer

INSTRUCTOR_FILE = "instructor.age"
PROBE = b"adlab"


class AnswerKey(BaseModel):
    """What the instructor knows and the student does not; it holds no password.

    Attributes:
        artifact_ids: The identifier each machine's target document carries, by machine.
    """

    # A validation error reaches the screen, and quoting the document would show the answers.
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    schema_version: Literal[1] = 1
    run_id: str
    scenario: str
    revision: int
    variant: str
    seed: int
    artifact_ids: dict[str, str]


def require_key(sealer: Sealer) -> None:
    """Check that an answer key can be read back, before there is a run to make one for.

    Args:
        sealer: The instructor's key.

    Raises:
        ProviderError: If it cannot.
    """
    if sealer.unseal(sealer.seal(PROBE)) != PROBE:
        msg = "what the instructor's key seals does not open to what was sealed"
        raise ProviderError(msg)


def write_answers(run_dir: Path, answers: AnswerKey, sealer: Sealer) -> None:
    """Seal a run's answer key in its directory, in place of an earlier one.

    Args:
        run_dir: The run's directory.
        answers: The answer key.
        sealer: The instructor's key.

    Raises:
        ProviderError: If it cannot be sealed.
    """
    sealed = sealer.seal(answers.model_dump_json(indent=2).encode())
    write_private_bytes(run_dir / INSTRUCTOR_FILE, sealed)
