"""`adlab` command-line interface.

The command surface mirrors the specification (§4.1, §13.8, §15). This module only parses
input, calls :mod:`adlab.service` and hands the result to :mod:`adlab.cli.output`; it holds no
business rules. The commands under "interface stubs" exit cleanly until their milestone lands.
"""

from __future__ import annotations

import signal
import sys
from contextlib import contextmanager
from functools import partial
from importlib.util import find_spec
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

import typer
from rich.markup import escape

from adlab import __version__, service
from adlab.cli.conversation import hold_debrief
from adlab.cli.output import (
    console,
    describe_family,
    describe_plan,
    display_path,
    errors,
    print_assistant,
    print_catalog,
    print_checks,
    print_deployed,
    print_diagnosis,
    print_discovery,
    print_facts,
    print_images,
    print_installation,
    print_installation_plan,
    print_json,
    print_logs,
    print_plan,
    print_request,
    print_retest,
    print_review,
    print_runs,
    print_status,
    print_validation,
)
from adlab.cli.questions import ask_installation
from adlab.errors import (
    AdlabError,
    CapacityError,
    DeploymentError,
    DestructionError,
    GateError,
    ProviderError,
)
from adlab.models import HARDENED_VARIANT, Mode, Placement, Role, TrainingLevel

if TYPE_CHECKING:
    from collections.abc import Iterator

EXIT_FAILED = 1  # the command ran and found problems (invalid manifest, not enough RAM)
EXIT_ERROR = 2  # the command could not run (unreadable catalog or schema)

JSON_OPTION = typer.Option(False, "--json", help="Print JSON, for scripts.")

app = typer.Typer(
    name="adlab",
    help="AD Cyber Range — orchestrate disposable Active Directory training instances.",
    no_args_is_help=True,
    add_completion=False,
)
vpn_app = typer.Typer(help="Open a run to its student and close it.", no_args_is_help=True)
images_app = typer.Typer(
    help="The templates runs are made from (adlab install builds them).", no_args_is_help=True
)
diagnostics_app = typer.Typer(
    help="What is wrong, without what must not leave the controller.", no_args_is_help=True
)
assistant_app = typer.Typer(
    help="Optional MCP assistant (read-only by default).", no_args_is_help=True
)
app.add_typer(vpn_app, name="vpn")
app.add_typer(images_app, name="images")
app.add_typer(diagnostics_app, name="diagnostics")
app.add_typer(assistant_app, name="assistant")


# ── commands with behavior ──────────────────────────────────────────────────────────────


@app.command()
def version(as_json: bool = JSON_OPTION) -> None:
    """Print the adlab version."""
    if as_json:
        print_json({"version": __version__})
    else:
        console.print(f"adlab {__version__}")


@app.command()
def catalog(
    level: TrainingLevel | None = typer.Option(
        None, case_sensitive=False, help="Show only one training level."
    ),
    as_json: bool = JSON_OPTION,
) -> None:
    """List the scenario families, their status and whether each fits this installation."""
    try:
        entries = [(family, service.check_fit(family)) for family in service.list_families(level)]
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        print_json({"families": [describe_family(*entry) for entry in entries]})
    else:
        print_catalog(entries)


@app.command()
def doctor(as_json: bool = JSON_OPTION) -> None:
    """Check the control environment without changing anything; exit 1 if not ready."""
    checks = service.check_environment()
    ready = service.environment_ready(checks)
    if as_json:
        print_json({"ready": ready, "checks": checks})
    else:
        print_checks(checks)
    if not ready:
        raise typer.Exit(code=EXIT_FAILED)


def _ask_secret(user: str) -> str:
    # On stderr, so that --json can be read by a program.
    what = "Secret" if "!" in user else "Password"
    secret: str = typer.prompt(f"{what} of {user} (it is not kept)", hide_input=True, err=True)
    return secret


def _discover() -> service.Proposal | None:
    try:
        proposal = service.propose_installation()
    except ProviderError as exc:
        console.print(f"Nothing was discovered: {escape(str(exc))}\n")
        return None
    print_discovery(proposal.steps)
    return proposal


