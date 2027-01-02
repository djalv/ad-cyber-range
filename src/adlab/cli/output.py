"""What the CLI prints: tables for people, JSON for scripts.

The JSON objects are an interface (docs/guides/command-line.md): a key may be added, and none is
renamed or removed without a note in the changelog.
"""

from __future__ import annotations

import json
from datetime import UTC, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import typer
from pydantic import TypeAdapter
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from adlab.models import Retry
from adlab.service import Fit, describe_change

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from rich.console import JustifyMethod

    from adlab.models import AssistantAccess, AssistantStatus, Diagnosis, Family
    from adlab.service import (
        Check,
        CompiledRun,
        DeployedRun,
        Fact,
        FactSheet,
        GateResult,
        InstallationPlan,
        InstallationResult,
        ListedImage,
        ManifestResult,
        OpenRequest,
        PastRun,
        Retest,
        ReviewSheet,
        RunLog,
        RunStatus,
        Step,
        StepRun,
    )

STATUS_STYLE = {
    "validated": "green",
    "experimental": "yellow",
    "awaiting regression": "yellow",
    "planned": "dim",
    "retired": "dim",
}
VERDICT_STYLE = {"PASS": "green", "WARN": "yellow", "FAIL": "red", "UNKNOWN": "red"}
FIT_LABEL = {True: "[green]yes[/]", False: "[red]no[/]", None: "[dim]-[/]"}
MIB_PER_GIB = 1024
MINUTES_PER_HOUR = 60

console = Console()
errors = Console(stderr=True)  # so a script never reads an error as a result


def print_json(value: object) -> None:
    """Print a value as JSON.

    Args:
        value: Anything the use cases return, alone or inside dictionaries and lists.
    """
    # Not through Rich, which wraps lines at the terminal's width.
    document = TypeAdapter(Any).dump_python(value, mode="json")
    typer.echo(json.dumps(document, indent=2, ensure_ascii=False))


def describe_family(family: Family, fit: Fit) -> dict[str, object]:
    """Build the JSON object of a family.

    Args:
        family: The family.
        fit: Whether it fits this installation.

    Returns:
        The catalog's entry, with the answer in it.
    """
    return {**family.model_dump(), "fits": fit.fits, "note": fit.note}


def describe_plan(run: CompiledRun, room: Fit) -> dict[str, object]:
    """Build the JSON object of a planned run.

    Args:
        run: The compiled run.
        room: Whether the nodes have room for it now.

    Returns:
        What the run needs; never its seed.
    """
    return {
        "run_id": run.run_id,
        "scenario": run.scenario,
        "revision": run.revision,
        "domain": run.dns_domain,
        "minutes": round(run.estimated_time / timedelta(minutes=1)),
        "memory": run.loads,
        "room": room,
        "vms": [
            {
                "name": vm.name,
                "role": vm.role,
                "segment": vm.segment,
                "vlan": vm.vlan_id,
                "address": vm.address.ip,
                "image": vm.template,
                "cores": vm.cores,
                "memory_mb": vm.memory_mb,
                "disk_gb": vm.disk_gb,
            }
            for vm in run.vms
        ],
    }


def print_catalog(entries: Sequence[tuple[Family, Fit]]) -> None:
    """Print the catalog as a table, and why each family that does not fit does not.

    Args:
        entries: Each family with whether it fits this installation.
    """
    table = Table(title="AD Cyber Range — Scenario Catalog")
    for column in ("ID", "Codename", "Level", "VMs", "Theme", "Status", "Fits"):
        # In a narrow terminal only the theme takes more lines.
        justify: JustifyMethod = "right" if column == "VMs" else "left"
        table.add_column(column, justify=justify, no_wrap=column != "Theme")
    for family, fit in entries:
        style = STATUS_STYLE[family.status.value]
        table.add_row(
            family.id,
            family.codename,
            family.level.value,
            str(family.vms),
            family.theme,
            f"[{style}]{family.status.value}[/]",
            FIT_LABEL[fit.fits],
        )
    console.print(table)
    console.print(f"[dim]{len(entries)} families[/]")
    for family, fit in entries:
        if fit.note and family.status.value != "planned":
            console.print(f"{family.id}: {escape(fit.note)}")


