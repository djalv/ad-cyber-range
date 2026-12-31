"""Use case: check the control environment without changing anything (``adlab doctor``)."""

from __future__ import annotations

from dataclasses import dataclass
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
from adlab.service.checks import (
    ACCOUNT_GUIDE,
    CHANGES_GUIDE,
    FILES_GUIDE,
    GATEWAY_GUIDE,
    IMAGES_GUIDE,
    TOOLS_GUIDE,
    TUNNEL_GUIDE,
    ask,
)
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
        fix = "run adlab init on the controller; a machine that only develops needs none"
        return [*checks, Check("installation", Verdict.UNKNOWN, str(exc), fix=fix)]
    checks.append(Check("installation", Verdict.PASS, installation.installation_id))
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
    found = find_spec(name) is not None
    if found:
        return Check(f"python module: {name}", Verdict.PASS, "importable")
    fix = 'run pip install -e ".[dev,tui,runner]"'
    return Check(f"python module: {name}", Verdict.FAIL, "not installed", fix=fix)


def _check_catalog(catalog_path: Path) -> Check:
    try:
        families = load_catalog(catalog_path)
    except CatalogError as exc:
        return Check("catalog", Verdict.FAIL, str(exc), fix="see git status scenarios/")
    return Check("catalog", Verdict.PASS, f"{len(families)} families")


def _check_changes() -> Check:
    try:
        require_settled_platform()
    except ProviderError as exc:
        return Check("platform changes", Verdict.FAIL, str(exc), fix=CHANGES_GUIDE)
    return Check("platform changes", Verdict.PASS, "none is unfinished")


def _check_run_files() -> Check:
    readable = list_readable_runs(runs_dir())
    if readable:
        detail = f"confidential files of {', '.join(readable)} are not encrypted"
        return Check("files of the runs", Verdict.WARN, detail, fix=FILES_GUIDE)
    return Check("files of the runs", Verdict.PASS, "nothing confidential is readable")


def _check_provider(installation: Installation, platform: Platform) -> list[Check]:
    target = installation.deployment.targets[0]
    fix = f"{ACCOUNT_GUIDE}, The secret store"
    try:
        survey = platform.provider()
        api = survey.get_api()
    except ProviderError as exc:
        # Nothing else is asked: every question would wait for the same time-out.
        return [Check("proxmox api", Verdict.UNKNOWN, str(exc), fix=fix)]
    return [
        ask("proxmox api", fix, lambda: check_api(target, api, datetime.now(UTC))),
        ask("proxmox rights", ACCOUNT_GUIDE, lambda: check_rights(target, survey.list_rights())),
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
        ask(
            f"memory of {name}",
            f"{ACCOUNT_GUIDE}, Reading a node's memory",
            lambda: check_memory(node, survey.get_memory(name)),
        ),
        ask(
            f"storage of {name}",
            "see docs/capacity.md",
            lambda: check_storage(target, survey.get_storage(name, target.storage), min_free),
        ),
        ask(
            f"templates of {name}",
            IMAGES_GUIDE,
            lambda: check_images(images, name, survey),
        ),
    ]


def _check_network(platform: Platform) -> list[Check]:
    controller = platform.controller
    return [
        ask("tools", TOOLS_GUIDE, lambda: check_tools(controller.list_tools(TESTED_TOOLS))),
        ask(
            "gateway api",
            f"{GATEWAY_GUIDE}, The engine's API user",
            lambda: check_gateway(platform.gateway().list_open_ways()),
        ),
        ask("tunnel", TUNNEL_GUIDE, lambda: check_tunnel(controller.get_handshake_age())),
        ask("routes", TUNNEL_GUIDE, lambda: check_routes(controller.list_routes())),
    ]
