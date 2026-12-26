"""Locations of the repository data the platform reads and of the runs it records.

The catalog, the JSON Schemas and the scenario manifests live in the repository, so these
paths resolve against the source checkout (``pip install -e .``). Shipping them as package data
belongs to the installer milestone; until then only an editable install is supported.

Only the application service and the interface layer use these defaults. Domain functions
receive paths as arguments, which keeps them testable with temporary files.

This module belongs to the shared kernel: it must not import anything from ``adlab``.
"""

import os
from pathlib import Path

# src/adlab/settings.py -> parents[2] is the repository root.
REPO_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS_DIR = REPO_ROOT / "scenarios"
CATALOG_PATH = SCENARIOS_DIR / "catalog.yaml"
SCHEMAS_DIR = REPO_ROOT / "schemas"
SCENARIO_SCHEMA_PATH = SCHEMAS_DIR / "scenario.schema.json"


def runs_dir() -> Path:
    """Directory that holds one directory per run, outside the repository.

    Returns:
        ``ADLAB_RUNS_DIR`` if set, else the default ``terraform/stacks/run/run.sh`` also uses.
    """
    configured = os.environ.get("ADLAB_RUNS_DIR")
    return Path(configured) if configured else Path.home() / ".local/share/adlab/runs"