def print_checks(checks: Sequence[Check]) -> None:
    """Print the checks of the control environment.

    Args:
        checks: The checks, with their verdicts.
    """
    table = Table(title="adlab doctor")
    for column in ("Check", "Verdict", "Detail"):
        table.add_column(column)
    for check in checks:
        style = VERDICT_STYLE[check.verdict.value]
        table.add_row(check.name, f"[{style}]{check.verdict.value}[/]", escape(check.detail))
    console.print(table)
    for check in checks:
        if check.fix:
            console.print(f"{check.name}: {escape(check.fix)}", soft_wrap=True)
    if not any(check.blocks_release for check in checks):
        console.print("[green]ready[/]")


def print_assistant(status: AssistantStatus) -> None:
    """Print who may ask the assistant, and who asked last.

    Args:
        status: What each identity has.
    """
    for access in status.roles:
        console.print(f"{access.role.value}: {_describe_assistant(access)}", soft_wrap=True)
        for config in access.configs:
            console.print(f"  client: {escape(config)}", soft_wrap=True)
        call = access.last_call
        if call is not None:
            result = "an error" if call.is_error else "an answer"
            asked = call.operation or "something that does not exist"
            console.print(
                f"  last call: {_format_utc(call.at)}, {asked}, from "
                f"{escape(call.client) or 'a client without a name'}; it got {result}",
                soft_wrap=True,
            )
        elif access.enabled:
            console.print("  last call: none yet")
    if status.request is not None:
        console.print(
            f"waiting for you: {status.request.action.value} {status.request.family}, until "
            f"{_format_utc(status.request.expires_at)}: adlab approve {status.request.request_id}",
            soft_wrap=True,
        )


def print_request(opened: OpenRequest) -> None:
    """Print what an approval would allow, for the person who decides.

    Nothing here was written by the client or by its model.

    Args:
        opened: The request, with its plan.
    """
    request, cost = opened.request, opened.request.cost
    print_plan(opened.run, Fit(fits=True))
    console.print(f"\nAn AI client asks to [bold]{request.action.value}[/] this:")
    console.print(f"  plan:    {request.plan_id}, as run {request.run_id}")
    console.print(f"  variant: {request.variant}, in {request.mode.value} mode")
    console.print(
        f"  at most: {cost.memory_mb / MIB_PER_GIB:g} GB of memory, {cost.disk_gb} GB of disks, "
        f"US$ {cost.cloud_usd}; about {cost.minutes} minutes",
        soft_wrap=True,
    )
    console.print(f"  asked:   {_format_utc(request.requested_at)}")
    for risk in opened.plan.risks:
        console.print(f"  risk:    {risk}", soft_wrap=True)


def _describe_assistant(access: AssistantAccess) -> str:
    if access.enabled_at is None:
        return "off"
    return f"[green]on[/] since {_format_utc(access.enabled_at)}, {access.mode}"


def _format_utc(moment: datetime) -> str:
    return f"{moment.astimezone(UTC):%Y-%m-%d %H:%M} UTC"


