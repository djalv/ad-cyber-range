"""Contracts of what a client asks for and what a person allows (ADR-0017, ADR-0059)."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, computed_field

from adlab.models.diagnostic import RunId
from adlab.models.planning import Cost, FamilyId, PlanId
from adlab.models.roles import Role
from adlab.models.scenario import Mode

RequestId = Annotated[str, StringConstraints(pattern=r"^req-[0-9a-f]{12}$")]


class Action(StrEnum):
    """What a client may ask for. To add one here is to let a model propose it."""

    DEPLOY = "deploy"


class _Bound(BaseModel):
    """What a request is about, and an approval is bound to.

    Attributes:
        plan_id: The plan, and no later one of the same family.
        run_id: The one run that may be made.
        variant: Always the safe one: an exercise is the operator's own choice.
        requested_by: Whom the client works for.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    request_id: RequestId
    action: Action
    plan_id: PlanId
    family: FamilyId
    revision: int
    run_id: RunId
    variant: str
    mode: Mode
    requested_by: Role


class OperationRequest(_Bound):
    """Something a client asked for. Nothing was done, and nobody agreed yet.

    Attributes:
        cost: What the plan takes, and the most an approval of it allows.
    """

    cost: Cost
    requested_at: AwareDatetime
    expires_at: AwareDatetime


class RequestReceipt(OperationRequest):
    """What the client gets: the request, and what its operator has to type."""

    @computed_field  # type: ignore[prop-decorator]
    @property
    def approve_with(self) -> str:
        """The command for the operator, at the terminal of the controller."""
        return f"adlab approve {self.request_id}"


class Approval(_Bound):
    """A person's yes to one request.

    Attributes:
        approved_by: The account at the terminal.
        expires_at: When it is worth nothing any more, used or not.
        limit: The most the run may take.
    """

    approved_by: str
    approved_at: AwareDatetime
    expires_at: AwareDatetime
    limit: Cost
