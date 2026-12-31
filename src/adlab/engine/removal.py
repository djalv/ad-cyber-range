"""What of an installation may be removed from its provider: only what is provably its own.

Pure rules (ADR-0043). An account or a pool is the installation's if it carries its mark. A template
is, if the image catalog recorded it and it is still the same one. Whatever else the installation
uses stays, and the operator is told why.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.images import find_build_time
from adlab.engine.installer import Action, Change, Comparison, Item, Kind, get_owner
from adlab.preflight.images import compute_fingerprint

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from adlab.models.image import ImageRecord

# A user goes after its tokens, whose secrets Proxmox deletes only with them; the pool goes last.
REMOVAL_ORDER = (Kind.TOKEN, Kind.USER, Kind.POOL)


def compare_removal(
    wanted: Iterable[Item], found: Sequence[Item], installation_id: str, guests: Collection[str]
) -> Comparison:
    """Find what of an installation goes, and what of the things it uses stays.

    Args:
        wanted: What an installation needs on a host.
        found: What exists, whoever it belongs to.
        installation_id: The installation.
        guests: What stays in its pool, which Proxmox only deletes empty.

    Returns:
        The removals, in order, and a note for each thing that stays. The permissions of an account
        go with it.
    """
    used = {(item.kind, item.name) for item in wanted if item.kind is not Kind.GRANT}
    removed, notes = [], []
    for item in found:
        is_ours = item.kind in REMOVAL_ORDER and get_owner(item) == installation_id
        if not is_ours and (item.kind, item.name) not in used:
            continue
        reason = _explain_staying(item, found, installation_id, guests)
        if reason:
            notes.append(f"{item.kind} {item.name} stays: {reason}")
        else:
            removed.append(Change(Action.REMOVE, item, item))
    removed.sort(key=lambda change: REMOVAL_ORDER.index(change.wanted.kind))
    return Comparison(tuple(removed), (), tuple(notes))


def compare_templates(
    records: Sequence[ImageRecord],
    base_ids: Mapping[str, int],
    templates: Mapping[int, Mapping[str, str]],
) -> Comparison:
    """Find which templates of a node the installation made.

    Args:
        records: The image catalog's records for that node, the removed releases included.
        base_ids: The VM ID of each image's base.
        templates: The settings of the VMs that exist under those ids.

    Returns:
        The removals, the releases before the bases, and a note for each template that stays.
    """
    removed, notes = [], []
    for record in records:
        settings = templates.get(record.vm_id)
        if settings is None or record.removed_at is not None:
            continue
        if compute_fingerprint(settings) == record.fingerprint:
            removed.append(_remove(record.release, record.vm_id))
        else:
            notes.append(
                f"image {record.release} ({record.vm_id}) stays: "
                "it was altered after it was recorded"
            )
    for image, vm_id in base_ids.items():
        settings = templates.get(vm_id)
        if settings is None:
            continue
        times = {record.base_built_at for record in records if record.image == image}
        is_ours = settings.get("name") == f"tpl-{image}-base" and settings.get("template") == "1"
        if is_ours and find_build_time(settings) in times - {None}:
            removed.append(_remove(f"{image}-base", vm_id))
        else:
            notes.append(f"VM {vm_id} stays: no recorded release was made from it")
    return Comparison(tuple(removed), (), tuple(notes))


def _remove(name: str, vm_id: int) -> Change:
    item = Item(Kind.IMAGE, name, {"vm": str(vm_id)})
    return Change(Action.REMOVE, item, item)


def _explain_staying(
    item: Item, found: Iterable[Item], installation_id: str, guests: Collection[str]
) -> str:
    owner = get_owner(item)
    if not owner:
        return "nothing on it says whose it is"
    if owner != installation_id:
        return f"it belongs to the installation {owner}"
    if item.kind is Kind.POOL and guests:
        return f"it holds {', '.join(guests)}"
    others = [
        token.name
        for token in found
        if item.kind is Kind.USER
        and token.kind is Kind.TOKEN
        and token.name.startswith(f"{item.name}!")
        and get_owner(token) != installation_id
    ]
    return f"its token {', '.join(others)} is not the installation's" if others else ""