def print_diagnosis(diagnosis: Diagnosis) -> None:
    """Print what is wrong with the environment and a run.

    Args:
        diagnosis: What was found; it is sanitized already.
    """
    if operation := diagnosis.operation:
        step = f"its step {operation.phase}: {operation.result.value}"
        console.print(f"{operation.id} is {operation.state}; {step}", soft_wrap=True)
        if operation.retry is not Retry.NOT_NEEDED:
            console.print(f"try it again: {operation.retry.value}")
    table = Table(title="adlab diagnostics")
    for column in ("Code", "Verdict", "Of", "Evidence"):
        table.add_column(column)
    for found in diagnosis.diagnostics:
        style = VERDICT_STYLE[found.verdict.value]
        verdict = f"[{style}]{found.verdict.value}[/]"
        table.add_row(found.code, verdict, escape(found.subject), escape(found.evidence))
    console.print(table)
    for code, found in {one.code: one for one in diagnosis.diagnostics if one.remedies}.items():
        console.print(f"[bold]{code}[/]: {escape(found.impact)}", soft_wrap=True)
        for remedy in found.remedies:
            guide = f" (see {remedy.guide})" if remedy.guide else ""
            console.print(f"  - {escape(remedy.text + guide)}", soft_wrap=True)


def print_discovery(steps: Sequence[Step[object]]) -> None:
    """Print what the installer wizard found, step by step.

    Args:
        steps: The steps, with their checks.
    """
    for number, step in enumerate(steps, start=1):
        console.print(f"[bold]{number}. {step.name}[/]")
        for check in step.checks:
            style = VERDICT_STYLE[check.verdict.value]
            fix = f"; {check.fix}" if check.fix else ""
            line = (
                f"   {check.name}: [{style}]{check.verdict.value}[/] {escape(check.detail + fix)}"
            )
            console.print(line, soft_wrap=True)
    console.print()


def print_installation(result: InstallationResult) -> None:
    """Print what became of the installation file.

    Args:
        result: What was done, or why the file is invalid.
    """
    if result.errors:
        errors.print("[red]not written:[/] the installation file is not valid")
        for error in result.errors:
            errors.print(f"  - {escape(error)}", soft_wrap=True)
        return
    if not result.changed:
        console.print(f"{result.path}: nothing to change", soft_wrap=True)
        return
    console.print(f"{result.path}: written", soft_wrap=True)
    if result.previous is not None:
        console.print(f"the file it replaces is now {result.previous}", soft_wrap=True)
    console.print("check it against the platform with: adlab doctor")


def print_installation_plan(plan: InstallationPlan) -> None:
    """Print what would be done to a host, and what is against it.

    Args:
        plan: The plan.
    """
    console.print(f"[bold]{plan.installation_id}[/] on {plan.endpoint}", soft_wrap=True)
    for check in plan.checks:
        if check.verdict.value != "PASS":
            style = VERDICT_STYLE[check.verdict.value]
            line = f"[{style}]{check.verdict.value}[/] {check.name}: {escape(check.detail)}"
            console.print(line, soft_wrap=True)
    for change in plan.changes:
        line = f"  {change.action.value:8}{change.wanted.kind.value:10}{change.wanted.name}"
        console.print(escape(line), soft_wrap=True, highlight=False)
        for detail in describe_change(change):
            console.print(f"[dim]{'':20}{escape(detail)}[/]", soft_wrap=True, highlight=False)
    for note in plan.notes:
        console.print(f"[yellow]note:[/] {escape(note)}", soft_wrap=True)
    for blocker in plan.blockers:
        console.print(f"[red]blocked:[/] {escape(blocker)}", soft_wrap=True)
    if plan.changes:
        console.print(f"Plan [bold]{plan.plan_id}[/]: {len(plan.changes)} changes", soft_wrap=True)
    else:
        console.print("nothing to change")


def print_images(images: Sequence[ListedImage]) -> None:
    """Print the releases of the image catalog.

    Args:
        images: The releases.
    """
    if not images:
        console.print("no image is recorded; adlab install builds and records them")
        return
    table = Table()
    for name in ("Release", "Template", "Built", "Expires", "State", "Families"):
        table.add_column(name, no_wrap=name != "Families")
    for image in images:
        record = image.record
        state = "removed" if record.removed_at else "kept"
        table.add_row(
            record.release,
            f"{record.node}/{record.vm_id}",
            str(record.built_at.date()),
            str(record.evaluation_end or "never"),
            "[green]in use[/]" if image.is_declared else state,
            ", ".join(image.families) or "[dim]-[/]",
        )
    console.print(table)


