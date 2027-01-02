"""Exception hierarchy shared by every layer.

Each type has a code, which stays the same when a message changes: :mod:`adlab.preflight.register`
says what it means and what can be done about it.

Callers catch these types instead of library exceptions, so infrastructure details (YAML
parsers, HTTP clients, Terraform) never leak across layer boundaries.

This module belongs to the shared kernel: it must not import anything from ``adlab``.
"""

from typing import ClassVar


class AdlabError(Exception):
    """Base class for every error raised on purpose by adlab."""

    code: ClassVar[str] = "error.unexpected"


class CatalogError(AdlabError):
    """The scenario catalog is missing, unreadable or breaks its contract."""

    code = "error.catalog"


class SchemaError(AdlabError):
    """A JSON Schema shipped with the repository is missing or invalid."""

    code = "error.schema"


class ManifestError(AdlabError):
    """A scenario manifest cannot be parsed as a YAML mapping."""

    code = "error.manifest"


class VersionError(AdlabError):
    """A document that a newer version of adlab wrote."""

    code = "error.version"


class InstallationError(AdlabError):
    """The installation file is missing or invalid."""

    code = "error.installation"


class RunError(AdlabError):
    """A run cannot be found, read, written or created."""

    code = "error.run"


class InvalidTransitionError(RunError):
    """The lifecycle does not allow the requested state change."""

    code = "error.run-state"


class RunLockedError(RunError):
    """Another operation holds the installation lock."""

    code = "error.run-locked"


class CompileError(AdlabError):
    """A scenario cannot be compiled into a run for this installation."""

    code = "error.plan"


class AssistantOffError(AdlabError):
    """Nobody agreed to an AI client, or somebody took it back."""

    code = "error.assistant-off"


class AssistantConfigError(AdlabError):
    """An AI client cannot be given, or rid of, the address of the server."""

    code = "error.assistant-config"


class ApprovalError(AdlabError):
    """Nobody allowed this, or not any more, or not this much."""

    code = "error.approval"


class PlanBlockedError(AdlabError):
    """Something is against a plan now."""

    code = "error.plan-blocked"


class PlanChangedError(AdlabError):
    """A plan is not what would be done any more."""

    code = "error.plan-changed"


class CapacityError(CompileError):
    """The installation lacks the RAM the run needs."""

    code = "error.capacity"


class ImageError(CompileError):
    """A template is missing, altered or expired, or the image catalog cannot be used."""

    code = "error.image"


class ReportError(AdlabError):
    """A student's report cannot be read or is refused."""

    code = "error.report"


class ReviewError(AdlabError):
    """A report cannot be reviewed: there is no reviewer, or its answer is no review."""

    code = "error.review"


class ProviderError(AdlabError):
    """An infrastructure tool or API is missing, refused a request or failed."""

    code = "error.provider"


class CredentialsError(ProviderError):
    """A provider does not know the account, or the account may not do this."""

    code = "error.credentials"


class HostsUnreachableError(ProviderError):
    """A host of the run did not answer; nothing else went wrong."""

    code = "error.hosts-unreachable"


class GateError(AdlabError):
    """A gate failed or could not be judged; the run stays closed."""

    code = "error.gate"


class ContainmentError(GateError):
    """The lab reaches something outside itself; the run is quarantined."""

    code = "error.containment"


class DeploymentError(AdlabError):
    """A deployment stopped half-way; the run is FAILED and its access stays closed."""

    code = "error.deployment"


class DestructionError(AdlabError):
    """A run could not be destroyed completely; it is FAILED and still counts as active."""

    code = "error.destruction"


class RequestError(AdlabError):
    """A request of the assistant's client is not in the contract."""

    code = "error.request"


def find_code(cause: BaseException) -> str:
    """Find the code of what stopped an operation.

    Args:
        cause: What stopped it.

    Returns:
        The code of an error of adlab; otherwise whether a person or the system did it.
    """
    if isinstance(cause, AdlabError):
        return cause.code
    return "error.interrupted" if isinstance(cause, KeyboardInterrupt) else "error.system"
