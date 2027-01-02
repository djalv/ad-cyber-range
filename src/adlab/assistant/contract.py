"""The operations a client may ask for: a closed list, each with a closed schema.

To add one here is to publish it. It needs a use case that only reads and that answers sanitized
(ADR-0055), and a place in the contract's tests.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from adlab import service
from adlab.errors import RequestError
from adlab.models import Capabilities, Diagnosis, Preflight, Requirements
from adlab.models.diagnostic import RunId
from adlab.models.scenario import SCENARIO_ID_PATTERN

if TYPE_CHECKING:
    from collections.abc import Mapping


class NoArguments(BaseModel):
    """What an operation without arguments takes."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class RunArguments(NoArguments):
    """Which run."""

    run_id: RunId | None = Field(default=None, description="The run; the active one if omitted.")


class FamilyArguments(NoArguments):
    """Which family."""

    family: str = Field(
        pattern=SCENARIO_ID_PATTERN, description="A family of get_capabilities, such as AD-01."
    )


@dataclass(frozen=True)
class ReadOperation:
    """Something a client may ask, which changes nothing.

    Attributes:
        description: What the model that chooses it reads.
        arguments: What it takes; anything else is refused.
        answer: What it gives.
        ask: The use case, with its arguments checked.
    """

    name: str
    description: str
    arguments: type[BaseModel]
    answer: type[BaseModel]
    ask: Callable[[Any], BaseModel]


OPERATIONS = (
    ReadOperation(
        "get_capabilities",
        "The version of adlab and its scenario families: level, number of machines, status, and "
        "whether each fits this installation.",
        NoArguments,
        Capabilities,
        lambda _arguments: service.describe_capabilities(),
    ),
    ReadOperation(
        "get_requirements",
        "What one family needs: its machines, their memory and disks, and the versions of "
        "Proxmox VE and of the tools the lab was tested with.",
        FamilyArguments,
        Requirements,
        lambda arguments: service.describe_requirements(arguments.family),
    ),
    ReadOperation(
        "run_preflight",
        "Check the controller, the Proxmox host, the gateway and the tunnel now, and change "
        "nothing. It may take a minute if one of them does not answer.",
        NoArguments,
        Preflight,
        lambda _arguments: service.run_preflight(),
    ),
    ReadOperation(
        "get_diagnostics",
        "Everything that is wrong: the checks of run_preflight, the gates of a run and what "
        "stopped it, each with its impact and its remedies.",
        RunArguments,
        Diagnosis,
        lambda arguments: service.collect_diagnostics(arguments.run_id),
    ),
    ReadOperation(
        "get_operation",
        "The last operation on a run: its phase, how it went and, if it failed, why.",
        RunArguments,
        Diagnosis,
        lambda arguments: service.find_operation(arguments.run_id),
    ),
    ReadOperation(
        "get_health",
        "The recorded verdict of each gate of a run. The machines are not asked again.",
        RunArguments,
        Diagnosis,
        lambda arguments: service.find_health(arguments.run_id),
    ),
)
BY_NAME = {operation.name: operation for operation in OPERATIONS}


@dataclass(frozen=True)
class Answer:
    """What goes back to the client.

    Attributes:
        document: What was asked for, or a diagnostic that says why there is no answer.
    """

    document: BaseModel
    is_error: bool = False


def answer_request(name: str, arguments: Mapping[str, object]) -> Answer:
    """Answer one request of a client.

    Args:
        name: The operation, as the client names it.
        arguments: Its arguments, as the client sent them.

    Returns:
        The answer. It never raises: a message that nobody sanitized would reach the client, or
        the log that the client keeps.
    """
    try:
        operation = _find_operation(name)
        return Answer(operation.ask(_check_arguments(operation, arguments)))
    except Exception as exc:  # noqa: BLE001  # the boundary: see Returns
        return Answer(service.describe_error(exc), is_error=True)


def _find_operation(name: str) -> ReadOperation:
    operation = BY_NAME.get(name)
    if operation is None:
        msg = f"there is no operation {name!r}; there are {', '.join(BY_NAME)}"
        raise RequestError(msg)
    return operation


def _check_arguments(operation: ReadOperation, arguments: Mapping[str, object]) -> BaseModel:
    try:
        return operation.arguments.model_validate(arguments)
    except ValidationError as exc:
        # Which field, and never what was in it: a client may have sent a secret by mistake.
        wrong = "; ".join(
            f"{'.'.join(map(str, error['loc']))}: {error['msg']}"
            for error in exc.errors(include_input=False, include_url=False, include_context=False)
        )
        msg = f"{operation.name} does not take these arguments: {wrong}"
        raise RequestError(msg) from None
