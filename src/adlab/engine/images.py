"""What to do about each template an installation declares, and how a release is recorded.

Pure rules (ADR-0041): the service reads the host and the catalog, and does only what an approved
plan says.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING

from adlab.engine.installer import Action, Change, Item, Kind
from adlab.errors import ImageError
from adlab.models.image import ImageRecord, Source, name_release
from adlab.models.installation import TEMPLATE_ID_BLOCK
from adlab.preflight import Verdict
from adlab.preflight.images import check_release, compute_fingerprint, find_leftovers

if TYPE_CHECKING:
    from collections.abc import Mapping

    from adlab.models.image import ImageDefinition

BASE_LIFETIME = timedelta(days=7)  # a release is tried again without an hour of Windows Update
# Windows was activated while the base was being built, which may have begun the day before.
EVALUATION_MARGIN = timedelta(days=1)
BUILD_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


@dataclass(frozen=True)
class DeclaredImage:
    """A template the installation file declares, and everything known about it.

    Attributes:
        record: What the catalog says of it; ``None`` if nothing.
        template: The settings of the VM under its id; ``None`` if there is none.
        base: The settings of the VM under its base's id; ``None`` if there is none.
    """

    image: str
    vm_id: int
    definition: ImageDefinition
    record: ImageRecord | None
    template: Mapping[str, str] | None
    base: Mapping[str, str] | None

    @property
    def release(self) -> str:
        """The release it stands for, e.g. ``win11-ent-r002``."""
        return name_release(self.image, self.vm_id)

    @property
    def revision(self) -> str:
        """Its revision, as Packer and the probe's script take it, e.g. ``r002``."""
        return self.release.rpartition("-")[2]


def plan_image(declared: DeclaredImage, now: datetime) -> Change | None:
    """Decide what a declared template needs.

    Args:
        declared: The template.
        now: The time.

    Returns:
        The change; ``None`` if a run can be made from it already. What only the operator can do is
        by hand, so that nothing else in the plan waits for it.
    """
    problem = _find_problem(declared, now)
    if problem:
        return _by_hand(declared, problem)
    if declared.record is not None:
        return None
    if declared.template is not None:
        return Change(Action.ADOPT, _make_item(declared, {}), _make_item(declared, {}))
    if declared.definition.script:
        command = f"REVISION={declared.revision} VMID={declared.vm_id} {declared.definition.script}"
        return _by_hand(declared, f"run as root on the node: {command}")
    values = {
        "base": _describe_base(declared, now),
        "media": ", ".join(medium.name for medium in declared.definition.media),
    }
    terms = declared.definition.license
    if terms is not None:
        values["license"] = f"{terms.name} ({terms.page})"
    return Change(Action.CREATE, _make_item(declared, values), None)


def leave_by_hand(change: Change, reason: str) -> Change:
    """Turn a build that cannot start yet into something for the operator to do.

    Args:
        change: The build.
        reason: What is in its way, and what to do about it.

    Returns:
        The change, by hand.
    """
    values = {"vm": change.wanted.values["vm"], "to do": reason}
    return Change(Action.BY_HAND, replace(change.wanted, values=values), change.found)


def describe_next_revision(declared: DeclaredImage) -> str:
    """Say how the next revision of an image is made.

    Args:
        declared: The template it follows.

    Returns:
        What the operator does.
    """
    following = declared.vm_id + 1
    if following % TEMPLATE_ID_BLOCK == 0:
        return "no VM ID is left for another revision of it (docs/network-plan.md)"
    return f"declare {following} in the installation file, and adlab install builds it"


def needs_new_base(base: Mapping[str, str] | None, now: datetime) -> bool:
    """Tell whether a release needs its base built first.

    Args:
        base: The base's settings; ``None`` if there is no such VM.
        now: The time.

    Returns:
        Whether there is none, its build stopped half-way, or it misses the last days' updates.
    """
    built = find_build_time(base or {})
    is_whole = base is not None and base.get("template") == "1"
    return not is_whole or built is None or now - built > BASE_LIFETIME


def find_build_time(settings: Mapping[str, str]) -> datetime | None:
    """Find when a template was built, which its description says.

    Args:
        settings: The template's settings.

    Returns:
        The time; ``None`` if the description has none.
    """
    match = BUILD_TIME.search(settings.get("description", ""))
    try:
        return datetime.fromisoformat(match[0]).astimezone(UTC) if match else None
    except ValueError:
        return None