@app.command()
def init(
    config: Path | None = typer.Option(
        None, "--config", metavar="FILE", help="Install this file; asks the questions if omitted."
    ),
    replace: bool = typer.Option(
        False, "--replace", help="Replace the installation file; a copy of the old one stays."
    ),
    as_json: bool = JSON_OPTION,
) -> None:
    """Write the installation file, which names the hosts and never holds a secret."""
    if as_json and config is None:
        errors.print("[red]error:[/] --json needs --config FILE")
        raise typer.Exit(code=EXIT_ERROR)
    try:
        if config is not None:
            result = service.install_configuration(config, replace=replace)
        else:
            service.require_replaceable(replace=replace)
            text = service.draft_configuration(ask_installation(_discover()))
            typer.echo(f"\n{text}")
            typer.confirm("Write this file?", abort=True)
            result = service.save_configuration(text, replace=replace)
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        print_json(result)
    else:
        print_installation(result)
    if result.errors:
        raise typer.Exit(code=EXIT_FAILED)


@app.command()
def wizard(
    replace: bool = typer.Option(
        False, "--replace", help="Replace the installation file; a copy of the old one stays."
    ),
) -> None:
    """Describe, plan and approve an installation step by step, in this terminal."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        errors.print(
            "[red]error:[/] the wizard needs a terminal; a script uses adlab init --config and "
            "adlab install --approve"
        )
        raise typer.Exit(code=EXIT_ERROR)
    try:
        from adlab.tui.wizard import open_wizard  # noqa: PLC0415  # an optional extra
    except ModuleNotFoundError as exc:
        errors.print(f"[red]error:[/] the wizard needs Textual: {_install('tui')}")
        raise typer.Exit(code=EXIT_ERROR) from exc
    try:
        service.require_replaceable(replace=replace)
        result = open_wizard(replace=replace)
        if result is None:
            console.print("Left before the end: nothing was changed on the host.")
            raise typer.Exit(code=EXIT_FAILED)
        plan = result.plan
        if result.is_approved:
            plan = _apply_plan(plan.plan_id, result.tools, accepts_licenses=True)
        else:
            print_installation_plan(plan)
    except AdlabError as exc:
        _abort(exc)
    console.print("\n[bold]Step 9 of 9: Validation[/]")
    checks = service.check_environment()
    print_checks(checks)
    if not (plan.blockers or plan.changes):
        _offer_assistant()
    if plan.blockers or plan.changes or not service.environment_ready(checks):
        raise typer.Exit(code=EXIT_FAILED)


def _apply_plan(
    plan_id: str, tools: service.InstallerTools, *, accepts_licenses: bool
) -> service.InstallationPlan:
    plan = service.apply_installation(
        plan_id, tools, accepts_licenses=accepts_licenses, on_step=_print_step
    )
    console.print("\n[green]installed[/]; what is left:")
    print_installation_plan(plan)
    return plan


PLAN_ONLY_OPTION = typer.Option(False, "--plan", help="Show the plan and change nothing.")
APPROVE_OPTION = typer.Option(
    None, "--approve", metavar="PLAN_ID", help="Apply this plan, if it is still the plan."
)
USER_OPTION = typer.Option(
    "root@pam", help="A Proxmox administrator, or one of its API tokens as USER@REALM!TOKEN."
)
LICENSES_OPTION = typer.Option(
    False, "--accept-licenses", help="Accept the license terms the plan names, without asking."
)


@app.command()
def install(
    plan_only: bool = PLAN_ONLY_OPTION,
    approve: str | None = APPROVE_OPTION,
    user: str = USER_OPTION,
    accept_licenses: bool = LICENSES_OPTION,
    as_json: bool = JSON_OPTION,
) -> None:
    """Prepare the Proxmox host from an approved plan: accounts, pool, storage and images."""
    _require_plan_options(plan_only=plan_only, approve=approve, as_json=as_json)
    try:
        tools = service.open_installer(user, _ask_secret(user))
        plan = service.plan_installation(tools)
        _print_plan(plan, as_json=as_json)
        if not plan_only and (approve or plan.is_applicable):
            accepts = _confirm_plan(plan, is_approved=bool(approve), accepts=accept_licenses)
            plan = _apply_plan(approve or plan.plan_id, tools, accepts_licenses=accepts)
    except AdlabError as exc:
        _abort(exc)
    if plan.blockers or (plan.changes and not plan_only):
        raise typer.Exit(code=EXIT_FAILED)


@app.command()
def upgrade(
    plan_only: bool = PLAN_ONLY_OPTION,
    approve: str | None = APPROVE_OPTION,
    user: str = USER_OPTION,
    accept_licenses: bool = LICENSES_OPTION,
    as_json: bool = JSON_OPTION,
) -> None:
    """Bring the installation to this version of the code, after an encrypted backup."""
    _require_plan_options(plan_only=plan_only, approve=approve, as_json=as_json)
    try:
        tools = service.open_installer(user, _ask_secret(user))
        plan = service.plan_upgrade(tools)
        _print_plan(plan, as_json=as_json)
        if not plan_only and (approve or plan.is_applicable):
            accepts = _confirm_plan(plan, is_approved=bool(approve), accepts=accept_licenses)
            plan = service.apply_upgrade(
                approve or plan.plan_id, tools, accepts_licenses=accepts, on_step=_print_step
            )
            console.print("\n[green]upgraded[/]; what is left:")
            print_installation_plan(plan)
    except AdlabError as exc:
        _abort(exc)
    if plan.blockers or (plan.changes and not plan_only):
        raise typer.Exit(code=EXIT_FAILED)


@app.command()
def uninstall(
    plan_only: bool = PLAN_ONLY_OPTION, user: str = USER_OPTION, as_json: bool = JSON_OPTION
) -> None:
    """Remove from the Proxmox host what carries the installation's mark, images included."""
    _require_plan_options(plan_only=plan_only, approve=None, as_json=as_json)
    try:
        tools = service.open_installer(user, _ask_secret(user))
        plan = service.plan_uninstallation(tools)
        _print_plan(plan, as_json=as_json)
        if not plan_only and plan.is_applicable:
            question = f"This cannot be undone. Type {plan.installation_id} to remove it"
            if typer.prompt(question, err=True) != plan.installation_id:
                console.print("that is another name: nothing was changed")
                raise typer.Exit(code=EXIT_FAILED)
            service.apply_uninstallation(plan.plan_id, tools)
            console.print("\n[green]uninstalled[/]; the notes above say what stays")
    except AdlabError as exc:
        _abort(exc)
    if plan.blockers:
        raise typer.Exit(code=EXIT_FAILED)