def print_validation(results: Sequence[ManifestResult]) -> None:
    """Print which scenario files are valid, and what is wrong with the others.

    Args:
        results: One result for each file.
    """
    if not results:
        console.print("[yellow]no manifests found[/]")
        return
    for result in results:
        if result.ok:
            console.print(f"  [green]ok[/]   {display_path(result.path)}")
            continue
        console.print(f"  [red]FAIL[/] {display_path(result.path)}")
        for error in result.errors:
            console.print(f"         - {escape(error)}")
    valid = sum(result.ok for result in results)
    console.print(f"\n{valid}/{len(results)} scenario files valid")


def print_plan(run: CompiledRun, room: Fit) -> None:
    """Print a planned run and what it needs.

    Args:
        run: The compiled run.
        room: Whether the nodes have room for it now.
    """
    networks = {vm.segment.value: vm.vlan_id for vm in run.vms}
    images = {vm.template.value: vm.template_vm_id for vm in run.vms}
    console.print(f"Run:      {run.run_id} [dim](the next free id; nothing is created)[/]")
    console.print(f"Scenario: {run.scenario}, revision {run.revision}")
    console.print(f"Domain:   {run.dns_domain}")
    console.print(
        f"Networks: {', '.join(f'{name} (VLAN {vlan})' for name, vlan in networks.items())}"
    )
    console.print(f"Images:   {', '.join(f'{name} ({vm_id})' for name, vm_id in images.items())}")
    table = Table()
    for column in ("VM", "Role", "Segment", "Address", "vCPU", "RAM", "Disk"):
        table.add_column(column, justify="right" if column in {"vCPU", "RAM", "Disk"} else "left")
    for vm in run.vms:
        table.add_row(
            vm.name,
            vm.role,
            vm.segment.value,
            str(vm.address.ip),
            str(vm.cores),
            f"{vm.memory_mb / MIB_PER_GIB:g} GB",
            f"{vm.disk_gb} GB",
        )
    console.print(table)
    for load in run.loads:
        needed, available = load.needed_mb / MIB_PER_GIB, load.available_mb / MIB_PER_GIB
        console.print(f"RAM:      {needed:g} of {available:.1f} GB available on {load.node}")
    console.print(f"Disk:     {sum(vm.disk_gb for vm in run.vms)} GB")
    console.print(f"Time:     about {round(run.estimated_time / timedelta(minutes=1))} min")
    answer = {True: "yes", False: "[red]no:[/] ", None: "unknown: "}[room.fits]
    console.print(f"Room now: {answer}{escape(room.note)}")


def print_status(run: RunStatus) -> None:
    """Print where a run is, and the ways on if it stopped.

    Args:
        run: Its status.
    """
    console.print(f"Run:    {run.run_id}")
    console.print(f"Family: {run.scenario or f'hidden in {run.mode.value} mode'}")
    console.print(f"Mode:   {run.mode.value}")
    console.print(f"State:  [bold]{run.state.value}[/]")
    console.print(f"Access: {_describe_access(run)}")
    if run.report_due_at is not None:
        due = f"{run.report_due_at.astimezone(UTC):%Y-%m-%d %H:%M} UTC"
        console.print(f"Report: due by {due}, and the first one counts")
    if run.failure:
        _print_failure(run)
    table = Table(title="Phases")
    for column in ("State", "Entered at (UTC)"):
        table.add_column(column)
    for entry in run.history:
        table.add_row(entry.state.value, f"{entry.at.astimezone(UTC):%Y-%m-%d %H:%M:%S}")
    console.print(table)
    if run.steps:
        _print_steps(run.steps)
    if run.gates:
        _print_gates(run.gates)
    else:
        console.print("Gates: no result recorded")
    for name, facts in (("Images", run.images), ("Tools", run.tools)):
        if facts:
            console.print(f"{name}: {', '.join(f'{key} {value}' for key, value in facts.items())}")
    if run.used_resources:
        console.print(f"Resources it owned: {', '.join(run.used_resources)}")


