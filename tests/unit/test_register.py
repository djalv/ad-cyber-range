"""The codes of checks, gates and errors: each has one entry, and none is without a way out."""

import re
from pathlib import Path

import pytest

from adlab import errors
from adlab.errors import AdlabError
from adlab.models import Diagnostic, Verdict
from adlab.preflight.register import REGISTER
from adlab.settings import REPO_ROOT
from adlab.validation.gates import Gate

SOURCES = [  # the register itself does not count as a use
    path.read_text(encoding="utf-8")
    for path in Path(REPO_ROOT / "src").rglob("*.py")
    if path.name != "register.py"
]


def list_errors(base=AdlabError):
    return [base, *(error for child in base.__subclasses__() for error in list_errors(child))]


def test_every_error_of_the_shared_kernel_has_a_code_of_its_own():
    kinds = [kind for kind in vars(errors).values() if isinstance(kind, type)]
    codes = [vars(kind).get("code") for kind in kinds]

    assert None not in codes
    assert len(set(codes)) == len(kinds)


def test_register_has_every_code_that_is_used_and_no_other():
    checks = {
        code
        for text in SOURCES
        for code in re.findall(r'(?:ask|conclude)\(\s*"(check\.[^"]+)"', text)
    }
    stops = {code for text in SOURCES for code in re.findall(r'"(error\.[a-z-]+)"', text)}
    gates = {f"gate.{gate.value.lower()}" for gate in Gate}

    assert {error.code for error in list_errors()} <= stops
    assert set(REGISTER) == checks | stops | gates


@pytest.mark.parametrize("code", REGISTER)
def test_entry_makes_a_valid_diagnostic_and_points_to_something_that_exists(code):
    entry = REGISTER[code]

    Diagnostic(
        code=code,
        verdict=Verdict.FAIL,
        blocks_release=True,
        evidence="",
        impact=entry.impact,
        remedies=entry.remedies,
    )

    assert entry.remedies
    assert entry.impact.endswith(".")
    for remedy in entry.remedies:
        path, _, heading = remedy.guide.partition(", ")
        if path:
            text = (REPO_ROOT / path).read_text(encoding="utf-8")
            assert f"## {heading}" in text