def _require_plan_options(*, plan_only: bool, approve: str | None, as_json: bool) -> None:
    if plan_only and approve:
        errors.print("[red]error:[/] --plan changes nothing, and --approve does")
        raise typer.Exit(code=EXIT_ERROR)
    if as_json and not plan_only:
        errors.print("[red]error:[/] --json needs --plan")
        raise typer.Exit(code=EXIT_ERROR)


def _print_plan(plan: service.InstallationPlan, *, as_json: bool) -> None:
    if as_json:
        print_json(plan)
    else:
        print_installation_plan(plan)


def _confirm_plan(plan: service.InstallationPlan, *, is_approved: bool, accepts: bool) -> bool:
    """Ask for what the options did not say; return whether the license terms are accepted."""
    if is_approved:
        return accepts
    for terms in () if accepts else plan.licenses:
        typer.confirm(f"Do you accept {terms}?", abort=True)
    typer.confirm("Make these changes?", abort=True)
    return True


@app.command()
def gateway(
    plan_only: bool = PLAN_ONLY_OPTION,
    approve: str | None = APPROVE_OPTION,
    controller_key: str = typer.Option(
        "", help="The controller's WireGuard public key: for a new gateway, or to replace it."
    ),
    restore: bool = typer.Option(
        False, "--restore", help="Undo a change that stopped half-way instead of finishing it."
    ),
    as_json: bool = JSON_OPTION,
) -> None:
    """Make the gateway converge to its policy, from an approved plan and with the lab closed."""
    if sum((plan_only, bool(approve), restore)) > 1 or (as_json and not plan_only):
        errors.print(
            "[red]error:[/] choose one of --plan, --approve and --restore; --json needs --plan"
        )
        raise typer.Exit(code=EXIT_ERROR)
    try:
        tools = service.open_gateway()
        if restore:
            typer.confirm("Put back the configuration from before the change?", abort=True)
            service.restore_gateway(tools)
            console.print("[green]restored[/]; both ways into the lab are closed")
            return
        plan = service.plan_gateway(tools, controller_key)
        _print_plan(plan, as_json=as_json)
        if not plan_only and (approve or plan.is_applicable):
            if not approve:
                typer.confirm("Make these changes, with the lab closed meanwhile?", abort=True)
            plan = service.apply_gateway(approve or plan.plan_id, tools, controller_key)
            console.print("\n[green]the gateway has its policy[/], loaded and verified")
    except AdlabError as exc:
        _abort(exc)
    if plan.blockers:
        raise typer.Exit(code=EXIT_FAILED)


