"""Contracts of the assistant's access: who may ask, and what the operator sees of it."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints

from adlab.models.approval import OperationRequest
from adlab.models.roles import Role

MAX_CLIENT_NAME = 100


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AssistantConsent(_Record):
    """The operator's yes to one identity.

    Attributes:
        role: Whom the clients work for.
        enabled_at: When it was given.
        configs: The clients' configuration files that adlab wrote to.
        may_request: Whether the clients may ask for an operation, which a person then approves.
    """

    role: Role
    enabled_at: AwareDatetime
    configs: tuple[str, ...] = ()
    may_request: bool = False


class AssistantCall(_Record):
    """The last request of a client.

    Attributes:
        at: When it was answered.
        client: What the client calls itself, which proves nothing.
        operation: What it asked; empty if there is no such operation.
        is_error: Whether it got an error instead of an answer.
    """

    at: AwareDatetime
    client: Annotated[str, StringConstraints(max_length=MAX_CLIENT_NAME)] = ""
    operation: str = ""
    is_error: bool = False


class AssistantAccess(_Record):
    """What one identity has now.

    Attributes:
        role: Whom the clients work for.
        enabled: Whether they get answers.
        mode: Whether they only read, or may also ask for an operation.
        enabled_at: Since when.
        configs: The clients' configuration files that adlab wrote to.
        last_call: The last request, if there was one.
    """

    role: Role
    enabled: bool
    mode: Literal["read-only", "requests"] = "read-only"
    enabled_at: AwareDatetime | None = None
    configs: tuple[str, ...] = ()
    last_call: AssistantCall | None = None


class AssistantStatus(_Record):
    """What each identity has now.

    Attributes:
        roles: One entry for each identity.
        request: What waits for a person, if something does.
    """

    roles: tuple[AssistantAccess, ...]
    request: OperationRequest | None = None
