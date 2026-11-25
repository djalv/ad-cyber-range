"""Use case: check the control environment without changing anything (``adlab doctor``)."""

from __future__ import annotations

from importlib.util import find_spec
from typing import TYPE_CHECKING

from adlab.engine.catalog import load_catalog
from adlab.errors import CatalogError
from adlab.preflight import Check, Verdict, release_blocked
from adlab.settings import CATALOG_PATH

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

# Runtime dependencies the CLI cannot work without (``pyproject.toml`` dependencies).
REQUIRED_MODULES = ("typer", "rich", "pydantic", "yaml", "jinja2", "jsonschema")


def check_environment(catalog_path: Path = CATALOG_PATH) -> list[Check]:
    """Run the non-mutating checks available at milestone M0.

    Backend, VPN and firewall probes join this list with the provider adapters (M1).

    Args:
        catalog_path: Catalog to load; defaults to the repository catalog.

    Returns:
        One check per required module, plus one for the catalog.
    """
    checks = [_module_check(name) for name in REQUIRED_MODULES]
    checks.append(_catalog_check(catalog_path))
    return checks


def environment_ready(checks: Iterable[Check]) -> bool:
    """Tell whether the environment is fit to continue.

    Args:
        checks: Results of :func:`check_environment`.

    Returns:
        False if any mandatory check is FAIL or UNKNOWN.
    """
    return not release_blocked(checks)


def _module_check(name: str) -> Check:
    found = find_spec(name) is not None
    if found:
        return Check(f"python module: {name}", Verdict.PASS, "importable")
    return Check(f"python module: {name}", Verdict.FAIL, "not installed")


def _catalog_check(catalog_path: Path) -> Check:
    try:
        families = load_catalog(catalog_path)
    except CatalogError as exc:
        return Check("catalog", Verdict.FAIL, str(exc))
    return Check("catalog", Verdict.PASS, f"{len(families)} families")
