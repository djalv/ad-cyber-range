"""Which template a run may be made from: one the catalog knows, unaltered and not expired.

Pure rules over a release's record and its template's settings, as Proxmox gives them.
"""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from typing import TYPE_CHECKING

from adlab.models.image import name_release
from adlab.preflight import Verdict
from adlab.preflight.platform import Finding
from adlab.validation.gates import LAB_BRIDGE

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from datetime import date

    from adlab.models.image import ImageRecord

EXPIRY_NOTICE = timedelta(days=21)
PROXMOX_DIGEST = "digest"  # of the file as it is written, so it says nothing the settings do not
# What gives a clone an account or a secret. Terraform sets them on each clone, never on a template.
PERSONAL_SETTINGS = ("cipassword", "ciuser", "sshkeys", "cicustom")
SEVERITY = (Verdict.PASS, Verdict.WARN, Verdict.UNKNOWN, Verdict.FAIL)


def compute_fingerprint(settings: Mapping[str, str]) -> str:
    """Compute what identifies a template: any later change of its settings changes this too.

    The disks' content is not in it. Their names are, and Proxmox gives every new VM another
    generation id; the storage keeps a template's disks read-only.

    Args:
        settings: The template's settings.

    Returns:
        A SHA-256 in hexadecimal.
    """
    own = {name: value for name, value in settings.items() if name != PROXMOX_DIGEST}
    return hashlib.sha256(json.dumps(own, sort_keys=True).encode()).hexdigest()


def find_leftovers(settings: Mapping[str, str]) -> tuple[str, ...]:
    """Find what a build left in a template's settings that no clone may start with.

    Args:
        settings: The template's settings.

    Returns:
        What is wrong, never quoting a value; nothing if the template may be released.
    """
    problems = [] if settings.get("template") == "1" else ["it is not a template"]
    for name, value in sorted(settings.items()):
        options = value.split(",")
        if "media=cdrom" in options and not options[0].endswith("-cloudinit"):
            problems.append(f"a CD in {name}")
        if name in PERSONAL_SETTINGS:
            problems.append(f"a value for {name}")
        if name.startswith("net") and name[3:].isdigit():
            if f"bridge={LAB_BRIDGE}" not in options:
                problems.append(f"{name} outside {LAB_BRIDGE}")
            elif "link_down=1" not in options:
                problems.append(f"{name} with its link up")
    return tuple(problems)


def check_release(
    image: str,
    vm_id: int,
    record: ImageRecord | None,
    settings: Mapping[str, str] | None,
    today: date,
) -> Finding:
    """Judge a template that the installation file declares.

    Args:
        image: The image it should hold.
        vm_id: Its VM ID.
        record: What the catalog says of it; ``None`` if nothing.
        settings: Its settings; ``None`` if there is no such VM.
        today: The day to judge its evaluation by.

    Returns:
        The verdict: FAIL means that no run may be made from it.
    """
    name = f"{name_release(image, vm_id)} ({vm_id})"
    problem = _find_problem(record, settings, today)
    if problem or record is None:
        return Finding(Verdict.FAIL, f"{name} {problem}")
    if record.evaluation_end is None:
        return Finding(Verdict.PASS, name)
    left = record.evaluation_end - today
    if left > EXPIRY_NOTICE:
        return Finding(Verdict.PASS, f"{name}, evaluation until {record.evaluation_end}")
    days = "1 day" if left.days == 1 else f"{left.days} days"
    detail = f"{name}: its evaluation ends on {record.evaluation_end}, in {days}"
    return Finding(Verdict.WARN, detail)


def merge_findings(findings: Sequence[Finding]) -> Finding:
    """Make one finding of several.

    Args:
        findings: One for each template.

    Returns:
        The worst verdict, with everything that is wrong; every detail if nothing is.
    """
    ranked = sorted(findings, key=lambda finding: SEVERITY.index(finding.verdict), reverse=True)
    worst = ranked[0].verdict
    if worst is Verdict.PASS:
        return Finding(worst, ", ".join(finding.detail for finding in findings))
    return Finding(worst, "; ".join(_list_wrong(ranked)))


def _list_wrong(findings: Iterable[Finding]) -> list[str]:
    return [finding.detail for finding in findings if finding.verdict is not Verdict.PASS]


def _find_problem(
    record: ImageRecord | None, settings: Mapping[str, str] | None, today: date
) -> str:
    if record is None:
        return "is not in the image catalog: adlab install checks and records it"
    if record.removed_at is not None:
        return f"was removed on {record.removed_at.date()}"
    if settings is None:
        return f"is missing from {record.node}"
    if compute_fingerprint(settings) != record.fingerprint:
        return "was altered after it was recorded"
    if record.evaluation_end is not None and record.evaluation_end <= today:
        return f"cannot be used: its evaluation ended on {record.evaluation_end}"
    return ""
