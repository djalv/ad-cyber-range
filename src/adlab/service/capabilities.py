"""Use case: say what the platform supports and what a family needs, fit to leave the controller."""

from __future__ import annotations

from adlab.__about__ import __version__
from adlab.models import Capabilities, ListedFamily, Machine, Requirements
from adlab.preflight.host import TESTED_PROXMOX
from adlab.preflight.platform import TESTED_TOOLS
from adlab.service.catalog import check_fit, list_families
from adlab.service.sanitizing import build_sanitizer
from adlab.service.scenarios import load_scenario

MIB_PER_GIB = 1024


def describe_capabilities() -> Capabilities:
    """List the families, and whether each fits this installation.

    Returns:
        What ``adlab version`` and ``adlab catalog`` say, with sanitized notes.

    Raises:
        CatalogError: If the catalog cannot be loaded.
        ManifestError: If a family's files are invalid.
        RunError: If the pseudonyms have no key.
    """
    sanitizer = build_sanitizer()
    entries = [(family, check_fit(family)) for family in list_families()]
    return Capabilities(
        version=__version__,
        families=tuple(
            ListedFamily(**family.model_dump(), fits=fit.fits, note=sanitizer.apply(fit.note))
            for family, fit in entries
        ),
    )


def describe_requirements(scenario: str) -> Requirements:
    """Say what a family needs; nothing is planned or registered.

    Args:
        scenario: The family's identifier, e.g. ``AD-01``.

    Returns:
        Its machines without their names and addresses, and the tested versions.

    Raises:
        CatalogError: If the family is not in the catalog.
        CompileError: If its topology is not built yet.
        ManifestError: If its files are invalid.
        RunError: If the pseudonyms have no key.
    """
    _, definition = load_scenario(scenario)
    family = next(one for one in list_families() if one.id == scenario)  # it was just found
    machines = tuple(
        Machine(
            role=vm.role,
            image=vm.template.value,
            cores=vm.cpu,
            memory_mb=int(vm.memory_gb * MIB_PER_GIB),
            disk_gb=vm.disk_gb,
        )
        for vm in definition.vms.values()
    )
    fit = check_fit(family)
    return Requirements(
        family=family.id,
        machines=machines,
        memory_mb=sum(machine.memory_mb for machine in machines),
        fits=fit.fits,
        note=build_sanitizer().apply(fit.note),
        proxmox=TESTED_PROXMOX,
        tools=TESTED_TOOLS,
    )
