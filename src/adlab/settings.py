"""Locations of the repository data, the installation file and the recorded runs.

The catalog, the JSON Schemas, the scenarios and the code that builds them live in the
repository, so these paths resolve against the source checkout (``pip install -e .``). Shipping
them as package data belongs to the installer milestone; until then only an editable install is
supported.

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
ANSIBLE_DIR = REPO_ROOT / "ansible"
RUN_STACK_DIR = REPO_ROOT / "terraform/stacks/run"
PACKER_DIR = REPO_ROOT / "packer"
IMAGES_PATH = PACKER_DIR / "images.yaml"
GATEWAY_PROGRAM = REPO_ROOT / "networking/opnsense/gateway.php"
ASSISTANT_LAUNCHER = REPO_ROOT / "scripts/adlab-assistant.sh"


def runs_dir() -> Path:
    """Directory that holds one directory per run, outside the repository.

    Returns:
        ``ADLAB_RUNS_DIR`` if set, else the default ``terraform/stacks/run/run.sh`` also uses.
    """
    configured = os.environ.get("ADLAB_RUNS_DIR")
    return Path(configured) if configured else Path.home() / ".local/share/adlab/runs"


def gateway_journal_path() -> Path:
    """The record of every change to the gateway, next to the runs.

    Returns:
        The file, one JSON object per line.
    """
    return runs_dir().parent / "gateway/changes.jsonl"


def platform_journal_path() -> Path:
    """The record of every change to the provider, next to the runs.

    Returns:
        The file, one JSON object per line.
    """
    return runs_dir().parent / "platform/changes.jsonl"


def approval_journal_path() -> Path:
    """The record of every operation that a client asked for and a person allowed.

    Returns:
        The file, one JSON object per line. Turning the assistant off does not remove it.
    """
    return runs_dir().parent / "approvals.jsonl"


def assistant_dir() -> Path:
    """Who may use the assistant, next to the runs. It only exists while somebody may.

    Returns:
        The directory, with the consent and the last call of each identity.
    """
    return runs_dir().parent / "assistant"


def images_dir() -> Path:
    """The image catalog, next to the runs: the record of every release this installation built.

    Returns:
        The directory, with one YAML file per release and the logs of the builds.
    """
    return runs_dir().parent / "images"


def installation_path() -> Path:
    """The file that describes this installation, outside the repository.

    Returns:
        ``ADLAB_INSTALLATION_FILE`` if set, else ``~/.config/adlab/installation.yaml``.
    """
    configured = os.environ.get("ADLAB_INSTALLATION_FILE")
    return Path(configured) if configured else Path.home() / ".config/adlab/installation.yaml"
