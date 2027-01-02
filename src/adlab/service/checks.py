"""How a use case turns a question to an adapter into a check."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.errors import ImageError, ProviderError
from adlab.preflight import Check, Verdict
from adlab.preflight.register import REGISTER

if TYPE_CHECKING:
    from collections.abc import Callable

    from adlab.preflight.platform import Finding


def ask(code: str, question: Callable[[], Finding], subject: str = "") -> Check:
    """Ask something and judge the answer.

    Args:
        code: What it is about, in the register.
        question: Reads the fact and judges it.
        subject: Which one, if there are several.

    Returns:
        The check; UNKNOWN, which blocks like FAIL, if nobody could tell.
    """
    try:
        verdict, detail = question()
    except (ImageError, ProviderError) as exc:
        verdict, detail = Verdict.UNKNOWN, str(exc)
    return conclude(code, verdict, detail, subject)


def conclude(code: str, verdict: Verdict, detail: str, subject: str = "") -> Check:
    """Make a check of what is already known.

    Args:
        code: What it is about, in the register.
        verdict: The outcome.
        detail: Why, without a secret.
        subject: Which one, if there are several.

    Returns:
        The check, with where to start if it did not pass.
    """
    entry = REGISTER[code]
    name = f"{entry.title} of {subject}" if subject else entry.title
    fix = "" if verdict is Verdict.PASS else entry.advice
    return Check(name, verdict, detail, fix=fix, code=code, subject=subject)
