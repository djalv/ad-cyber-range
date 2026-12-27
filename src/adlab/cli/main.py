"""`adlab` command-line interface.

The command surface mirrors the specification (§4.1, §13.8, §15). This module only parses
input, calls :mod:`adlab.service` and renders the result; it holds no business rules.
``version``, ``catalog``, ``doctor``, ``validate``, ``plan``, ``deploy``, ``status``, ``reset``,
``destroy`` and ``vpn`` do real work; the other lifecycle commands are interface stubs that exit
cleanly until their milestone lands.
"""

from __future__ import annotations

import signal
from contextlib import contextmanager
from datetime import UTC, timedelta
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from adlab import __version__, service
from adlab.errors import AdlabError, CapacityError, DeploymentError, DestructionError
from adlab.models import HARDENED_VARIANT, Mode, Placement, TrainingLevel

if TYPE_CHECKING:
    from collections.abc import Iterator

    from adlab.service import CompiledRun, DeployedRun, GateResult

EXIT_FAILED = 1  # the command ran and found problems (invalid manifest, not enough RAM)
EXIT_ERROR = 2  # the command could not run (unreadable catalog or schema)

STATUS_STYLE = {"stable": "green", "experimental": "yellow", "planned": "dim"}
MIB_PER_GIB = 1024
VERDICT_STYLE = {"PASS": "green", "WARN": "yellow", "FAIL": "red", "UNKNOWN": "red"}

app = typer.Typer(
    name="adlab",
    help="AD Cyber Range — orchestrate disposable Active Directory training instances.",
    no_args_is_help=True,
    add_completion=False,
)
vpn_app = typer.Typer(help="Open a run to its student and close it.", no_args_is_help=True)
assistant_app = typer.Typer(
    help="Optional MCP assistant (read-only by default).", no_args_is_help=True
)
app.add_typer(vpn_app, name="vpn")
app.add_typer(assistant_app, name="assistant")

console = Console()


# ── commands with behavior ──────────────────────────────────────────────────────────────


@app.command()
def version() -> None:
    """Print the adlab version."""
    console.print(f"adlab {__version__}")


@app.command()
def catalog(
    level: TrainingLevel | None = typer.Option(
        None, case_sensitive=False, help="Show only one training level."
    ),
) -> None:
    """List the scenario families from scenarios/catalog.yaml."""
    try:
        families = service.list_families(level)
    except AdlabError as exc:
        _abort(exc)
    table = Table(title="AD Cyber Range — Scenario Catalog")
    for column in ("ID", "Codename", "Level", "VMs", "Theme", "Status"):
        table.add_column(column, justify="right" if column == "VMs" else "left")
    for family in families:
        style = STATUS_STYLE.get(family.status.value, "white")
        table.add_row(
            family.id,
            family.codename,
            family.level.value,
            str(family.vms),
            family.theme,
            f"[{style}]{family.status.value}[/]",
        )
    console.print(table)
    console.print(f"[dim]{len(families)} families[/]")


@app.command()
def doctor() -> None:
    """Check the control environment without changing anything; exit 1 if not ready."""
    checks = service.check_environment()
    table = Table(title="adlab doctor")
    for column in ("Check", "Verdict", "Detail"):
        table.add_column(column)
    for check in checks:
        style = VERDICT_STYLE[check.verdict.value]
        table.add_row(check.name, f"[{style}]{check.verdict.value}[/]", escape(check.detail))
    console.print(table)
    console.print("[dim]Backend, VPN and firewall probes arrive with the adapters (M1).[/]")
    if not service.environment_ready(checks):
        raise typer.Exit(code=EXIT_FAILED)


@app.command()
def validate(
    paths: list[Path] | None = typer.Argument(
        None, help="Manifest files or directories; defaults to every scenario."
    ),
) -> None:
    """Validate scenario manifests against the schema and model invariants; exit 1 on failure."""
    try:
        results = service.validate_manifests(tuple(paths or ()))
    except AdlabError as exc:
        _abort(exc)
    if not results:
        console.print("[yellow]no manifests found[/]")
        return
    for result in results:
        if result.ok:
            console.print(f"  [green]ok[/]   {_display_path(result.path)}")
            continue
        console.print(f"  [red]FAIL[/] {_display_path(result.path)}")
        for error in result.errors:
            console.print(f"         - {escape(error)}")
    failed = sum(not result.ok for result in results)
    console.print(f"\n{len(results) - failed}/{len(results)} scenario files valid")
    if failed:
        raise typer.Exit(code=EXIT_FAILED)