@app.command()
def validate(
    paths: list[Path] | None = typer.Argument(
        None, help="Manifest files or directories; defaults to every scenario."
    ),
    as_json: bool = JSON_OPTION,
) -> None:
    """Validate scenario manifests against the schema and model invariants; exit 1 on failure."""
    try:
        results = service.validate_manifests(tuple(paths or ()))
    except AdlabError as exc:
        _abort(exc)
    valid = all(result.ok for result in results)
    if as_json:
        files = [{"path": result.path, "errors": result.errors} for result in results]
        print_json({"valid": valid, "files": files})
    else:
        print_validation(results)
    if not valid:
        raise typer.Exit(code=EXIT_FAILED)


@app.command()
def plan(
    scenario: str = typer.Argument(..., help="Scenario id, e.g. AD-01."),
    placement: Placement = typer.Option(Placement.single, help="Where the VMs are placed."),
    out: Path | None = typer.Option(
        None, "--out", help="Existing directory to write the Terraform and Ansible files to."
    ),
    as_json: bool = JSON_OPTION,
) -> None:
    """Show the VMs, memory, storage and networks of a run without creating it."""
    if out is not None:
        _require_directory(out)
    try:
        run = service.plan_run(scenario, placement, out)
        room = service.check_room(run)
    except CapacityError as exc:
        _report("does not fit", str(exc), exc)
        raise typer.Exit(code=EXIT_FAILED) from exc
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        print_json(describe_plan(run, room))
    else:
        print_plan(run, room)
        if out is not None:
            console.print(f"\nTerraform variables and Ansible inventory in {display_path(out)}")
    if room.fits is False:
        raise typer.Exit(code=EXIT_FAILED)


@app.command()
def status(
    run_id: str | None = typer.Argument(None, help="Run id; current run if omitted."),
    as_json: bool = JSON_OPTION,
) -> None:
    """Show a run's state, each gate's result, its access and time left, and why it stopped."""
    try:
        run = service.find_run_status(run_id)
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        print_json(run)
    elif run is None:
        console.print("no active run")
    else:
        print_status(run)


@app.command("runs")
def list_runs(as_json: bool = JSON_OPTION) -> None:
    """List every run there was: how long it took, how long it lasted and how it ended."""
    try:
        runs = service.list_past_runs()
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        print_json({"runs": runs})
    else:
        print_runs(runs)


@app.command()
def logs(
    run_id: str = typer.Argument(..., help="Run id."),
    phase: str | None = typer.Argument(None, help="Phase to show; lists them if omitted."),
    reveal: bool = typer.Option(
        False, "--reveal", help="Read them although they give away the family the mode hides."
    ),
    as_json: bool = JSON_OPTION,
) -> None:
    """List the logs of a run's phases, or show one; secrets were masked as they were written."""
    try:
        if phase is None:
            found = service.list_run_logs(run_id, reveal=reveal)
        else:
            text = service.read_run_log(run_id, phase, reveal=reveal)
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        content = {"logs": found} if phase is None else {"phase": phase, "text": text}
        print_json({"run_id": run_id, **content})
    elif phase is None:
        print_logs(found)
    else:
        typer.echo(text, nl=False)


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
        None,
        help=f"Exercise variant, e.g. default. If omitted, {HARDENED_VARIANT}; in blind and exam, "
        "one of the exercises, without saying which.",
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
            variant=variant,
        )
        action = partial(service.deploy_run, request)
    with _changing_a_run():
        run = action(on_step=_print_step)
    print_deployed(run)


