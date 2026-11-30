"""Use case: write a run's synthetic identities and their passwords (plan day 24).

``identities.json`` comes from the scenario's seed and holds no secret. The users' passwords are
random per run, independent of the seed, and kept in an owner-only file next to the run's other
secrets. They are created once: a rerun keeps them, so accounts already in the directory still
match.
"""

from __future__ import annotations

import json
import os
import secrets
import string
from dataclasses import dataclass
from typing import TYPE_CHECKING

import yaml

from adlab.engine.identities import generate
from adlab.engine.naming import domain_name
from adlab.errors import ManifestError
from adlab.models.scenario import ScenarioManifest

if TYPE_CHECKING:
    from pathlib import Path

IDENTITIES_FILE = "identities.json"
PASSWORDS_FILE = "identity-passwords.yml"
PASSWORD_LENGTH = 20
SYMBOLS = "!#%*+-=?@^_"  # no quote, backslash, dollar, ampersand, brace or space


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
    """
    manifest = _load_manifest(manifest_path)
    domain = domain_name(manifest.seed)
    identities = generate(manifest.seed, manifest.identity.user_count, domain)
    identities_path = out_dir / IDENTITIES_FILE
    _write_private(identities_path, json.dumps(identities, indent=2) + "\n")

    passwords_path = out_dir / PASSWORDS_FILE
    passwords = _read_passwords(passwords_path)
    users = [str(user["sam"]) for user in identities["users"]]  # type: ignore[attr-defined]
    missing = [sam for sam in users if sam not in passwords]
    for sam in missing:
        passwords[sam] = _new_password()
    if missing or not passwords_path.exists():
        _write_private(passwords_path, _passwords_yaml(passwords))
    return IdentitiesResult(domain, len(users), identities_path, passwords_path, len(missing))


def _load_manifest(path: Path) -> ScenarioManifest:
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        return ScenarioManifest.model_validate(document)
    except (OSError, yaml.YAMLError, ValueError) as exc:
        msg = f"{path}: cannot read the manifest: {exc}"
        raise ManifestError(msg) from exc


def _read_passwords(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    # A SafeLoader subclass: it builds only plain data, and reads Ansible's !unsafe as a string.
    document = yaml.load(path.read_text(encoding="utf-8"), Loader=_UnsafeTagLoader)  # noqa: S506
    return {
        str(k): str(v) for k, v in ((document or {}).get("adlab_identity_passwords") or {}).items()
    }


class _UnsafeTagLoader(yaml.SafeLoader):
    """``yaml.SafeLoader`` plus Ansible's ``!unsafe`` tag, read as a plain string."""


def _unsafe_scalar(loader: yaml.SafeLoader, node: yaml.Node) -> str:
    if not isinstance(node, yaml.ScalarNode):
        msg = "!unsafe must tag a scalar"
        raise yaml.constructor.ConstructorError(None, None, msg, node.start_mark)
    return str(loader.construct_scalar(node))


_UnsafeTagLoader.add_constructor("!unsafe", _unsafe_scalar)


def _new_password() -> str:
    """A random password with every character class Windows' complexity rule asks for."""
    alphabet = string.ascii_letters + string.digits + SYMBOLS
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(PASSWORD_LENGTH))
        classes = (string.ascii_lowercase, string.ascii_uppercase, string.digits, SYMBOLS)
        if all(any(c in cls for c in password) for cls in classes):
            return password


def _passwords_yaml(passwords: dict[str, str]) -> str:
    lines = [
        "# The run's synthetic users' passwords: random per run, never derived from the seed.",
        "# Owner-only; ansible/run-playbook.sh passes it with -e. Copy it nowhere.",
        "adlab_identity_passwords:",
        *(f"  {sam}: !unsafe {json.dumps(passwords[sam])}" for sam in sorted(passwords)),
    ]
    return "\n".join(lines) + "\n"


def _write_private(path: Path, text: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    path.chmod(0o600)
