"""Build the one sanitizer every answer that leaves the controller goes through (ADR-0055)."""

from __future__ import annotations

import hmac
import os
import re
import secrets
from contextlib import suppress
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from adlab.engine.runs import PRIVATE_DIR
from adlab.engine.sanitizer import Sanitizer
from adlab.errors import InstallationError, RunError, SchemaError
from adlab.networking.opnsense import URL_VARIABLE
from adlab.providers.proxmox import ENDPOINT_VARIABLE
from adlab.service.files import write_private_bytes
from adlab.service.run_secrets import list_secrets
from adlab.service.scenarios import load_installation
from adlab.settings import installation_path, runs_dir

HOST_VARIABLES = {ENDPOINT_VARIABLE: "provider", URL_VARIABLE: "gateway"}
KEY_FILE = ".pseudonyms.key"
KEY_BYTES = 32
SECRET_VARIABLE = re.compile(r"TOKEN|PASSW|PASSPHRASE|SECRET|CREDENTIAL|KEY", re.IGNORECASE)
MIN_SECRET = 8  # a variable like KEYTIMEOUT=1 would mask every 1


def build_sanitizer(run_id: str | None = None) -> Sanitizer:
    """Gather what is known by value: the secrets of the operator and of a run, and the names.

    Args:
        run_id: The run whose secrets are known too, unless they are sealed.

    Returns:
        What every text that leaves goes through.

    Raises:
        RunError: If the key of the pseudonyms can neither be read nor drawn.
    """
    known = [
        value
        for name, value in os.environ.items()
        if SECRET_VARIABLE.search(name) and len(value) >= MIN_SECRET
    ]
    root = runs_dir()
    if run_id is not None:
        known += list_secrets(root / run_id)  # none while they are sealed
    return Sanitizer(_load_key(root / KEY_FILE), known, _list_aliases())


def sign_content(content: str) -> str:
    """Give a content a name that follows all of it and gives nothing of it away.

    Args:
        content: The content, which may hold addresses and names.

    Returns:
        Hexadecimal digits. Nobody without the key of the pseudonyms can find the content by trying.

    Raises:
        RunError: If the key can neither be read nor drawn.
    """
    return hmac.new(_load_key(runs_dir() / KEY_FILE), content.encode(), sha256).hexdigest()


def _list_aliases() -> dict[str, str]:
    user = Path.home().name
    aliases = {} if user == "root" else {user: "operator"}
    for variable, alias in HOST_VARIABLES.items():
        aliases[_find_host(os.environ.get(variable, ""))] = alias
    try:
        installation = load_installation(installation_path())
    except (InstallationError, SchemaError):
        return aliases  # a check says so; addresses are still found by their shape
    for number, node in enumerate(installation.resources.nodes, start=1):
        aliases[node.name] = f"node-{number}"
    for number, host in enumerate(installation.network.protected, start=1):
        aliases[str(host.address)] = f"protected-{number}"
    for target in installation.deployment.targets:
        aliases[_find_host(target.endpoint)] = "provider"
    return aliases


def _find_host(url: str) -> str:
    try:
        return urlsplit(url).hostname or ""
    except ValueError:
        return ""  # its own check says that it is no address


def _load_key(path: Path) -> bytes:
    """Read what the pseudonyms are made with, and draw it the first time."""
    try:
        if not path.exists():
            path.parent.mkdir(mode=PRIVATE_DIR, parents=True, exist_ok=True)
            draft = path.with_name(f"{path.name}.{os.getpid()}")
            write_private_bytes(draft, secrets.token_bytes(KEY_BYTES))
            with suppress(FileExistsError):  # another command was faster, and its key counts
                path.hardlink_to(draft)
            draft.unlink()
        return path.read_bytes()
    except OSError as exc:
        msg = f"cannot read or write the key of the pseudonyms, {path}: {exc.strerror}"
        raise RunError(msg) from exc