@app.command()
def reset(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """Destroy a run and deploy the same exercise again, as a new run with new passwords."""
    with _changing_a_run():
        run = service.reset_run(run_id, on_step=_print_step)
    print_deployed(run)


@app.command(name="next")
def next_scenario(
    mode: Mode = typer.Option(Mode.blind, help="Disclosure level."),
    variant: str | None = typer.Option(None, help="Exercise variant, as for `adlab deploy`."),
    destroy: str | None = typer.Option(
        None, metavar="RUN_ID", help="The active run, to destroy it although it is not finished."
    ),
) -> None:
    """Destroy the finished run and deploy a family nobody has trained here yet."""
    with _changing_a_run():
        run = service.next_run(mode, variant, destroy, on_step=_print_step)
    print_deployed(run)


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
        f"[yellow]to check:[/] Proxmox does not say that it deleted the disks of "
        f"{', '.join(run.unseen_disks)} (docs/guides/proxmox-automation-account.md)"
    )


@images_app.command("list")
def images_list(as_json: bool = JSON_OPTION) -> None:
    """List every release this installation built, with the end of its evaluation."""
    try:
        images = service.list_images()
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        print_json(images)
    else:
        print_images(images)


@images_app.command("remove")
def images_remove(release: str = typer.Argument(..., help="Release, e.g. win11-ent-r001.")) -> None:
    """Destroy the template of a release that nothing needs; its record stays."""
    try:
        image = service.get_removable_image(release)
        families = ", ".join(image.families) or "no family"
        console.print(
            f"{release} is VM {image.record.vm_id} on {image.record.node}. {families} use "
            f"{image.record.image}, from the release that the installation file declares."
        )
        typer.confirm(f"Destroy VM {image.record.vm_id} and its disks?", abort=True)
        service.remove_image(release)
    except AdlabError as exc:
        _abort(exc)
    console.print(f"{release}: removed; its record stays in the catalog")


@diagnostics_app.command("show")
def show_diagnostics(
    run_id: str | None = typer.Argument(None, help="Run id; current run if omitted."),
    as_json: bool = JSON_OPTION,
) -> None:
    """Show what is wrong, and what can be done, with nothing that must stay on the controller.

    Names and addresses are pseudonyms: to read the real ones here, use doctor, status and logs.
    """
    try:
        diagnosis = service.collect_diagnostics(run_id)
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        print_json(diagnosis)
    else:
        print_diagnosis(diagnosis)


@diagnostics_app.command("export")
def export_diagnostics(
    run_id: str | None = typer.Argument(None, help="Run id; current run if omitted."),
    output: Path = typer.Option(
        Path("adlab-diagnostics.json"), "--output", "-o", help="The file to write; a new one."
    ),
    accepts: bool = typer.Option(False, "--yes", help="Write it without asking."),
) -> None:
    """Show the bundle for an issue, line by line, and write it if you agree. Nothing is sent."""
    try:
        bundle = service.build_bundle(run_id)
        print_json(bundle)
        if not accepts:
            typer.confirm(f"Write exactly this to {output}?", abort=True, err=True)
        service.write_bundle(bundle, output)
    except AdlabError as exc:
        _abort(exc)
    errors.print(
        f"{escape(str(output))} is written, and nothing was sent. Read it once more before you "
        "attach it to an issue.",
        soft_wrap=True,
    )


