"""Exception hierarchy shared by every layer.

Callers catch these types instead of library exceptions, so infrastructure details (YAML
parsers, HTTP clients, Terraform) never leak across layer boundaries.

This module belongs to the shared kernel: it must not import anything from ``adlab``.
"""


class AdlabError(Exception):
    """Base class for every error raised on purpose by adlab."""


class CatalogError(AdlabError):
    """The scenario catalog is missing, unreadable or breaks its contract."""


class SchemaError(AdlabError):
    """A JSON Schema shipped with the repository is missing or invalid."""


class ManifestError(AdlabError):
    """A scenario manifest cannot be parsed as a YAML mapping."""


class VersionError(AdlabError):
    """A document that a newer version of adlab wrote."""


class InstallationError(AdlabError):
    """The installation file is missing or invalid."""


class RunError(AdlabError):
    """A run cannot be found, read, written or created."""


class InvalidTransitionError(RunError):
    """The lifecycle does not allow the requested state change."""


class RunLockedError(RunError):
    """Another operation holds the installation lock."""


class CompileError(AdlabError):
    """A scenario cannot be compiled into a run for this installation."""


class CapacityError(CompileError):
    """The installation lacks the RAM the run needs."""


class ImageError(CompileError):
    """A template is missing, altered or expired, or the image catalog cannot be used."""


class ReportError(AdlabError):
    """A student's report cannot be read or is refused."""


class ReviewError(AdlabError):
    """A report cannot be reviewed: there is no reviewer, or its answer is no review."""


class ProviderError(AdlabError):
    """An infrastructure tool or API is missing, refused a request or failed."""


class HostsUnreachableError(ProviderError):
    """A host of the run did not answer; nothing else went wrong."""


class GateError(AdlabError):
    """A gate failed or could not be judged; the run stays closed."""


class ContainmentError(GateError):
    """The lab reaches something outside itself; the run is quarantined."""


class DeploymentError(AdlabError):
    """A deployment stopped half-way; the run is FAILED and its access stays closed."""


class DestructionError(AdlabError):
    """A run could not be destroyed completely; it is FAILED and still counts as active."""
