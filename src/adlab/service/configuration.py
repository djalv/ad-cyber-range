"""Use case: write the installation file, from another file or from answers (``adlab init``)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import IPv4Address
from typing import TYPE_CHECKING, NamedTuple

import yaml

from adlab.engine.runs import RunRegistry
from adlab.errors import InstallationError
from adlab.models.installation import RUN_POOL
from adlab.service.files import read_file, write_private
from adlab.service.scenarios import INSTALLATION_SCHEMA
from adlab.settings import installation_path, runs_dir
from adlab.validation.installation_check import find_installation_errors
from adlab.validation.manifest_check import load_schema_validator

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path

HEADER = """\
# Written by adlab init; schemas/installation.example.yaml explains each value.
# It never holds a secret, only secret:// references.
---
"""
CREDENTIALS_REF = "secret://proxmox/lab"
# Spec §13.7 sizes the profiles by the host's nominal RAM (16, 32, 64 and 128 GB); its system
# always sees a little less.
PROFILES = ((96, "enterprise"), (48, "advanced"), (24, "standard"), (0, "basic"))


class ProtectedMachine(NamedTuple):
    """A machine no run may reach, with a TCP port it answers on."""

    name: str
    address: IPv4Address
    port: int


# The student's end of the VPN, whose address the network plan fixes.
STUDENT_TUNNEL = ProtectedMachine("student tunnel", IPv4Address("10.220.0.10"), 22)


@dataclass(frozen=True)
class InstallationAnswers:
    """What only the operator knows; the rest of the file has one supported value today.

    Attributes:
        ram_gb: RAM the node's system sees, in GiB.
        reserved_gb: RAM the runs never get, in GiB.
        templates: VM ID of each image's release template.
        probe_template: VM ID of the containment probe's.
    """

    installation_id: str
    endpoint: str
    node: str
    ram_gb: float
    reserved_gb: float
    templates: Mapping[str, int]
    probe_template: int
    protected: Sequence[ProtectedMachine]


@dataclass(frozen=True)
class InstallationResult:
    """What became of the installation file.

    Attributes:
        path: Where it is.
        changed: Whether it was written.
        previous: Where the file it replaced was kept.
        errors: Why it was not written; no value is quoted.
    """

    path: Path
    changed: bool
    previous: Path | None = None
    errors: tuple[str, ...] = ()


def draft_configuration(answers: InstallationAnswers) -> str:
    """Turn the operator's answers into an installation file.

    Args:
        answers: The answers.

    Returns:
        The file's content, still to be validated.
    """
    document = {
        "schema_version": 1,
        "installation_id": answers.installation_id,
        "deployment": {
            "provider": "proxmox",
            "topology": "standalone",
            "targets": [
                {
                    "id": "pve-local",
                    "endpoint": answers.endpoint,
                    "credentials_ref": CREDENTIALS_REF,
                    "node": answers.node,
                    "storage": "local-lvm",
                }
            ],
        },
        "network": {
            "access": "local",
            "vpn": {"backend": "wireguard"},
            "firewall": {"backend": "opnsense", "mode": "managed"},
            "run_pool": RUN_POOL,
            "default_policy": "deny",
            "internet_egress": False,
            "protected": [
                {"name": name, "address": str(address), "port": port}
                for name, address, port in answers.protected
            ],
        },
        "resources": {
            "profile": next(name for ram_gb, name in PROFILES if answers.ram_gb >= ram_gb),
            "nodes": [
                {
                    "name": answers.node,
                    "ram_gb": answers.ram_gb,
                    "reserved_gb": answers.reserved_gb,
                    "templates": dict(answers.templates),
                    "probe_template": answers.probe_template,
                }
            ],
        },
        "security": {"containment_validation": "required", "fail_closed": True},
    }
    return HEADER + yaml.safe_dump(document, sort_keys=False, allow_unicode=True)


def install_configuration(
    source: Path, *, replace: bool = False, now: Callable[[], datetime] = lambda: datetime.now(UTC)
) -> InstallationResult:
    """Validate a file and make it this machine's installation file, comments included.

    Args:
        source: The file.
        replace: Whether it may replace a different one.
        now: The clock.

    Returns:
        What was done, or why the file is invalid.

    Raises:
        InstallationError: If a file cannot be read or written, or there is one already.
        SchemaError: If the schema itself is missing or invalid.
    """
    return save_configuration(read_file(source, InstallationError), replace=replace, now=now)


def save_configuration(
    text: str, *, replace: bool = False, now: Callable[[], datetime] = lambda: datetime.now(UTC)
) -> InstallationResult:
    """Validate the content of an installation file and write it where the engine reads it.

    Args:
        text: The content.
        replace: Whether it may replace a different one, which is kept beside it.
        now: The clock.

    Returns:
        What was done, or why the content is invalid.

    Raises:
        InstallationError: If a file cannot be read or written, or there is one already.
        SchemaError: If the schema itself is missing or invalid.
    """
    path = installation_path()
    errors = find_installation_errors(text, load_schema_validator(INSTALLATION_SCHEMA))
    if errors:
        return InstallationResult(path, changed=False, errors=errors)
    current = read_file(path, InstallationError) if path.exists() else None
    if current == text:
        return InstallationResult(path, changed=False)
    previous = None
    # The lock: no run may be created from the old file while it is replaced.
    with RunRegistry(runs_dir()).writing():
        require_replaceable(replace=replace)
        try:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if current is not None:
                previous = path.with_name(f"{path.name}.before-{now():%Y%m%dT%H%M%SZ}")
                write_private(previous, current)
            write_private(path, text)
        except OSError as exc:
            msg = f"cannot write {path}: {exc}"
            raise InstallationError(msg) from exc
    return InstallationResult(path, changed=True, previous=previous)


def require_replaceable(*, replace: bool) -> None:
    """Refuse to change the installation file by accident, or while a run depends on it.

    Args:
        replace: Whether the operator asked for a replacement.

    Raises:
        InstallationError: If there is a file and nobody asked, or a run is active.
        RunError: If a run's record is unusable: it could be the active run.
    """
    path = installation_path()
    if not path.exists():
        return
    if not replace:
        msg = f"{path} exists; --replace writes another one and keeps a copy of it"
        raise InstallationError(msg)
    active = RunRegistry(runs_dir()).find_active()
    if active is not None:
        msg = f"run {active.run_id} is active and was built from {path}; destroy it first"
        raise InstallationError(msg)