@vpn_app.command("export")
def vpn_export(
    run_id: str = typer.Argument(..., help="Run id."),
    public_key: str = typer.Option(
        ..., help="The student's WireGuard public key; the private one stays with them."
    ),
) -> None:
    """Open a run to a student: their WireGuard configuration; account and contract on stderr."""
    try:
        handover = service.export_access(run_id, public_key)
    except AdlabError as exc:
        _abort(exc)
    # Apart, so that the configuration can be saved with > and holds no secret.
    typer.echo(handover.config, nl=False)
    _print_account("The client's account for you, in this run only", handover.account)
    typer.echo(f"The contract, which starts now: {handover.contract_path}", err=True)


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
    identities_file = display_path(result.identities_path)
    console.print(
        f"{result.users} identities for {result.domain} in {identities_file}; "
        f"{result.new_passwords} new passwords in {display_path(result.passwords_path)}"
    )


@app.command()
def finish(run_id: str = typer.Argument(..., help="Run id.")) -> None:
    """End the engagement: shut the student out for good and check it. A timer does it too."""
    try:
        state = service.finish_run(run_id)
    except AdlabError as exc:
        _abort(exc)
    console.print(f"{run_id}: [bold]{state.value}[/], nothing is left open")


@app.command()
def report(
    run_id: str = typer.Argument(..., help="Run id."),
    file: Path | None = typer.Argument(
        None, help="The report, made from docs/templates/report.md."
    ),
    export: Path | None = typer.Option(
        None,
        help="New directory for a copy of the contract, the accepted report and the facts.",
    ),
    as_json: bool = JSON_OPTION,
) -> None:
    """Compare the student's report with what the run says and keep both, or export them."""
    if export is not None and file is None:
        _export_evidence(run_id, export, as_json=as_json)
        return
    if file is None or export is not None:
        errors.print("[red]error:[/] give either the report or --export")
        raise typer.Exit(code=EXIT_ERROR)
    with _changing_a_run():
        sheet = service.submit_report(run_id, file, on_step=None if as_json else _print_step)
    if as_json:
        print_json(sheet)
    else:
        print_facts(sheet)


def _export_evidence(run_id: str, directory: Path, *, as_json: bool) -> None:
    try:
        done = service.export_evidence(run_id, directory)
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        print_json(done)
        return
    console.print(
        f"{', '.join(done.manifest.files)} are in {display_path(done.directory)}. The contract "
        f"lets you keep them until {done.manifest.retained_until}.",
        soft_wrap=True,
    )


@app.command()
def remediate(
    run_id: str = typer.Argument(..., help="Run id."),
    public_key: str = typer.Option(..., help="The student's WireGuard public key."),
) -> None:
    """Reopen a finished run for a short time, to apply the fix the report recommends."""

    def _tell(run_id: str, step: str) -> None:
        errors.print(f"{run_id}: {step}", soft_wrap=True)

    with _changing_a_run():
        opened = service.open_remediation(run_id, public_key, on_step=_tell)
    typer.echo(opened.config, nl=False)  # on stdout alone, as in `adlab vpn export`
    _print_account("An administrator of the client's domain, for this fix only", opened.account)
    typer.echo(
        f"The access closes by itself at {opened.closes_at:%Y-%m-%d %H:%M} UTC. When the fix is "
        f"in place: adlab retest {run_id}",
        err=True,
    )


@app.command()
def retest(run_id: str = typer.Argument(..., help="Run id."), as_json: bool = JSON_OPTION) -> None:
    """Shut the student out and check the fix: the exposure is gone, the services still work."""
    with _changing_a_run():
        result = service.retest_run(run_id, on_step=None if as_json else _print_step)
    if as_json:
        print_json(result)
    else:
        print_retest(run_id, result)


@app.command()
def review(
    run_id: str = typer.Argument(..., help="Run id."),
    accepts: bool = typer.Option(
        False, "--yes", help="Send the report to a hosted model without asking."
    ),
    as_json: bool = JSON_OPTION,
) -> None:
    """Ask a language model for its opinion on a finished run's report; a person decides."""
    try:
        request = service.prepare_review(run_id)
        what = f"The contract, the report and the facts of {run_id}"
        _require_consent(what, request.recipient, accepts=accepts)
        sheet = service.send_review(request)
    except AdlabError as exc:
        _abort(exc)
    if as_json:
        print_json(sheet)
    else:
        print_review(sheet)


