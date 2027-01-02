"""Files the use cases read and write: YAML documents and owner-only run files."""

from __future__ import annotations

import os
import stat
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, TypeVar

import yaml
from pydantic import BaseModel

if TYPE_CHECKING:
    from adlab.errors import AdlabError

ModelT = TypeVar("ModelT", bound=BaseModel)


def read_file(path: Path, error: type[AdlabError]) -> str:
    """Read a text file.

    Args:
        path: The file.
        error: The error to raise when it cannot be read.

    Returns:
        Its content.
    """
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"cannot read {path}: {exc}"
        raise error(msg) from exc


def load_document(path: Path, model: type[ModelT], error: type[AdlabError]) -> ModelT:
    """Read a YAML file into its model.

    Args:
        path: The file.
        model: The model it must satisfy.
        error: The error to raise when it cannot be read or is invalid.

    Returns:
        The document.
    """
    try:
        return model.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except yaml.YAMLError as exc:
        # PyYAML's message quotes the line it stopped at, which may be a pasted credential.
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 1})" if mark else ""
        msg = f"cannot read {path}: not valid YAML{where}"
        raise error(msg) from exc
    except (OSError, ValueError) as exc:
        msg = f"cannot read {path}: {exc}"
        raise error(msg) from exc


def write_private(path: Path, text: str) -> None:
    """Write a file that only its owner can read, whatever the umask.

    Args:
        path: The file; it is replaced if it exists.
        text: Its new content.
    """
    write_private_bytes(path, text.encode())


def replace_file(path: Path, text: str) -> None:
    """Replace a file at once: an interruption leaves the old one or the new one.

    The directory may belong to somebody else, who could put a link where the draft goes. So the
    draft has a name nobody can guess, is new, and is only changed through its descriptor.

    Args:
        path: The file. It keeps its owner and permissions; a new one is for its owner only.
        text: Its new content.
    """
    before = path.stat() if path.exists() else None
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".draft", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as draft:
            draft.write(text)
            draft.flush()
            if before is not None:
                os.fchown(fd, before.st_uid, before.st_gid)
                os.fchmod(fd, stat.S_IMODE(before.st_mode))
            os.fsync(fd)
        Path(name).replace(path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def write_private_bytes(path: Path, content: bytes) -> None:
    """Write a file that only its owner can read, on the disk before anything else happens.

    Args:
        path: The file; it is replaced if it exists.
        content: Its new content.
    """
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(fd)
    path.chmod(0o600)  # O_CREAT's mode does not apply to a file that already existed