@app.command()
def plan(
    scenario: str = typer.Argument(..., help="Scenario id, e.g. AD-01."),
    placement: Placement = typer.Option(Placement.single, help="Where the VMs are placed."),
    out: Path | None = typer.Option(
        None, "--out", help="Existing directory to write the Terraform and Ansible files to."
    ),
) -> None:
    """Show the VMs, memory, storage and networks of a run without creating it."""
    if out is not None:
        _require_directory(out)
    try:
        run = service.plan_run(scenario, placement, out)
    except CapacityError as exc:
        console.print(f"[red]does not fit:[/] {escape(str(exc))}")
        raise typer.Exit(code=EXIT_FAILED) from exc
    except AdlabError as exc:
        _abort(exc)
    _print_plan(run)
    if out is not None:
        console.print(f"\nTerraform variables and Ansible inventory in {_display_path(out)}")


@app.command()
def status(
    run_id: str | None = typer.Argument(None, help="Run id; current run if omitted."),
) -> None:
    """Show the current phase and each gate result."""
    try:
        run = service.find_run_status(run_id)
    except AdlabError as exc:
        _abort(exc)
    if run is None:
        console.print("no active run")
        return
    console.print(f"Run:    {run.run_id}")
    console.print(f"Family: {run.scenario or f'hidden in {run.mode.value} mode'}")
    console.print(f"Mode:   {run.mode.value}")
    console.print(f"State:  [bold]{run.state.value}[/]")
    table = Table(title="Phases")
    for column in ("State", "Entered at (UTC)"):
        table.add_column(column)
    for entry in run.history:
        table.add_row(entry.state.value, f"{entry.at.astimezone(UTC):%Y-%m-%d %H:%M:%S}")
    console.print(table)
    if run.gates:
        _print_gates(run.gates)
    else:
        console.print("Gates: no result recorded")


@app.command()
def deploy(  # noqa: PLR0913, PLR0917  # the options the specification gives the command (spec §4.1, R02)
    scenario: str | None = typer.Argument(None, help="Scenario id, e.g. AD-01."),
    revision: int | None = typer.Option(None, help="Refuse any other revision of the scenario."),
    mode: Mode | None = typer.Option(None, help="Disclosure level; the scenario's if omitted."),
    seed: int | None = typer.Option(None, help="Seed that repeats a run; random if omitted."),
    placement: Placement | None = typer.Option(
        None, help="Where the VMs are placed; as the scenario says if omitted."
    ),
    variant: str | None = typer.Option(
        None, help=f"Exercise variant, e.g. default; {HARDENED_VARIANT} if omitted."
    ),
    resume: str | None = typer.Option(
        None, "--resume", metavar="RUN_ID", help="Continue a deployment that stopped half-way."
    ),
) -> None:
    """Provision and configure a run; access is released only after the gates pass."""
    if scenario is None:
        choices = (revision, mode, seed, placement, variant)
        if resume is None or any(choice is not None for choice in choices):
            _refuse_deploy_options()
        action = partial(service.resume_run, resume)
    elif resume is not None:
        _refuse_deploy_options()
    else:
        request = service.DeploymentRequest(
            scenario=scenario,
            revision=revision,
            seed=seed,
            mode=mode,
            placement=placement,
            variant=variant or HARDENED_VARIANT,
        )
        action = partial(service.deploy_run, request)
    with _changing_a_run():
        run = action(on_step=_print_step)
    _print_deployed(run)


