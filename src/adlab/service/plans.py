"""Use case: plan a run without creating it (``adlab plan``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.catalog import find_family, load_catalog
from adlab.engine.compiler import compile_run
from adlab.engine.render import render_inventory, render_tfvars
from adlab.engine.runs import RunRegistry
from adlab.errors import CatalogError, CompileError, InstallationError, ManifestError, RunError
from adlab.models import FamilyDefinition, Installation, Placement, ScenarioManifest
from adlab.service.files import load_document, write_private
from adlab.settings import CATALOG_PATH, SCENARIOS_DIR, SCHEMAS_DIR, installation_path, runs_dir

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun

TFVARS_FILE = "run.auto.tfvars.json"
INVENTORY_FILE = "inventory.yml"
EXAMPLE_INSTALLATION = SCHEMAS_DIR / "installation.example.yaml"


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
    manifest, family = _load_scenario(scenario)
    installation = _load_installation(installation_path())
    run_id = RunRegistry(runs_dir()).next_run_id(installation.installation_id)
    run = compile_run(run_id, manifest, family, installation, placement)
    if out_dir is not None:
        _write_run_files(run, out_dir.resolve())
    return run


def _load_scenario(scenario: str) -> tuple[ScenarioManifest, FamilyDefinition]:
    entry = find_family(load_catalog(CATALOG_PATH), scenario)
    if entry is None:
        msg = f"no scenario {scenario!r} in the catalog; `adlab catalog` lists them"
        raise CatalogError(msg)
    directory = SCENARIOS_DIR / f"{entry.id}-{entry.codename.lower()}"
    definition = directory / "family.yaml"
    if not definition.exists():
        msg = f"{entry.id} has no family.yaml yet: its topology is not built"
        raise CompileError(msg)
    manifest = load_document(directory / "manifest.yaml", ScenarioManifest, ManifestError)
    return manifest, load_document(definition, FamilyDefinition, ManifestError)


def _load_installation(path: Path) -> Installation:
    if not path.exists():
        msg = f"{path} does not exist; copy {EXAMPLE_INSTALLATION} there and set your nodes"
        raise InstallationError(msg)
    return load_document(path, Installation, InstallationError)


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
