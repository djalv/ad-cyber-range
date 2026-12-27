"""`adlab` command-line interface.

The command surface mirrors the specification (§4.1, §13.8, §15). This module only parses
input, calls :mod:`adlab.service` and renders the result; it holds no business rules.
``version``, ``catalog``, ``doctor``, ``validate`` and ``status`` do real work; the other
lifecycle commands are interface stubs that exit cleanly until their milestone lands.
"""

from __future__ import annotations

from datetime import UTC
from pathlib import Path
from typing import NoReturn

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from adlab import __version__, service
from adlab.errors import AdlabError
from adlab.models import Mode, Placement, TrainingLevel

EXIT_FAILED = 1  # the command ran and found problems (invalid manifest, environment not ready)
EXIT_ERROR = 2  # the command could not run (unreadable catalog or schema)

STATUS_STYLE = {"stable": "green", "experimental": "yellow", "planned": "dim"}
VERDICT_STYLE = {"PASS": "green", "WARN": "yellow", "FAIL": "red", "UNKNOWN": "red"}

app = typer.Typer(
    name="adlab",
    help="AD Cyber Range — orchestrate disposable Active Directory training instances.",
    no_args_is_help=True,
    add_completion=False,
)
vpn_app = typer.Typer(help="VPN access lifecycle (export/revoke/verify).", no_args_is_help=True)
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
    console.print("Gates: no result recorded [dim](automated gates arrive on plan day 36)[/]")


# An engine step, hidden until `adlab deploy` (plan day 34) runs it as part of a run.
@app.command(hidden=True)
def identities(
    manifest: Path = typer.Argument(..., help="The scenario manifest (seed, identity.user_count)."),
    out: Path = typer.Option(..., "--out", help="The run's directory, which must exist."),
) -> None:
    """Write a run's synthetic identities (from the seed) and any missing user passwords."""
    if not out.is_dir():
        console.print(f"[red]error:[/] {escape(str(out))} is not a directory")
        raise typer.Exit(code=EXIT_ERROR)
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


@app.command()
def plan(
    scenario: str = typer.Argument(..., help="Scenario id, e.g. AD-01."),
    placement: Placement = typer.Option(Placement.single, help="Where the VMs are placed."),
) -> None:
    """Produce a traceable plan (VMs, memory, storage, networks) without applying it."""
    _not_implemented("M1")


@app.command()
def deploy(
    scenario: str = typer.Argument(..., help="Scenario id, e.g. AD-01."),
    mode: Mode = typer.Option(Mode.guided, help="Disclosure level of the run."),
    seed: int | None = typer.Option(None, help="Reproducible seed; random if omitted."),
) -> None:
    """Provision and configure a run; access is released only after the gates pass."""
    _not_implemented("M1")


@app.command()
def reset(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Recreate the instance from approved images, reapplying the logical configuration."""
    _not_implemented("M1")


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


@app.command()
def destroy(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Revoke access and destroy only the selected run (never the external firewall)."""
    _not_implemented("M1")


@vpn_app.command("export")
def vpn_export(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Emit authorized access configuration (secrets are never logged)."""
    _not_implemented("M1")


@vpn_app.command("revoke")
def vpn_revoke(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Revoke the peer and verify that blocking is effective."""
    _not_implemented("M1")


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
