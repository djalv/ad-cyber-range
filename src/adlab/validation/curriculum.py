"""The rules of gates G4 and G5: the scenario works, and it is the one the student is told about.

What makes a family's exercise work is known only to the family, whose own playbook checks it. The
rules about its public documents are the same for every family.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import yaml
from pydantic import BaseModel, ValidationError

from adlab.preflight import Verdict
from adlab.validation.gates import Gate, GateResult, conclude

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from adlab.engine.compiler import CompiledRun
    from adlab.engine.ports import ScenarioAnswers

BRIEFING_FILE = "briefing.md"
CONTRACT_FILE = "engagement.yaml"
QUESTIONS = range(2, 5)  # ADR-0021
VERDICTS = {True: Verdict.PASS, False: Verdict.FAIL, None: Verdict.UNKNOWN}
SECRET_SHAPES = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY"
    r"|\$krb5"
    r"|\b[0-9a-f]{32,}\b"
    r"|\bpassword\b[\"']?\s*(?:is\s*)?[:=]\s*\S",
    re.IGNORECASE,
)


class _Targets(BaseModel):
    networks: frozenset[str]
    hosts: frozenset[str]


class _Scope(BaseModel):
    in_scope: _Targets


class _Contract(BaseModel):
    """What the gate reads from ``engagement.yaml``."""

    family: str
    questions: tuple[object, ...]
    scope: _Scope


def check_scenario(answers: ScenarioAnswers) -> tuple[GateResult, ...]:
    """Judge what the family's own checks concluded, for gates G4 and G5.

    Args:
        answers: The conclusions.

    Returns:
        One result per check; a gate without any is UNKNOWN.
    """
    results = []
    for gate, checks in ((Gate.G4, answers.services), (Gate.G5, answers.curriculum)):
        if not checks:
            results.append(conclude(gate, "scenario", "", unknowns=["the family checked nothing"]))
        for name, answer in checks.items():
            verdict = VERDICTS[answer.passed]
            results.append(
                GateResult(gate=gate, id=name, verdict=verdict, evidence=answer.evidence)
            )
    return tuple(results)


def check_documents(
    run: CompiledRun, documents: Mapping[str, str], holds_secret: Callable[[str], bool]
) -> tuple[GateResult, ...]:
    """Judge the family's public documents, for gate G5.

    Args:
        run: The compiled run.
        documents: The text of the briefing and of the contract, by file name.
        holds_secret: Whether a text holds a secret of this run.

    Returns:
        One result per check.
    """
    leaks = [
        f"{name}, line {number}, looks like it holds a secret"
        for name, text in documents.items()
        for number, line in enumerate(text.splitlines(), start=1)
        if holds_secret(line) or SECRET_SHAPES.search(line)
    ]
    names = " and ".join(documents)
    problems = _find_contract_problems(run, documents[CONTRACT_FILE])
    return (
        conclude(Gate.G5, "sanitized", f"no secret in {names}", leaks),
        conclude(Gate.G5, "contract", "its scope is the run's machines and networks", problems),
    )


def _find_contract_problems(run: CompiledRun, text: str) -> list[str]:
    try:
        contract = _Contract.model_validate(yaml.safe_load(text))
    except (yaml.YAMLError, ValidationError):
        return [f"{CONTRACT_FILE} is not a contract"]
    problems = []
    if contract.family != run.scenario:
        problems.append(f"it is about {contract.family}, not {run.scenario}")
    asked = len(contract.questions)
    if asked not in QUESTIONS:
        limits = f"{QUESTIONS[0]} to {QUESTIONS[-1]}"
        problems.append(f"it asks {asked} question{'s' if asked != 1 else ''}, not {limits}")
    scope = contract.scope.in_scope
    pairs = (
        (scope.hosts, {vm.name for vm in run.vms}),
        (scope.networks, {vm.segment.value for vm in run.vms}),
    )
    for promised, present in pairs:
        problems += [f"{name} is in scope and not in the run" for name in promised - present]
        problems += [f"{name} is in the run and not in scope" for name in present - promised]
    return sorted(problems)
