"""The operations a client may ask for: a closed list, each with a closed schema.

To add one here is to publish it. It needs a use case that answers sanitized (ADR-0055), and a place
in the contract's tests. They only read. The one exception registers a request and starts nothing,
and it is only there if the operator agreed to that as well (ADR-0059).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from adlab import service
from adlab.errors import RequestError
from adlab.models import (
    Action,
    Briefing,
    Capabilities,
    ConfigurationCheck,
    Diagnosis,
    Plan,
    Preflight,
    Recommendation,
    RemediationOptions,
    RequestReceipt,
    Requirements,
    Role,
    SessionSummary,
)
from adlab.models.diagnostic import Code, RunId
from adlab.models.planning import PlanId
from adlab.models.scenario import SCENARIO_ID_PATTERN

if TYPE_CHECKING:
    from collections.abc import Mapping


MAX_CONFIGURATION = 64 * 1024  # bytes; the real ones have about two
MAX_MEMORY_GB = 4096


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


class MemoryArguments(NoArguments):
    """How much memory there is."""

    memory_gb: float | None = Field(
        default=None,
        gt=0,
        le=MAX_MEMORY_GB,
        description="GiB that are free on the host. Omitted: what the installation file gives.",
    )


class ConfigurationArguments(NoArguments):
    """The content of an installation file."""

    configuration: dict[str, Any] = Field(
        description="The content of installation.yaml as an object, as in "
        "schemas/installation.schema.json. Credentials do not belong in it, only references."
    )

    @field_validator("configuration")
    @classmethod
    def _require_sensible_size(cls, configuration: dict[str, Any]) -> dict[str, Any]:
        if len(json.dumps(configuration)) > MAX_CONFIGURATION:
            msg = f"it is larger than {MAX_CONFIGURATION} bytes"
            raise ValueError(msg)
        return configuration


class PlanArguments(NoArguments):
    """Which plan."""

    plan_id: PlanId = Field(description="The plan_id of create_plan.")


class CodeArguments(NoArguments):
    """Which problem."""

    code: Code = Field(description="The code of a diagnostic, such as error.capacity.")


class RequestArguments(NoArguments):
    """What a person is asked to allow. There is no room for a reason: it would be read there."""

    action: Action = Field(strict=False, description="What to do with the plan.")
    plan_id: PlanId = Field(description="The plan_id of create_plan, which has to be ready.")


@dataclass(frozen=True)
class Operation:
    """Something a client may ask, which changes nothing on the platform.

    Attributes:
        description: What the model that chooses it reads.
        arguments: What it takes; anything else is refused.
        answer: What it gives.
        ask: The use case, with its arguments checked.
        for_student: Whether a student's assistant has it too.
        is_request: Whether it asks a person for something, instead of only reading.
    """

    name: str
    description: str
    arguments: type[BaseModel]
    answer: type[BaseModel]
    ask: Callable[[Any], BaseModel]
    for_student: bool = False
    is_request: bool = False


OPERATIONS = (
    Operation(
        "get_capabilities",
        "The version of adlab and its scenario families: level, number of machines, status, and "
        "whether each fits this installation.",
        NoArguments,
        Capabilities,
        lambda _arguments: service.describe_capabilities(),
    ),
    Operation(
        "get_requirements",
        "What one family needs: its machines, their memory and disks, and the versions of "
        "Proxmox VE and of the tools the lab was tested with.",
        FamilyArguments,
        Requirements,
        lambda arguments: service.describe_requirements(arguments.family),
    ),
    Operation(
        "run_preflight",
        "Check the controller, the Proxmox host, the gateway and the tunnel now, and change "
        "nothing. It may take a minute if one of them does not answer.",
        NoArguments,
        Preflight,
        lambda _arguments: service.run_preflight(),
    ),
    Operation(
        "get_diagnostics",
        "Everything that is wrong: the checks of run_preflight, the gates of a run and what "
        "stopped it, each with its impact and its remedies.",
        RunArguments,
        Diagnosis,
        lambda arguments: service.collect_diagnostics(arguments.run_id),
    ),
    Operation(
        "get_operation",
        "The last operation on a run: its phase, how it went and, if it failed, why.",
        RunArguments,
        Diagnosis,
        lambda arguments: service.find_operation(arguments.run_id),
    ),
    Operation(
        "get_health",
        "The recorded verdict of each gate of a run. The machines are not asked again.",
        RunArguments,
        Diagnosis,
        lambda arguments: service.find_health(arguments.run_id),
    ),
    Operation(
        "get_summary",
        "Where a run is, to close a conversation: its profile and state, the gates that passed, "
        "what is pending, the next steps, what waits for the operator and where the briefing is.",
        RunArguments,
        SessionSummary,
        lambda arguments: service.summarize_session(arguments.run_id),
    ),
    Operation(
        "recommend_profile",
        "Which families fit the memory there is, and what the others lack. A family has one size, "
        "the one it was tested with: never suggest to run it with less.",
        MemoryArguments,
        Recommendation,
        lambda arguments: service.recommend_profile(arguments.memory_gb),
    ),
    Operation(
        "validate_configuration",
        "Check the content of an installation file: its schema, overlapping networks, and what "
        "this version supports. Nothing is written, and the operator saves it with adlab init.",
        ConfigurationArguments,
        ConfigurationCheck,
        lambda arguments: service.check_configuration(arguments.configuration),
    ),
    Operation(
        "create_plan",
        "What deploying a family would change, cost and risk, and what blocks it now. Nothing is "
        "created, and the plan approves nothing. It asks the host, like run_preflight.",
        FamilyArguments,
        Plan,
        lambda arguments: service.create_plan(arguments.family),
    ),
    Operation(
        "get_plan",
        "A plan of create_plan, with what blocks it now. An error if it is not what would be done "
        "any more.",
        PlanArguments,
        Plan,
        lambda arguments: service.find_plan(arguments.plan_id),
    ),
    Operation(
        "get_remediation_options",
        "What can be done about the code of a diagnostic, and whether a person has to approve it "
        "at the terminal. There are no other ways.",
        CodeArguments,
        RemediationOptions,
        lambda arguments: service.get_remediation_options(arguments.code),
    ),
    Operation(
        "get_student_briefing",
        "The contract of a run, as its student got it: the client, the questions, the scope, the "
        "rules and how it is graded.",
        RunArguments,
        Briefing,
        lambda arguments: service.find_briefing(arguments.run_id),
        for_student=True,
    ),
    Operation(
        "request_operation",
        "Ask the operator to carry out a plan. Nothing is started, and you cannot approve it: give "
        "the operator approve_with, which is typed at the terminal of the controller. It is for "
        "this plan only, and expires.",
        RequestArguments,
        RequestReceipt,
        lambda arguments: service.request_operation(arguments.action, arguments.plan_id),
        is_request=True,
    ),
)


@dataclass(frozen=True)
class Answer:
    """What goes back to the client.

    Attributes:
        document: What was asked for, or a diagnostic that says why there is no answer.
    """

    document: BaseModel
    is_error: bool = False


def list_operations(role: Role) -> tuple[Operation, ...]:
    """List what a client may ask.

    Args:
        role: Whom it works for.

    Returns:
        Its operations. The others do not exist for it.
    """
    if role is Role.STUDENT:
        return tuple(operation for operation in OPERATIONS if operation.for_student)
    if service.may_request(role):
        return OPERATIONS
    return tuple(operation for operation in OPERATIONS if not operation.is_request)


def answer_request(
    name: str, arguments: Mapping[str, object], role: Role = Role.OPERATOR, client: str = ""
) -> Answer:
    """Answer one request of a client.

    Args:
        name: The operation, as the client names it.
        arguments: Its arguments, as the client sent them.
        role: Whom the client works for.
        client: What the client calls itself.

    Returns:
        The answer. It never raises: a message that nobody sanitized would reach the client, or
        the log that the client keeps.
    """
    known = ""
    try:
        service.require_assistant(role)
        operation = _find_operation(name, role)
        known = operation.name
        answer = Answer(operation.ask(_check_arguments(operation, arguments)))
    except Exception as exc:  # noqa: BLE001  # the boundary: see Returns
        answer = Answer(service.describe_error(exc), is_error=True)
    service.record_call(role, client, known, is_error=answer.is_error)
    return answer


def _find_operation(name: str, role: Role) -> Operation:
    offered = {operation.name: operation for operation in list_operations(role)}
    operation = offered.get(name)
    if operation is None:
        msg = f"there is no operation {name!r}; there are {', '.join(offered)}"
        raise RequestError(msg)
    return operation


def _check_arguments(operation: Operation, arguments: Mapping[str, object]) -> BaseModel:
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