def _print_failure(run: RunStatus) -> None:
    console.print(f"[red]Stopped:[/] {escape(run.failure)}")
    console.print(f"  read why:  adlab logs {run.run_id}{'' if run.scenario else ' --reveal'}")
    if run.resumable:
        console.print(f"  go on:     adlab deploy --resume {run.run_id}")
    console.print(f"  or remove: adlab destroy {run.run_id}")


def _print_steps(steps: Sequence[StepRun]) -> None:
    table = Table(title="Steps")
    for column in ("Step", "Started at (UTC)", "Took", "Stopped by"):
        table.add_column(column)
    for step in steps:
        took = "-"
        if step.ended_at is not None:
            seconds = int((step.ended_at - step.started_at).total_seconds())
            took = f"{seconds // 60} min {seconds % 60:02} s"
        started_at = f"{step.started_at.astimezone(UTC):%Y-%m-%d %H:%M:%S}"
        table.add_row(step.name, started_at, took, escape(step.failure))
    console.print(table)


def print_runs(runs: Sequence[PastRun]) -> None:
    """Print every run there was.

    Args:
        runs: The runs, the newest first.
    """
    if not runs:
        console.print("no runs yet")
        return
    table = Table()
    for column in ("Run", "Family", "Variant", "Mode", "Started (UTC)", "Ready in", "Lasted"):
        table.add_column(column)
    table.add_column("Outcome")
    for run in runs:
        ready_in = "-" if run.minutes_to_ready is None else _describe_minutes(run.minutes_to_ready)
        table.add_row(
            run.run_id,
            run.scenario or "[dim]hidden[/]",
            run.variant or "[dim]hidden[/]",
            run.mode.value,
            f"{run.started_at.astimezone(UTC):%Y-%m-%d %H:%M}",
            ready_in,
            _describe_minutes(run.minutes),
            f"{run.outcome.value}, {run.state.value}" if run.is_open else run.outcome.value,
        )
    console.print(table)


def _describe_minutes(minutes: int) -> str:
    return "{} h {:02} min".format(*divmod(minutes, MINUTES_PER_HOUR))


def _describe_access(run: RunStatus) -> str:
    access = run.access
    if not access.is_open:
        return "closed"
    if access.opened_at is None or access.minutes_left is None:
        return "open"
    since = f"open since {access.opened_at.astimezone(UTC):%H:%M} UTC"
    time = _describe_minutes(abs(access.minutes_left))
    if access.minutes_left >= 0:
        return f"{since}, {time} left"
    return (
        f"{since}; [red]the engagement ended {time} ago[/], close it with "
        f"adlab vpn revoke {run.run_id}"
    )


def print_logs(logs: Sequence[RunLog]) -> None:
    """Print which phases of a run have a log.

    Args:
        logs: The logs, the one written last at the end.
    """
    if not logs:
        console.print("no logs yet")
        return
    table = Table()
    for column in ("Phase", "Last written (UTC)"):
        table.add_column(column)
    for log in logs:
        table.add_row(log.phase, f"{log.updated_at:%Y-%m-%d %H:%M:%S}")
    console.print(table)


def print_deployed(run: DeployedRun) -> None:
    """Print a run that reached READY, and what opens it.

    Args:
        run: The deployed run.
    """
    console.print(f"Run:    {run.run_id}")
    console.print(f"Family: {run.scenario or f'hidden in {run.mode.value} mode'}")
    if run.seed is not None:
        console.print(f"Seed:   {run.seed}")
    console.print(f"State:  [bold]{run.state.value}[/]")
    console.print(f"Logs:   {display_path(run.logs_dir)}")
    _print_gates(run.gates)
    console.print(
        f"Open it to its student with: adlab vpn export {run.run_id} --public-key KEY",
        soft_wrap=True,
    )


