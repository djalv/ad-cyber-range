"""Use case: go from what a host has to a plan somebody can approve, fit to leave the controller.

It is ``adlab plan`` with what is against it, and nothing here changes anything. A family has one
size, the tested one: if it does not fit, the answer is what is missing, and never a smaller one.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import timedelta
from typing import TYPE_CHECKING

from adlab.__about__ import __version__
from adlab.engine.capacity import MIB_PER_GIB, SAFETY_MARGIN, available_mb
from adlab.errors import (
    CapacityError,
    ImageError,
    InstallationError,
    InvalidTransitionError,
    PlanChangedError,
    ProviderError,
)
from adlab.models import (
    ConfigurationCheck,
    Cost,
    FamilyStatus,
    Machine,
    Plan,
    Profile,
    Recommendation,
    Verdict,
)
from adlab.models.planning import MAX_ERRORS
from adlab.service.admission import require_room
from adlab.service.catalog import check_fit, list_families
from adlab.service.diagnostics import describe_check, diagnose
from adlab.service.environment import check_environment
from adlab.service.plans import plan_run
from adlab.service.requests import DeploymentRequest, load_request
from adlab.service.runs import find_record
from adlab.service.sanitizing import build_sanitizer, sign_content
from adlab.service.scenarios import INSTALLATION_SCHEMA, load_installation, load_scenario
from adlab.settings import installation_path
from adlab.validation.installation_check import find_document_errors
from adlab.validation.manifest_check import load_schema_validator

if TYPE_CHECKING:
    from collections.abc import Iterator

    from adlab.engine.compiler import CompiledRun
    from adlab.engine.sanitizer import Sanitizer
    from adlab.models import Diagnostic, Family, Installation
    from adlab.models.planning import Limit

PLAN_DIGITS = 12
RISKS = (
    "The lab is there to be attacked, and some variants are vulnerable on purpose. Nobody gets "
    "access before gate G2 has shown that it reaches nothing outside itself.",
    "If the deployment stops half-way, its machines stay until it is resumed or destroyed.",
    "While the run exists, no other one can be deployed.",
)


def recommend_profile(memory_gb: float | None = None) -> Recommendation:
    """Compare every family whose lab is built with the memory there is.

    Args:
        memory_gb: The memory that is free on the host, in GiB. A tenth of it stays free. What the
            installation file gives to a run still counts, if there is one.

    Returns:
        What fits, and what the others lack. It does not say which ones were trained, because that
        would give a hidden run away.

    Raises:
        CatalogError: If the catalog cannot be loaded.
        ManifestError: If a family's files are invalid.
        RunError: If the pseudonyms have no key.
    """
    sanitizer, installation = build_sanitizer(), _find_installation()
    budget, limit = _find_budget(memory_gb, installation)
    profiles = tuple(
        _compare(family, budget, sanitizer, is_described=installation is not None)
        for family in list_families()
        if family.status is not FamilyStatus.planned
    )
    recommended = next((profile.family for profile in profiles if profile.fits), None)
    return Recommendation(
        available_mb=budget, limited_by=limit, recommended=recommended, profiles=profiles
    )


def check_configuration(document: object) -> ConfigurationCheck:
    """Check the content of an installation file without writing it.

    Args:
        document: The content.

    Returns:
        What ``adlab init`` would say of it, sanitized.

    Raises:
        SchemaError: If the schema itself is missing or invalid.
        RunError: If the pseudonyms have no key.
    """
    sanitizer = build_sanitizer()
    errors = find_document_errors(document, load_schema_validator(INSTALLATION_SCHEMA))
    return ConfigurationCheck(
        valid=not errors, errors=tuple(sanitizer.apply(error) for error in errors[:MAX_ERRORS])
    )


def create_plan(scenario: str) -> Plan:
    """Say what deploying a family would do, and what is against it now.

    Args:
        scenario: The family's identifier, e.g. ``AD-01``.

    Returns:
        The plan. It is stored nowhere: the same question gives the same plan again.

    Raises:
        CapacityError: If the installation file does not give a run the memory the family needs.
        AdlabError: If the family cannot be planned at all.
    """
    active = find_record()
    load_request(DeploymentRequest(scenario))  # refuses a family whose lab is not built
    run, sanitizer = plan_run(scenario), build_sanitizer()
    blockers = [
        describe_check(check, sanitizer) for check in check_environment() if check.blocks_release
    ]
    if active is not None:
        evidence = f"{active.run_id} is {active.state.value}, and there is one run at a time"
        blockers.append(diagnose(InvalidTransitionError.code, Verdict.FAIL, evidence))
    if all(blocker.code != "check.proxmox-api" for blocker in blockers):
        blockers += _ask_for_room(run, sanitizer)  # else it would wait for the same time-out
    return Plan(
        plan_id=name_plan(run),
        family=run.scenario,
        revision=run.revision,
        run_id=run.run_id,
        machines=tuple(
            Machine(
                role=vm.role,
                image=vm.template.value,
                cores=vm.cores,
                memory_mb=vm.memory_mb,
                disk_gb=vm.disk_gb,
            )
            for vm in run.vms
        ),
        changes=tuple(map(sanitizer.apply, _list_changes(run))),
        cost=measure_cost(run),
        risks=RISKS,
        ready=not blockers,
        blockers=tuple(blockers),
    )


def find_plan(plan_id: str) -> Plan:
    """Make a plan again, if it is still what would be done.

    Args:
        plan_id: The one :func:`create_plan` gave.

    Returns:
        The plan, with what is against it now.

    Raises:
        PlanChangedError: If the family, the installation or the next run is another one by now.
        AdlabError: If the family cannot be planned at all.
    """
    plan = create_plan(plan_id.rpartition("-")[0].upper())
    if plan.plan_id != plan_id:
        msg = f"{plan_id} is not the plan of {plan.family} any more"
        raise PlanChangedError(msg)
    return plan


def name_plan(run: CompiledRun) -> str:
    """Name a plan after everything it stands for, so that an approval cannot outlive it.

    Args:
        run: The compiled run.

    Returns:
        The id. It follows the version of adlab and the installation too.

    Raises:
        InstallationError: If there is no valid installation file.
        RunError: If the pseudonyms have no key.
    """
    installation = load_installation(installation_path()).model_dump(mode="json")
    content = json.dumps([__version__, asdict(run), installation], sort_keys=True, default=str)
    return f"{run.scenario.lower()}-{sign_content(content)[:PLAN_DIGITS]}"


def measure_cost(run: CompiledRun) -> Cost:
    """Add up what a run takes while it exists.

    Args:
        run: The compiled run.

    Returns:
        Its cost.
    """
    return Cost(
        memory_mb=sum(load.needed_mb for load in run.loads),
        disk_gb=sum(vm.disk_gb for vm in run.vms),
        minutes=round(run.estimated_time / timedelta(minutes=1)),
        cloud_usd=0,  # the host is the operator's own
    )


def _find_installation() -> Installation | None:
    try:
        return load_installation(installation_path())
    except InstallationError:
        return None  # the note of each family says why


def _find_budget(
    memory_gb: float | None, installation: Installation | None
) -> tuple[int | None, Limit | None]:
    """Find what a run may take, in MiB: the least of what was given and what is declared."""
    budgets: list[tuple[int, Limit]] = []
    if memory_gb is not None:
        budgets.append((int(memory_gb * (1 - SAFETY_MARGIN) * MIB_PER_GIB), "free memory"))
    if installation is not None:
        # A run lives on one node, the first one (ADR-0024 is not accepted yet).
        budgets.append((available_mb(installation.resources.nodes[0]), "installation file"))
    return min(budgets, default=(None, None))


def _compare(
    family: Family, budget: int | None, sanitizer: Sanitizer, *, is_described: bool
) -> Profile:
    _, definition = load_scenario(family.id)
    machines = definition.vms.values()
    needed = sum(int(vm.memory_gb * MIB_PER_GIB) for vm in machines)
    missing = 0 if budget is None else max(0, needed - budget)
    fit = check_fit(family)
    notes = [f"it needs {needed} MiB and a run may take {budget}"] if missing else []
    if fit.fits is None:
        notes.append(fit.note)
    fits = fit.fits
    if not is_described and budget is not None:
        fits = True  # as far as the memory goes, which is all that is known
    return Profile(
        family=family.id,
        codename=family.codename,
        memory_mb=needed,
        disk_gb=sum(vm.disk_gb for vm in machines),
        fits=False if missing else fits,
        missing_mb=missing,
        note=sanitizer.apply("; ".join(notes)),
    )


def _ask_for_room(run: CompiledRun, sanitizer: Sanitizer) -> Iterator[Diagnostic]:
    try:
        require_room(run)
    except (CapacityError, ImageError) as exc:
        yield diagnose(exc.code, Verdict.FAIL, sanitizer.apply(str(exc)))
    except ProviderError as exc:
        yield diagnose(exc.code, Verdict.UNKNOWN, sanitizer.apply(str(exc)))


def _list_changes(run: CompiledRun) -> Iterator[str]:
    for load in run.loads:
        roles = [vm.role for vm in run.vms if vm.node == load.node]
        yield f"{len(roles)} machines are created on {load.node}: {', '.join(roles)}"
    yield "the gateway lets the controller into the lab while it configures them, and only then"
    yield f"{len(run.probes)} small machines that test the containment are created and removed"
