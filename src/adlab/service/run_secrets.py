"""A run's secrets: random, independent of the seed, kept owner-only in ``<run>/secrets/``.

Each file is a YAML document for ``ansible-playbook -e @file``. Values carry Ansible's ``!unsafe``
tag, so that it never reads a password as a template.
"""

from __future__ import annotations

import json
import secrets
import string
from functools import partial
from typing import TYPE_CHECKING, Any

import yaml

from adlab.engine.logs import PRIVATE_DIR
from adlab.engine.runs import SECRETS_DIR
from adlab.errors import RunError
from adlab.service.files import write_private

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Mapping
    from pathlib import Path

    from adlab.engine.ports import BootstrapCredentials

CREDENTIALS_FILE = "credentials.yml"
ARTIFACT_FILE = "target-artifact.yml"
ARTIFACT_VARIABLE = "target_artifact_ids"
ROLE_SECRETS = "*-secrets.yml"  # what a family's own role draws and leaves in the run's directory
# In the same directory, and no password: the documents' identifiers and the hosts LAPS manages.
WITHOUT_SECRETS = frozenset({ARTIFACT_FILE, "domain-managed.yml"})
PASSWORD_LENGTH = 20
SYMBOLS = "!#%*+-=?@^_"  # no quote, backslash, dollar, ampersand, brace or space
HEADER = "# A run's secrets: random, never derived from the seed. Owner-only; copy it nowhere."


def load_or_create_passwords(
    path: Path, variable: str, names: Iterable[str], length: int = PASSWORD_LENGTH
) -> dict[str, str]:
    """Load a file of passwords, drawing the missing ones.

    An existing password is never replaced: the account it belongs to may already have it.

    Args:
        path: The file, inside the run's ``secrets`` directory.
        variable: The Ansible variable the file defines.
        names: Who needs a password.
        length: The length of the passwords it draws.

    Returns:
        Every password in the file, by name.

    Raises:
        RunError: If the file exists and cannot be read.
    """
    return _load_or_create(path, variable, names, partial(_new_password, length))


def load_passwords(path: Path, variable: str) -> dict[str, str]:
    """Load a file of passwords.

    Args:
        path: The file, inside the run's ``secrets`` directory.
        variable: The Ansible variable the file defines.

    Returns:
        The passwords, by name; none if the file does not exist.

    Raises:
        RunError: If the file exists and cannot be read.
    """
    entries = _load(path).get(variable) or {}
    return {str(name): str(password) for name, password in entries.items()}


def load_or_create_artifact_ids(run_dir: Path, hosts: Iterable[str]) -> dict[str, str]:
    """Load the identifiers the run's target artifacts carry, drawing them the first time.

    Whoever cites one has read the artifact of that host (ADR-0021), so nothing public gives it
    away, and neither does the identifier of another host.

    Args:
        run_dir: The run's directory.
        hosts: The run's machines; the family decides which of them hold an artifact.

    Returns:
        The identifiers, by host, in the form of a register's reference.

    Raises:
        RunError: If their file exists and cannot be read.
    """
    path = run_dir / SECRETS_DIR / ARTIFACT_FILE
    return _load_or_create(path, ARTIFACT_VARIABLE, hosts, _new_artifact_id)


def list_secrets(run_dir: Path) -> tuple[str, ...]:
    """List every password of a run, those its roles drew included, to mask or to look for them.

    Args:
        run_dir: The run's directory.

    Returns:
        The passwords.

    Raises:
        RunError: If one of the files cannot be read.
    """
    paths = [path for path in (run_dir / SECRETS_DIR).rglob("*") if path.is_file()]
    paths += run_dir.glob(ROLE_SECRETS)
    found: set[str] = set()
    for path in paths:
        if path.name in WITHOUT_SECRETS:
            continue
        if path.suffix == ".yml":
            found |= set(_list_texts(_load(path)))
        else:  # Ansible's password lookup: the password, and perhaps its salt
            found.add(path.read_text(encoding="utf-8").partition(" salt=")[0].strip())
    return tuple(sorted(found - {""}))


def write_credentials(run_dir: Path, credentials: BootstrapCredentials) -> None:
    """Write the passwords the VMs were created with, for the bootstrap phase.

    Args:
        run_dir: The run's directory.
        credentials: The passwords.
    """
    lines = [
        *_render_map("adlab_bootstrap_passwords", credentials.passwords),
        f"adlab_dsrm_password: !unsafe {json.dumps(credentials.dsrm_password)}",
    ]
    _write(run_dir / SECRETS_DIR / CREDENTIALS_FILE, lines)


def _load_or_create(
    path: Path, variable: str, names: Iterable[str], draw: Callable[[], str]
) -> dict[str, str]:
    values = load_passwords(path, variable)
    missing = [name for name in names if name not in values]
    if missing or not path.exists():
        values |= {name: draw() for name in missing}
        _write(path, _render_map(variable, values))
    return values


def _load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        # A SafeLoader subclass: it builds only plain data, and reads !unsafe as a string.
        document = yaml.load(path.read_text(encoding="utf-8"), Loader=_UnsafeTagLoader)  # noqa: S506
    except (OSError, ValueError, yaml.YAMLError) as exc:
        # The parser's message quotes the line it stopped at, which may be a password.
        msg = f"{path}: cannot read the run's secrets"
        raise RunError(msg) from exc
    return document or {}


def _list_texts(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for entry in value.values():
            yield from _list_texts(entry)
    elif isinstance(value, list):
        for entry in value:
            yield from _list_texts(entry)


def _write(path: Path, lines: Iterable[str]) -> None:
    path.parent.mkdir(mode=PRIVATE_DIR, exist_ok=True)
    write_private(path, "\n".join([HEADER, *lines]) + "\n")


def _render_map(variable: str, values: Mapping[str, str]) -> list[str]:
    # A JSON string is a YAML double-quoted scalar.
    entries = (f"  {name}: !unsafe {json.dumps(values[name])}" for name in sorted(values))
    return [f"{variable}:", *entries]


class _UnsafeTagLoader(yaml.SafeLoader):
    """``yaml.SafeLoader`` plus Ansible's ``!unsafe`` tag, read as a plain string."""


def _unsafe_scalar(loader: yaml.SafeLoader, node: yaml.Node) -> str:
    if not isinstance(node, yaml.ScalarNode):
        msg = "!unsafe must tag a scalar"
        raise yaml.constructor.ConstructorError(None, None, msg, node.start_mark)
    return str(loader.construct_scalar(node))


_UnsafeTagLoader.add_constructor("!unsafe", _unsafe_scalar)


def _new_artifact_id() -> str:
    return f"CR-{secrets.token_hex(6).upper()}"


def _new_password(length: int) -> str:
    """A random password with every character class Windows' complexity rule asks for."""
    alphabet = string.ascii_letters + string.digits + SYMBOLS
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(length))
        classes = (string.ascii_lowercase, string.ascii_uppercase, string.digits, SYMBOLS)
        if all(any(c in cls for c in password) for cls in classes):
            return password