def _print_facts(title: str, facts: tuple[Fact, ...]) -> None:
    table = Table(title=title)
    for column in ("Dimension", "Fact", "Verdict", "Evidence"):
        table.add_column(column)
    for fact in facts:
        verdict = fact.verdict.value
        style = VERDICT_STYLE[verdict]
        names = (name.replace("_", " ") for name in (fact.dimension, fact.id))
        table.add_row(*names, f"[{style}]{verdict}[/]", escape(fact.evidence))
    console.print(table)


def _print_gates(results: tuple[GateResult, ...]) -> None:
    table = Table(title="Gates")
    for column in ("Gate", "Check", "Verdict", "Evidence"):
        table.add_column(column)
    for result in results:
        verdict = result.verdict.value
        style = VERDICT_STYLE[verdict]
        evidence = escape(result.evidence)
        table.add_row(result.gate.value, result.id, f"[{style}]{verdict}[/]", evidence)
    console.print(table)


def print_facts(sheet: FactSheet) -> None:
    """Print what a run says about its student's report.

    Args:
        sheet: The facts.
    """
    _print_facts("What the run says about the report", sheet.facts)
    if any(fact.verdict.value == "UNKNOWN" for fact in sheet.facts):
        console.print(
            f"UNKNOWN: nobody could tell. Read why with adlab logs {sheet.run_id} report, and hand "
            "the report in again once it is solved.",
            soft_wrap=True,
        )
    console.print("The facts are not a score: a person judges the report.")


def print_retest(run_id: str, retest: Retest) -> None:
    """Print what a run says about the fix its student applied.

    Args:
        run_id: The run.
        retest: The facts.
    """
    _print_facts("What the run says about the fix", retest.facts)
    console.print(
        "[green]The fix works[/]: the exposure is gone and the services still work."
        if retest.has_passed
        else "[yellow]The fix is not confirmed[/]: every line has to pass."
    )
    if not retest.is_account_deleted:
        console.print(
            "The administrative account could not be deleted. It is of no use: the access is "
            f"closed and it expires by itself. Read why with adlab logs {run_id} retest.",
            soft_wrap=True,
        )
    console.print(f"When you are done: adlab destroy {run_id}", soft_wrap=True)


def print_review(sheet: ReviewSheet) -> None:
    """Print a model's opinion on a report, and what the facts left of it.

    Args:
        sheet: The review.
    """
    table = Table(title="What the reviewer says about the report")
    for column in ("Dimension", "Points", "Why"):
        table.add_column(column)
    for one in sheet.assessments:
        lines = [escape(one.justification)]
        if one.quote:
            found = "" if one.is_quoted else " [yellow](the report has no such passage)[/]"
            lines.append(f"[dim]“{escape(one.quote)}”[/]{found}")
        if one.limited_by:
            lines.append(
                f"[yellow]The facts allow no more[/] than {one.points} of the "
                f"{one.proposed_points} it gave: {escape(one.limited_by)}"
            )
        name = one.dimension.replace("_", " ")
        table.add_row(name, f"{one.points}/{one.maximum}", "\n".join(lines))
    console.print(table)
    for suggestion in sheet.suggestions:
        console.print(f"- {escape(suggestion)}", soft_wrap=True)
    console.print(
        f"Total: {sheet.total} of 100, by {escape(sheet.model)}; its confidence is "
        f"{sheet.confidence.value}. This is advice, and a person decides: nobody has compared this "
        "reviewer with reports graded by hand yet.",
        soft_wrap=True,
    )


def display_path(path: Path) -> str:
    """Shorten a path that is under the current directory.

    Args:
        path: The path.

    Returns:
        It, relative to the current directory if it can be.
    """
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)
