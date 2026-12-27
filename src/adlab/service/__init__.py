"""Application service: the use cases every interface (CLI, TUI, MCP) calls.

This layer composes domain functions with infrastructure adapters and the repository
defaults from :mod:`adlab.settings`. It owns no presentation: interfaces render its results.
Interfaces must call this layer instead of reaching into the domain (enforced by
import-linter, see ``pyproject.toml``).
"""

from adlab.engine.compiler import CompiledRun
from adlab.service.access import export_access, revoke_access
from adlab.service.catalog import list_families
from adlab.service.deployments import (
    DeployedRun,
    DeploymentRequest,
    deploy_run,
    reset_run,
    resume_run,
)
from adlab.service.destructions import DestroyedRun, destroy_run
from adlab.service.environment import check_environment, environment_ready
from adlab.service.identities import IdentitiesResult, write_identities
from adlab.service.manifests import validate_manifests
from adlab.service.plans import plan_run
from adlab.service.runs import RunStatus, find_run_status
from adlab.validation.gates import GateResult

__all__ = [
    "CompiledRun",
    "DeployedRun",
    "DeploymentRequest",
    "DestroyedRun",
    "GateResult",
    "IdentitiesResult",
    "RunStatus",
    "check_environment",
    "deploy_run",
    "destroy_run",
    "environment_ready",
    "export_access",
    "find_run_status",
    "list_families",
    "plan_run",
    "reset_run",
    "resume_run",
    "revoke_access",
    "validate_manifests",
    "write_identities",
]