def build_record(declared: DeclaredImage, node: str, storage: str) -> ImageRecord:
    """Make the record of a template that was just built or adopted.

    Args:
        declared: The template, with its settings as they are now.
        node: The node it is on.
        storage: The storage of its disks.

    Returns:
        The record.

    Raises:
        ImageError: If something of the build is still in it, or it does not say its age.
    """
    name = f"{declared.release} ({declared.vm_id})"
    settings = declared.template or {}
    leftovers = find_leftovers(settings)
    if leftovers:
        msg = f"{name} cannot be released, the build left something in it: {', '.join(leftovers)}"
        raise ImageError(msg)
    built = find_build_time(settings)
    if built is None:
        msg = f"{name} does not say when it was built"
        raise ImageError(msg)
    return ImageRecord(
        release=declared.release,
        node=node,
        vm_id=declared.vm_id,
        storage=storage,
        built_at=built,
        base_built_at=find_build_time(declared.base or {}),
        evaluation_end=_find_evaluation_end(declared),
        fingerprint=compute_fingerprint(settings),
        sources=tuple(
            Source(name=medium.name, digest=medium.digest) for medium in declared.definition.media
        ),
    )


def _find_problem(declared: DeclaredImage, now: datetime) -> str:
    """Say what is in the way of a template and what the operator can do; nothing if all is well."""
    first = declared.definition.base_vm_id + 1
    last = declared.definition.base_vm_id + TEMPLATE_ID_BLOCK - 1
    if not first <= declared.vm_id <= last:
        return f"declare a VM ID from {first} to {last} in the installation file"
    following = describe_next_revision(declared)
    record, template, base = declared.record, declared.template, declared.base
    if record is not None:
        finding = check_release(
            declared.image, declared.vm_id, record, template, now.astimezone(UTC).date()
        )
        return f"{finding.detail}; {following}" if finding.verdict is Verdict.FAIL else ""
    if template is not None:
        return _find_adoption_problem(declared, template)
    name = f"tpl-{declared.image}-base"
    if base is not None and base.get("name") != name:
        base_id = declared.definition.base_vm_id
        return f"VM {base_id} is {base.get('name')}, not {name}: move it to another id"
    return ""


def _find_adoption_problem(declared: DeclaredImage, template: Mapping[str, str]) -> str:
    vm_id, release = declared.vm_id, declared.release
    following = describe_next_revision(declared)
    if template.get("name") != f"tpl-{release}":
        return f"VM {vm_id} is {template.get('name')}, not tpl-{release}; {following}"
    if template.get("template") != "1":
        return (
            f"VM {vm_id} is not a template, so its build stopped half-way: destroy it on the node, "
            "and adlab install builds it again"
        )
    # The installer moves the network card itself, after a build and here.
    if leftovers := [item for item in find_leftovers(template) if not item.startswith("net")]:
        return f"{release} may not be released with {', '.join(leftovers)}; {following}"
    if find_build_time(template) is None:
        return f"nobody can tell when {release} was built; {following}"
    if declared.definition.evaluation_days and _find_evaluation_end(declared) is None:
        return f"nobody can tell when its evaluation ends; {following}"
    return ""


def _find_evaluation_end(declared: DeclaredImage) -> date | None:
    days = declared.definition.evaluation_days
    base = find_build_time(declared.base or {})
    built = find_build_time(declared.template or {})
    if days is None or base is None or built is None or base > built:
        return None
    return (base - EVALUATION_MARGIN).date() + timedelta(days=days)


def _describe_base(declared: DeclaredImage, now: datetime) -> str:
    base_id, built = declared.definition.base_vm_id, find_build_time(declared.base or {})
    if declared.base is None:
        return f"{base_id}, built first"
    if built and not needs_new_base(declared.base, now):
        return f"{base_id}, the one built on {built.date()}"
    reason = f"the last one is from {built.date()}" if built else "the last one has no date"
    return f"{base_id}, built again: {reason}"


def _by_hand(declared: DeclaredImage, reason: str) -> Change:
    return Change(Action.BY_HAND, _make_item(declared, {"to do": reason}), None)


def _make_item(declared: DeclaredImage, values: Mapping[str, str]) -> Item:
    return Item(Kind.IMAGE, declared.release, {"vm": str(declared.vm_id), **values})
