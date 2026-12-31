"""Files the use cases read and write: YAML documents and owner-only run files."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, TypeVar

import yaml
from pydantic import BaseModel

if TYPE_CHECKING:
    from pathlib import Path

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
