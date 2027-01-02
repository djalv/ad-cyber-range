"""Use case: check the control environment without changing anything (``adlab doctor``)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from importlib.util import find_spec
from typing import TYPE_CHECKING

from adlab.engine.catalog import load_catalog
from adlab.errors import CatalogError, InstallationError, ProviderError
from adlab.networking.controller import Controller
from adlab.networking.opnsense import OpnsenseGateway
from adlab.preflight import Check, Verdict, release_blocked
from adlab.preflight.platform import (
    PROBE_IMAGE,
    TESTED_TOOLS,
    check_api,
    check_gateway,
    check_memory,
    check_rights,
    check_routes,
    check_storage,
    check_tools,
    check_tunnel,
)
from adlab.providers.proxmox import build_api
from adlab.providers.proxmox_survey import ProxmoxSurvey
from adlab.service.checks import ask, conclude
from adlab.service.image_catalog import check_images
from adlab.service.journal import require_settled_platform
from adlab.service.scenarios import load_installation
from adlab.service.vault import list_readable_runs
from adlab.settings import CATALOG_PATH, installation_path, runs_dir

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path

    from adlab.engine.ports import ControllerSurvey, GatewaySurvey, ProviderSurvey
    from adlab.models import Installation
    from adlab.models.installation import Node

# Runtime dependencies the CLI cannot work without (``pyproject.toml`` dependencies).
REQUIRED_MODULES = ("typer", "rich", "pydantic", "yaml", "jinja2", "jsonschema")


@dataclass(frozen=True)
class Platform:
    """What the checks ask; the provider and the gateway need credentials, which may be missing."""

    provider: Callable[[], ProviderSurvey]
    gateway: Callable[[], GatewaySurvey]
    controller: ControllerSurvey


def build_platform() -> Platform:
    """Build the adapters that read this installation.

    Returns:
        The adapters.
    """
    return Platform(
        provider=lambda: ProxmoxSurvey(build_api()),
        gateway=OpnsenseGateway.from_environment,
        controller=Controller(),
    )


def check_environment(
    platform: Platform | None = None, catalog_path: Path = CATALOG_PATH
) -> list[Check]:
    """Check the software, the installation file and the platform it describes.

    Args:
        platform: What to ask; this machine's own if omitted.
        catalog_path: Catalog to load; defaults to the repository catalog.

    Returns:
        One result per check. A fact nobody could read is UNKNOWN, which blocks like FAIL.
    """
    checks = [*map(_check_module, REQUIRED_MODULES), _check_catalog(catalog_path)]
    try:
        installation = load_installation(installation_path())
    except InstallationError as exc:
        return [*checks, conclude("check.installation", Verdict.UNKNOWN, str(exc))]
    checks.append(conclude("check.installation", Verdict.PASS, installation.installation_id))
    platform = platform or build_platform()
    return [
        *checks,
        _check_changes(),
        _check_run_files(),
        *_check_provider(installation, platform),
        *_check_network(platform),
    ]


def environment_ready(checks: Iterable[Check]) -> bool:
    """Tell whether the environment is fit to continue.

    Args:
        checks: Results of :func:`check_environment`.

    Returns:
        False if any mandatory check is FAIL or UNKNOWN.
    """
    return not release_blocked(checks)


def _check_module(name: str) -> Check:
    is_found = find_spec(name) is not None
    verdict, detail = (Verdict.PASS, "importable") if is_found else (Verdict.FAIL, "not installed")
    return replace(
        conclude("check.python-module", verdict, detail, name), name=f"python module: {name}"
    )


def _check_catalog(catalog_path: Path) -> Check:
    try:
        families = load_catalog(catalog_path)
    except CatalogError as exc:
        return conclude("check.catalog", Verdict.FAIL, str(exc))
    return conclude("check.catalog", Verdict.PASS, f"{len(families)} families")


def _check_changes() -> Check:
    try:
        require_settled_platform()
    except ProviderError as exc:
        return conclude("check.platform-changes", Verdict.FAIL, str(exc))
    return conclude("check.platform-changes", Verdict.PASS, "none is unfinished")


def _check_run_files() -> Check:
    readable = list_readable_runs(runs_dir())
    if readable:
        detail = f"confidential files of {', '.join(readable)} are not encrypted"
        return conclude("check.run-files", Verdict.WARN, detail)
    return conclude("check.run-files", Verdict.PASS, "nothing confidential is readable")


def _check_provider(installation: Installation, platform: Platform) -> list[Check]:
    target = installation.deployment.targets[0]
    try:
        survey = platform.provider()
        api = survey.get_api()
    except ProviderError as exc:
        # Nothing else is asked: every question would wait for the same time-out.
        return [conclude("check.proxmox-api", Verdict.UNKNOWN, str(exc))]
    return [
        ask("check.proxmox-api", lambda: check_api(target, api, datetime.now(UTC))),
        ask("check.proxmox-rights", lambda: check_rights(target, survey.list_rights())),
        *(
            check
            for node in installation.resources.nodes
            for check in _check_node(node, installation, survey)
        ),
    ]


def _check_node(node: Node, installation: Installation, survey: ProviderSurvey) -> list[Check]:
    name = node.name
    target = installation.deployment.targets[0]
    min_free = installation.resources.storage_policy.min_free_percent
    images = {image.value: vm_id for image, vm_id in node.templates.items()}
    images[PROBE_IMAGE] = node.probe_template
    return [
        ask("check.node-memory", lambda: check_memory(node, survey.get_memory(name)), name),
        ask(
            "check.node-storage",
            lambda: check_storage(target, survey.get_storage(name, target.storage), min_free),
            name,
        ),
        ask("check.node-templates", lambda: check_images(images, name, survey), name),
    ]


def _check_network(platform: Platform) -> list[Check]:
    controller = platform.controller
    return [
        ask("check.tools", lambda: check_tools(controller.list_tools(TESTED_TOOLS))),
        ask(
            "check.gateway-api",
            lambda: check_gateway(platform.gateway().list_open_ways()),
        ),
        ask("check.tunnel", lambda: check_tunnel(controller.get_handshake_age())),
        ask("check.routes", lambda: check_routes(controller.list_routes())),
    ]