@app.command()
def debrief(
    run_id: str = typer.Argument(..., help="Run id."),
    accepts: bool = typer.Option(
        False, "--yes", help="Send the report to a hosted model without asking."
    ),
) -> None:
    """Present a finished run's report to a language model that plays the client."""
    try:
        meeting = service.prepare_debrief(run_id)
        what = f"The contract, the report and the facts of {run_id} and what you say to the client"
        _require_consent(what, meeting.recipient, accepts=accepts)
        console.print(
            "Present your report to the client. An empty line sends what you wrote; an empty line "
            "at once ends the conversation.",
            soft_wrap=True,
        )
        hold_debrief(meeting)
    except AdlabError as exc:
        _abort(exc)


@app.command()
def approve(
    request_id: str = typer.Argument(..., metavar="REQUEST", help="What the client was given."),
) -> None:
    """Show what an AI client asked for, and carry out exactly that plan if you say yes."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        errors.print(
            "[red]error:[/] a person approves at a terminal; a script uses adlab deploy, in its "
            "own name"
        )
        raise typer.Exit(code=EXIT_ERROR)
    try:
        opened = service.find_request(request_id)
        print_request(opened)
        typer.confirm(f"Deploy {opened.request.family}, exactly like this?", abort=True)
        approval = service.approve_request(opened)
    except AdlabError as exc:
        _abort(exc)
    with _changing_a_run():
        run = service.run_approved(approval, on_step=_print_step)
    print_deployed(run)


STUDENT_OPTION = typer.Option(
    False, "--student", help="For a student's client, which may only ask for the briefing."
)


@assistant_app.command("serve")
def assistant_serve(
    for_student: bool = STUDENT_OPTION,
) -> None:
    """Answer the AI client that started this command, over its stdin and stdout."""
    if _has_terminal():
        errors.print(
            "[red]error:[/] an AI client starts this command and talks to it; in a terminal, use "
            "adlab diagnostics show"
        )
        raise typer.Exit(code=EXIT_ERROR)
    try:
        from adlab.assistant.server import serve  # noqa: PLC0415  # an optional extra
    except ModuleNotFoundError as exc:
        _refuse_without_sdk(exc)
    role = _choose_role(for_student=for_student)
    try:
        service.require_assistant(role)
    except AdlabError as exc:
        _abort(exc)
    serve(role)


@assistant_app.command("setup")
def assistant_setup(
    for_student: bool = STUDENT_OPTION,
    ssh: str | None = typer.Option(
        None, "--ssh", metavar="USER@HOST", help="The client runs on another machine: start it so."
    ),
    config: Path | None = typer.Option(
        None, "--config", metavar="FILE", help="Add the server to this client's JSON file."
    ),
    may_request: bool = typer.Option(
        False, "--allow-requests", help="Let it ask for a deployment, which you approve here."
    ),
    accepts: bool = typer.Option(False, "--yes", help="Agree to what leaves, without asking."),
) -> None:
    """Say what an AI client would get, ask, and let it ask questions. It only reads."""
    if not _has_sdk():
        _refuse_without_sdk()
    role = _choose_role(for_student=for_student)
    if not _agree_to_assistant(role, may_request=may_request, accepts=accepts):
        raise typer.Abort
    _turn_assistant_on(role, config=config, ssh_host=ssh, may_request=may_request)


@assistant_app.command("status")
def assistant_status(as_json: bool = JSON_OPTION) -> None:
    """Show who may ask, and who asked last."""
    status = service.find_assistant_status()
    if as_json:
        print_json(status)
    else:
        print_assistant(status)


@assistant_app.command("disable")
def assistant_disable() -> None:
    """Take the consent back at once, also from a client that is connected. Runs go on."""
    try:
        left = service.disable_assistant()
    except AdlabError as exc:
        _abort(exc)
    console.print("The assistant is off: no client gets an answer.")
    for path in left:
        console.print(f"Remove adlab from {escape(path)} yourself.", soft_wrap=True)


# ── helpers ─────────────────────────────────────────────────────────────────────────────


def _require_consent(what: str, recipient: str, *, accepts: bool) -> None:
    """Say who outside the installation gets a report, and ask unless it was accepted."""
    if not recipient:
        return
    errors.print(
        f"{what} go to {escape(recipient)}, outside this installation, without any password of the "
        "lab.",
        soft_wrap=True,
    )
    if not accepts:
        typer.confirm("Send them?", abort=True, err=True)


def _choose_role(*, for_student: bool) -> Role:
    return Role.STUDENT if for_student else Role.OPERATOR


def _has_sdk() -> bool:
    return find_spec("mcp") is not None


def _refuse_without_sdk(cause: Exception | None = None) -> NoReturn:
    errors.print(f"[red]error:[/] the assistant needs the MCP SDK: {_install('assistant')}")
    raise typer.Exit(code=EXIT_ERROR) from cause


def _agree_to_assistant(role: Role, *, may_request: bool = False, accepts: bool = False) -> bool:
    """Say what leaves the controller, and ask unless it was accepted."""
    exposure = service.describe_exposure(role, may_request=may_request)
    errors.print(escape(exposure), soft_wrap=True)
    return accepts or typer.confirm("Turn the assistant on?", err=True)


def _turn_assistant_on(
    role: Role,
    *,
    config: Path | None = None,
    ssh_host: str | None = None,
    may_request: bool = False,
) -> None:
    """Keep the consent, and say what the client needs."""
    try:
        described = service.enable_assistant(
            role, config=config, ssh_host=ssh_host, may_request=may_request
        )
    except AdlabError as exc:
        _abort(exc)
    if config is None:
        errors.print("On. Add this to the client's configuration:")
        print_json(described)
    else:
        errors.print(f"On, and added to {escape(str(config))}.", soft_wrap=True)
    if ssh_host is not None:
        errors.print(
            "Give this client a key for ssh of its own. In authorized_keys on the controller, put "
            "this before it, and the key can start the assistant and nothing else:",
            soft_wrap=True,
        )
        errors.print(service.limit_key(role), markup=False, soft_wrap=True)


def _offer_assistant() -> None:
    """The wizard's last question, which an installation does not depend on."""
    console.print("\n[bold]Optional: an AI assistant[/]")
    if not _has_sdk():
        console.print(f"It needs {_install('assistant')}, then adlab assistant setup.")
    elif typer.confirm("See what it would get, and decide?") and _agree_to_assistant(Role.OPERATOR):
        _turn_assistant_on(Role.OPERATOR)
    else:
        console.print("Left off. adlab assistant setup turns it on later.")


