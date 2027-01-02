"""What closes a conversation about a run, and what an issue may take along (spec §14.8, §14.9)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from adlab.models.approval import OperationRequest
from adlab.models.diagnostic import (
    MAX_DIAGNOSTICS,
    MAX_REMEDIES,
    Code,
    Diagnostic,
    Operation,
    Remedy,
    RunId,
    ShortText,
)
from adlab.models.planning import FamilyId
from adlab.models.scenario import Mode


class SessionSummary(BaseModel):
    """Where things are: what an operator needs to go on, without the conversation.

    Attributes:
        run_id: The run; ``None`` if there is none.
        profile: Its family; ``None`` if there is no run, or if the mode hides it.
        state: The run's state; empty if there is no run, or if it cannot be read.
        operation: The last operation, which says whether it may be tried again.
        passed: The gates that passed, by their code.
        pending: The gates that did not, or were not judged yet, and what else is in the way.
        next_steps: What can be done now, as the register or the life cycle has it.
        request: What waits for a person, if something does.
        briefing: Where the student's contract is, or what writes it.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: RunId | None = None
    profile: FamilyId | None = None
    mode: Mode | None = None
    state: ShortText = ""
    operation: Operation | None = None
    passed: tuple[Code, ...] = ()
    pending: tuple[Code, ...] = ()
    next_steps: tuple[Remedy, ...] = Field(max_length=MAX_REMEDIES)
    request: OperationRequest | None = None
    briefing: ShortText = ""


class DiagnosticBundle(BaseModel):
    """What may leave with an issue. It is the whole file: nothing else goes along.

    Attributes:
        versions: Of adlab, of Python, and of the code and the tools that built the run.
        profile: The run's family; ``None`` if there is no run, or if the mode hides it.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    versions: dict[ShortText, ShortText]
    profile: FamilyId | None = None
    operation: Operation | None = None
    diagnostics: tuple[Diagnostic, ...] = Field(max_length=MAX_DIAGNOSTICS)
