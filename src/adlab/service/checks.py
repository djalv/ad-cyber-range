"""How a use case turns a question to an adapter into a check."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.errors import ImageError, ProviderError
from adlab.preflight import Check, Verdict

if TYPE_CHECKING:
    from collections.abc import Callable

    from adlab.preflight.platform import Finding

ACCOUNT_GUIDE = "see docs/guides/proxmox-automation-account.md"
CHANGES_GUIDE = "see docs/guides/command-line.md, When a change of the platform stops"
FILES_GUIDE = "see docs/guides/command-line.md, What stays of a run"
GATEWAY_GUIDE = "see networking/opnsense/README.md"
IMAGES_GUIDE = "run adlab install, which builds, checks and records them"
TOOLS_GUIDE = "see docs/support-matrix.md"
TUNNEL_GUIDE = "see networking/wireguard/README.md"


def ask(name: str, fix: str, question: Callable[[], Finding]) -> Check:
    """Ask something and judge the answer.

    Args:
        name: The check's name.
        fix: Where to start if it does not pass.
        question: Reads the fact and judges it.

    Returns:
        The check; UNKNOWN, which blocks like FAIL, if nobody could tell.
    """
    try:
        verdict, detail = question()
    except (ImageError, ProviderError) as exc:
        verdict, detail = Verdict.UNKNOWN, str(exc)
    return Check(name, verdict, detail, fix="" if verdict is Verdict.PASS else fix)