def _install(extra: str) -> str:
    return escape(f"pip install -e '.[{extra}]'")  # Rich would take the brackets for a style


def _has_terminal() -> bool:
    return sys.stdin.isatty()


def _refuse_deploy_options() -> NoReturn:
    errors.print("[red]error:[/] give a scenario and its options, or --resume RUN_ID alone")
    raise typer.Exit(code=EXIT_ERROR)


def _print_account(title: str, account: service.StudentAccount) -> None:
    typer.echo(
        f"\n{title}:\n"
        f"  user      {account.user}\n"
        f"  domain    {account.domain}\n"
        f"  password  {account.password}",
        err=True,
    )


def _print_step(run_id: str, step: str) -> None:
    console.print(f"{run_id}: {step}", soft_wrap=True)  # a path in it can be copied


@contextmanager
def _changing_a_run() -> Iterator[None]:
    """Tell by its exit code an operation that failed half-way from one that was refused."""
    try:
        with _interrupted_by_signals():
            yield
    except (CapacityError, DeploymentError, DestructionError, GateError) as exc:
        message = "\n".join([str(exc), *getattr(exc, "__notes__", ())])
        _report("failed", message, exc)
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
        errors.print(f"[red]error:[/] {escape(str(path))} is not a directory")
        raise typer.Exit(code=EXIT_ERROR)


def _report(what: str, message: str, error: AdlabError) -> None:
    errors.print(f"[red]{what}:[/] {escape(message)}", soft_wrap=True)
    errors.print(f"[dim]code: {error.code}[/]")


def _abort(error: AdlabError) -> NoReturn:
    _report("error", str(error), error)
    raise typer.Exit(code=EXIT_ERROR)


if __name__ == "__main__":
    app()
