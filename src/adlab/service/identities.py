"""Use case: write a run's synthetic identities and their passwords (plan day 24).

``identities.json`` comes from the scenario's seed and holds no secret. The users' passwords are
random per run, independent of the seed, and kept with the run's other secrets. They are created
once: a rerun keeps them, so accounts already in the directory still match.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.engine.identities import ASSESSOR, generate, list_administration, list_life_cycle
from adlab.engine.naming import domain_name
from adlab.engine.runs import SECRETS_DIR
from adlab.errors import ManifestError, RunError
from adlab.models import ScenarioManifest
from adlab.service.files import load_document, write_private
from adlab.service.run_secrets import load_or_create_passwords, load_passwords

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

IDENTITIES_FILE = "identities.json"
PASSWORDS_FILE = "identity-passwords.yml"
PASSWORDS_VARIABLE = "adlab_identity_passwords"
PROGRAM_PASSWORD_LENGTH = 30  # nobody types it, and the programs' own policy asks for it


@dataclass(frozen=True)
class IdentitiesResult:
    """What ``write_identities`` produced."""

    domain: str
    users: int
    identities_path: Path
    passwords_path: Path
    new_passwords: int


def write_identities(manifest_path: Path, out_dir: Path) -> IdentitiesResult:
    """Write a run's identities and any missing user passwords into its directory.

    Args:
        manifest_path: The scenario manifest (its seed and ``identity.user_count``).
        out_dir: The run's directory; it must exist.

    Returns:
        The domain, the user count, both files and how many passwords were added.

    Raises:
        ManifestError: If the manifest cannot be read or is invalid.
        RunError: If the run's password file cannot be read.
    """
    manifest = load_document(manifest_path, ScenarioManifest, ManifestError)
    passwords_path = out_dir / SECRETS_DIR / PASSWORDS_FILE
    known = load_passwords(passwords_path, PASSWORDS_VARIABLE)
    passwords = create_identities(manifest, out_dir)
    return IdentitiesResult(
        domain=domain_name(manifest.seed),
        users=manifest.identity.user_count,
        identities_path=out_dir / IDENTITIES_FILE,
        passwords_path=passwords_path,
        new_passwords=len(passwords) - len(known),
    )


def create_identities(manifest: ScenarioManifest, run_dir: Path) -> Mapping[str, str]:
    """Write a run's identities and any missing user passwords into its directory.

    Args:
        manifest: The scenario manifest, with the run's own seed.
        run_dir: The run's directory; it must exist.

    Returns:
        Every account's password, by its name: the users', the student's, and those of the
        background activity, of the life cycle, of administration and of the programs.

    Raises:
        RunError: If the run's password file cannot be read.
    """
    identities = generate(manifest.seed, manifest.identity.user_count, domain_name(manifest.seed))
    write_private(run_dir / IDENTITIES_FILE, json.dumps(identities, indent=2) + "\n")
    background: dict[str, list[dict[str, str]]] = identities["background"]  # type: ignore[assignment]
    path = run_dir / SECRETS_DIR / PASSWORDS_FILE
    programs = [*identities["life_cycle"]["programs"], *identities["programs"]]  # type: ignore[index,misc]
    lasting = [str(account["sam"]) for account in programs]
    load_or_create_passwords(path, PASSWORDS_VARIABLE, lasting, PROGRAM_PASSWORD_LENGTH)
    # A disabled account gets one too: without it, the directory says that it needs none.
    accounts = [*identities["users"], *background["stations"], *background["forgotten"]]  # type: ignore[misc]
    accounts += [*list_life_cycle(identities), *list_administration(identities)]
    names = [str(account["sam"]) for account in accounts]
    return load_or_create_passwords(path, PASSWORDS_VARIABLE, [*names, *lasting, ASSESSOR])


def list_stations(run_dir: Path) -> tuple[str, ...]:
    """List the accounts of the devices that work by themselves in a run.

    Args:
        run_dir: The run's directory; its confidential files must be open.

    Returns:
        Their names; none in a run deployed before it had any.

    Raises:
        RunError: If the run's identities cannot be read.
    """
    path = run_dir / IDENTITIES_FILE
    try:
        background = json.loads(path.read_text(encoding="utf-8")).get("background", {})
        return tuple(str(station["sam"]) for station in background.get("stations", ()))
    except (OSError, ValueError, KeyError) as exc:
        msg = f"cannot read the run's identities, {path}"
        raise RunError(msg) from exc
