"""Application service: the use cases every interface (CLI, TUI, MCP) calls.

This layer composes domain functions with infrastructure adapters and the repository
defaults from :mod:`adlab.settings`. It owns no presentation: interfaces render its results.
Interfaces must call this layer instead of reaching into the domain (enforced by
import-linter, see ``pyproject.toml``).
"""

from adlab.service.catalog import list_families
from adlab.service.environment import check_environment, environment_ready
from adlab.service.manifests import validate_manifests

__all__ = ["check_environment", "environment_ready", "list_families", "validate_manifests"]