@app.command()
def reset(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Destroy a run and deploy the same exercise again, as a new run with new passwords."""
    with _changing_a_run():
        run = service.reset_run(run_id, on_step=_print_step)
    _print_deployed(run)


@app.command()
def destroy(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Destroy only the selected run, and check that nothing of it is left (never the gateway)."""
    with _changing_a_run():
        run = service.destroy_run(run_id, on_step=_print_step)
    if not run.unseen_disks:
        console.print(f"{run_id}: [bold]DESTROYED[/], nothing of it is left")
        return
    console.print(
        f"{run_id}: [bold]DESTROYED[/], no VM of it is left\n"
        f"[yellow]not checked:[/] the API token may not list left-over disks of "
        f"{', '.join(run.unseen_disks)} (docs/guides/proxmox-automation-account.md)"
    )


@vpn_app.command("export")
def vpn_export(
    run_id: str = typer.Argument(..., help="Run id."),
    public_key: str = typer.Option(
        ..., help="The student's WireGuard public key; the private one stays with them."
    ),
) -> None:
    """Open a run to a student and print their WireGuard configuration, which holds no secret."""
    try:
        config = service.export_access(run_id, public_key)
    except AdlabError as exc:
        _abort(exc)
    typer.echo(config, nl=False)


@vpn_app.command("revoke")
def vpn_revoke(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Shut the student out, cut their connections and check that nothing is left open."""
    try:
        service.revoke_access(run_id)
    except AdlabError as exc:
        _abort(exc)
    console.print(f"{run_id}: access revoked")


# The engine runs this step itself. The command stays for a run configured by hand.
@app.command(hidden=True)
def identities(
    manifest: Path = typer.Argument(..., help="The scenario manifest (seed, identity.user_count)."),
    out: Path = typer.Option(..., "--out", help="The run's directory, which must exist."),
) -> None:
    """Write a run's synthetic identities (from the seed) and any missing user passwords."""
    _require_directory(out)
    try:
        result = service.write_identities(manifest, out)
    except AdlabError as exc:
        _abort(exc)
    identities_file = _display_path(result.identities_path)
    console.print(
        f"{result.users} identities for {result.domain} in {identities_file}; "
        f"{result.new_passwords} new passwords in {_display_path(result.passwords_path)}"
    )


# ── interface stubs: arguments are the specified contract; behavior lands per milestone ──


@app.command()
def init() -> None:
    """Interactive environment configuration."""
    _not_implemented("M0/M1")


@app.command(name="next")
def next_scenario(mode: Mode = typer.Option(Mode.blind, help="Disclosure level.")) -> None:
    """Advance to the next validated scenario (never destroys an active session implicitly)."""
    _not_implemented("M6")


@app.command()
def finish(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """End the engagement window: revoke student access and move the run to FINISHED."""
    _not_implemented("M1-C")


@app.command()
def report(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Verify the structured report against lab facts and preserve sanitized evidence."""
    _not_implemented("M1-C")


@app.command()
def retest(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """After remediation, check that the risk condition is gone and the service still works."""
    _not_implemented("M1-C")


@app.command()
def review(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Advisory AI review of a finished run's report; lab facts take precedence (ADR-0022)."""
    _not_implemented("M1-D")


@assistant_app.command("setup")
def assistant_setup() -> None:
    """Configure the local MCP integration (read-only)."""
    _not_implemented("M1-A")


@assistant_app.command("status")
def assistant_status() -> None:
    """Show assistant availability and exposure policy."""
    _not_implemented("M1-A")


@assistant_app.command("disable")
def assistant_disable() -> None:
    """Revoke the adapter's access."""
    _not_implemented("M1-A")


# ── helpers ─────────────────────────────────────────────────────────────────────────────


def _not_implemented(milestone: str) -> None:
    # Exit 0: calling a specified-but-unwired command is not an error for scripts probing it.
    console.print(
        f"[yellow]Not implemented yet[/] — specified for milestone {milestone}. "
        "See docs/roadmap.md. The interface is stable; the behavior is not wired."
    )
    raise typer.Exit(code=0)


def _print_plan(run: CompiledRun) -> None:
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


def _refuse_deploy_options() -> NoReturn:
    console.print("[red]error:[/] give a scenario and its options, or --resume RUN_ID alone")
    raise typer.Exit(code=EXIT_ERROR)


def _print_step(run_id: str, step: str) -> None:
    console.print(f"{run_id}: {step}")


def _print_deployed(run: DeployedRun) -> None:
    console.print(f"Run:    {run.run_id}")
    console.print(f"Family: {run.scenario or f'hidden in {run.mode.value} mode'}")
    if run.seed is not None:
        console.print(f"Seed:   {run.seed}")
    console.print(f"State:  [bold]{run.state.value}[/]")
    console.print(f"Logs:   {_display_path(run.logs_dir)}")
    _print_gates(run.gates)
    console.print(
        "The student's access stays closed: G2, G4 and G5 are still checked by hand "
        "[dim](plan days 37 and 40)[/]"
    )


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


@contextmanager
def _changing_a_run() -> Iterator[None]:
    """Tell by its exit code an operation that failed half-way from one that was refused."""
    try:
        with _interrupted_by_signals():
            yield
    except (CapacityError, DeploymentError, DestructionError) as exc:
        message = "\n".join([str(exc), *getattr(exc, "__notes__", ())])
        console.print(f"[red]failed:[/] {escape(message)}")
        raise typer.Exit(code=EXIT_FAILED) from exc
    except AdlabError as exc:
        _abort(exc)


@contextmanager
def _interrupted_by_signals() -> Iterator[None]:
    """Make a closed terminal or a ``kill`` stop an operation the way Ctrl-C does."""

    def _interrupt(*_args: object) -> NoReturn:
        raise KeyboardInterrupt

    previous = {number: signal.getsignal(number) for number in (signal.SIGTERM, signal.SIGHUP)}
    for number in previous:
        signal.signal(number, _interrupt)
    try:
        yield
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


def _require_directory(path: Path) -> None:
    if not path.is_dir():
        console.print(f"[red]error:[/] {escape(str(path))} is not a directory")
        raise typer.Exit(code=EXIT_ERROR)


def _abort(error: AdlabError) -> NoReturn:
    console.print(f"[red]error:[/] {escape(str(error))}")
    raise typer.Exit(code=EXIT_ERROR)


def _display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


if __name__ == "__main__":
    app()
