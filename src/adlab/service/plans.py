"""Use case: plan a run without creating it (``adlab plan``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.compiler import compile_run
from adlab.engine.render import render_inventory, render_tfvars
from adlab.engine.runs import INVENTORY_FILE, TFVARS_FILE, RunRegistry
from adlab.errors import RunError
from adlab.models import Placement
from adlab.service.files import write_private
from adlab.service.scenarios import load_installation, load_scenario
from adlab.settings import installation_path, runs_dir

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun


def plan_run(
    scenario: str, placement: Placement = Placement.single, out_dir: Path | None = None
) -> CompiledRun:
    """Compile a scenario for this installation; nothing is provisioned or registered.

    Args:
        scenario: The family's identifier, e.g. ``AD-01``.
        placement: How the VMs are spread over the nodes.
        out_dir: An existing directory that gets the Terraform variables and the Ansible
            inventory; ``None`` writes nothing.

    Returns:
        The run, under the id the next deployment would take.

    Raises:
        CatalogError: If the scenario is not in the catalog.
        InstallationError: If the installation file is missing or invalid.
        ManifestError: If the scenario's files are invalid.
        CompileError: If the scenario has no topology yet or does not fit the installation.
        RunError: If ``out_dir`` already holds a run's files.
    """
    manifest, family = load_scenario(scenario)
    installation = load_installation(installation_path())
    run_id = RunRegistry(runs_dir()).next_run_id(installation.installation_id)
    run = compile_run(run_id, manifest, family, installation, placement)
    if out_dir is not None:
        _write_run_files(run, out_dir.resolve())
    return run


def _write_run_files(run: CompiledRun, out_dir: Path) -> None:
    files = {
        out_dir / TFVARS_FILE: render_tfvars(run),
        out_dir / INVENTORY_FILE: render_inventory(run, out_dir),
    }
    for path in files:
        # Terraform would apply a replaced definition to the VMs of the run that owns it.
        if path.exists():
            msg = f"{path} already exists; use an empty directory"
            raise RunError(msg)
    for path, text in files.items():
        write_private(path, text)
