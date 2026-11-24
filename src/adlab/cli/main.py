"""`adlab` — command-line entrypoint.

The command surface mirrors the specification (§4.1, §13.8). At milestone **M0** most
commands are interface stubs that exit cleanly with an explanatory message; `catalog`,
`version` and `doctor` already do real work. Lifecycle commands land in M1.
"""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from adlab import __version__
from adlab.engine.catalog import load_catalog

app = typer.Typer(
    name="adlab",
    help="AD Cyber Range — orchestrate disposable Active Directory training instances.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

_NOT_YET = (
    "[yellow]Not implemented yet[/] — this command is specified for milestone "
    "{milestone}. See docs/roadmap.md. The interface is stable; the behavior is not wired."
)


def _stub(name: str, milestone: str) -> None:
    console.print(_NOT_YET.format(milestone=milestone))
    raise typer.Exit(code=0)


@app.command()
def version() -> None:
    """Print the adlab version."""
    console.print(f"adlab {__version__}")


@app.command()
def catalog(
    level: str = typer.Option(
        None, help="Filter by level: fundamental/intermediate/advanced/specialist"
    ),
) -> None:
    """List the scenario families from scenarios/catalog.yaml."""
    families = load_catalog()
    if level:
        families = [f for f in families if f.level == level]
    table = Table(title="AD Cyber Range — Scenario Catalog", show_lines=False)
    table.add_column("ID", style="bold cyan", no_wrap=True)
    table.add_column("Codename", style="bold")
    table.add_column("Level")
    table.add_column("VMs", justify="right")
    table.add_column("Theme")
    table.add_column("Status")
    status_style = {"stable": "green", "experimental": "yellow", "planned": "dim"}
    for f in families:
        table.add_row(
            f.id,
            f.codename,
            f.level,
            str(f.vms),
            f.theme,
            f"[{status_style.get(f.status, 'white')}]{f.status}[/]",
        )
    console.print(table)
    console.print(f"[dim]{len(families)} families[/]")


@app.command()
def doctor() -> None:
    """Verify the control environment and capacity (no mutation)."""
    from importlib.util import find_spec

    table = Table(title="adlab doctor", show_header=True)
    table.add_column("Check")
    table.add_column("Result")
    for mod in ("typer", "rich", "pydantic", "yaml", "jinja2", "jsonschema"):
        ok = find_spec("yaml" if mod == "yaml" else mod) is not None
        table.add_row(f"python dep: {mod}", "[green]ok[/]" if ok else "[red]missing[/]")
    table.add_row("catalog loads", f"[green]{len(load_catalog())} families[/]")
    console.print(table)
    console.print("[dim]Backend/VPN/firewall probes arrive with the provider adapters (M1).[/]")


@app.command()
def init() -> None:
    """Interactive environment configuration."""
    _stub("init", "M0/M1")


@app.command()
def plan(
    scenario: str = typer.Argument(..., help="Scenario id, e.g. AD-01"),
    placement: str = typer.Option("single", help="single | distributed | blue-green"),
) -> None:
    """Produce a traceable plan (VMs, memory, storage, networks) without applying it."""
    _stub("plan", "M1")


@app.command()
def deploy(
    scenario: str = typer.Argument(..., help="Scenario id, e.g. AD-01"),
    mode: str = typer.Option("guided", help="guided|standard|blind|exam|red_team|purple_team"),
    seed: int = typer.Option(None, help="Reproducible seed; random if omitted"),
) -> None:
    """Provision + configure a run; access is released only after gates pass."""
    _stub("deploy", "M1")


@app.command()
def status(run_id: str = typer.Argument(None, help="Run id; current run if omitted")) -> None:
    """Show the current phase and each gate result."""
    _stub("status", "M1")


@app.command()
def reset(run_id: str = typer.Argument(..., help="Run id")) -> None:
    """Recreate the instance from approved images, reapplying the logical configuration."""
    _stub("reset", "M1")


@app.command(name="next")
def next_scenario(mode: str = typer.Option("blind")) -> None:
    """Advance to the next validated scenario (never destroys an active session implicitly)."""
    _stub("next", "M6")


@app.command()
def report(run_id: str = typer.Argument(..., help="Run id")) -> None:
    """Generate the report and preserve authorized, sanitized evidence."""
    _stub("report", "M4")


@app.command()
def destroy(run_id: str = typer.Argument(..., help="Run id")) -> None:
    """Revoke access and destroy only the selected run (never the external firewall)."""
    _stub("destroy", "M1")


vpn_app = typer.Typer(help="VPN access lifecycle (export/revoke/verify).", no_args_is_help=True)
app.add_typer(vpn_app, name="vpn")


@vpn_app.command("export")
def vpn_export(run_id: str = typer.Argument(..., help="Run id")) -> None:
    """Emit authorized access configuration (secrets never logged)."""
    _stub("vpn export", "M1")


@vpn_app.command("revoke")
def vpn_revoke(run_id: str = typer.Argument(..., help="Run id")) -> None:
    """Revoke the peer and verify effective blocking."""
    _stub("vpn revoke", "M1")


assistant_app = typer.Typer(
    help="Optional MCP assistant (read-only by default).", no_args_is_help=True
)
app.add_typer(assistant_app, name="assistant")


@assistant_app.command("setup")
def assistant_setup() -> None:
    """Configure the local MCP integration (read-only)."""
    _stub("assistant setup", "M1-A")


@assistant_app.command("status")
def assistant_status() -> None:
    """Show assistant availability and exposure policy."""
    _stub("assistant status", "M1-A")


@assistant_app.command("disable")
def assistant_disable() -> None:
    """Revoke the adapter's access."""
    _stub("assistant disable", "M1-A")


if __name__ == "__main__":
    app()
