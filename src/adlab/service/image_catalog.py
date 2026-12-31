"""The image catalog of this installation: the record of every release, one YAML file each."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import yaml

from adlab.engine.logs import PRIVATE_DIR
from adlab.errors import ImageError
from adlab.models.image import ImageDefinitions, ImageRecord
from adlab.preflight.images import check_release, merge_findings
from adlab.service.files import load_document, write_private
from adlab.settings import IMAGES_PATH, images_dir

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from adlab.engine.ports import TemplateSurvey
    from adlab.models.image import ImageDefinition
    from adlab.preflight.platform import Finding

SUFFIX = ".yaml"


def load_definitions() -> dict[str, ImageDefinition]:
    """Load how each image is made.

    Returns:
        The definitions, by image.

    Raises:
        ImageError: If the file is missing or invalid.
    """
    return load_document(IMAGES_PATH, ImageDefinitions, ImageError).images


def list_records() -> tuple[ImageRecord, ...]:
    """List every release this installation ever recorded.

    Returns:
        The records, by name; the removed releases are among them.

    Raises:
        ImageError: If one of them cannot be read.
    """
    records = []
    for path in sorted(images_dir().glob(f"*{SUFFIX}")):
        record = load_document(path, ImageRecord, ImageError)
        if path != _get_path(record):
            msg = f"{path} is the record of {record.release} ({record.vm_id})"
            raise ImageError(msg)
        records.append(record)
    return tuple(records)


def save_record(record: ImageRecord) -> None:
    """Add a release to the catalog.

    Args:
        record: Its record.

    Raises:
        ImageError: If there is one by that name already, or it cannot be written.
    """
    if _get_path(record).exists():
        msg = f"{record.release} is recorded already, and a release never changes"
        raise ImageError(msg)
    _write(record)


def mark_removed(record: ImageRecord) -> None:
    """Say in a record that its template is gone.

    Args:
        record: The record, which stays so that its name is never given to another build.

    Raises:
        ImageError: If it cannot be written.
    """
    _write(record.model_copy(update={"removed_at": datetime.now(UTC)}))


def check_images(images: Mapping[str, int], node: str, survey: TemplateSurvey) -> Finding:
    """Judge whether runs may be made from some templates of a node.

    Args:
        images: The VM ID of each image.
        node: The node's name.
        survey: What reads the templates.

    Returns:
        The worst verdict, with everything that is wrong.

    Raises:
        ImageError: If the catalog cannot be read.
        ProviderError: If the node cannot be read.
    """
    records = {(record.node, record.vm_id): record for record in list_records()}
    today = datetime.now(UTC).date()
    return merge_findings(
        [
            check_release(
                image, vm_id, records.get((node, vm_id)), survey.find_template(node, vm_id), today
            )
            for image, vm_id in images.items()
        ]
    )


def _get_path(record: ImageRecord) -> Path:
    # Another node holds its own copy of a release, under another VM ID (ADR-0024).
    return images_dir() / f"{record.release}-{record.vm_id}{SUFFIX}"


def _write(record: ImageRecord) -> None:
    text = yaml.safe_dump(
        record.model_dump(mode="json", exclude_defaults=True), sort_keys=False, allow_unicode=True
    )
    path = _get_path(record)
    draft = path.with_suffix(".draft")
    try:
        path.parent.mkdir(mode=PRIVATE_DIR, parents=True, exist_ok=True)
        write_private(draft, text)
        draft.replace(path)  # an interruption never leaves half a record
    except OSError as exc:
        msg = f"cannot write {path}: {exc}"
        raise ImageError(msg) from exc
