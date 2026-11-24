"""Validate scenario manifests against the JSON Schema and Pydantic invariants.

Usage::

    python -m adlab.validation.manifest_check scenarios/
    python -m adlab.validation.manifest_check scenarios/AD-01-cerberus/manifest.yaml

Exit code is non-zero if any manifest fails. This is what CI and pre-commit run.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from adlab.models import ScenarioManifest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMA_PATH = REPO_ROOT / "schemas" / "scenario.schema.json"


@dataclass
class Result:
    path: Path
    ok: bool
    errors: list[str] = field(default_factory=list)


def _load_schema() -> Draft202012Validator:
    with SCHEMA_PATH.open(encoding="utf-8") as fh:
        schema = json.load(fh)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def find_manifests(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    # Only *manifest* files, so briefings/templates with other YAML aren't force-validated.
    return sorted(
        p
        for p in target.rglob("*.y*ml")
        if p.name in {"manifest.yaml", "manifest.yml"} and "_template" not in p.parts
    )


def validate_file(path: Path, validator: Draft202012Validator) -> Result:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        return Result(path, False, [f"YAML parse error: {exc}"])
    if not isinstance(data, dict):
        return Result(path, False, ["top-level document must be a mapping"])

    errors: list[str] = []
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        loc = "/".join(str(p) for p in err.path) or "<root>"
        errors.append(f"schema[{loc}]: {err.message}")

    # Pydantic adds cross-field invariants (egress=deny, domains>=forests, synthetic_only, …).
    try:
        ScenarioManifest.model_validate(data)
    except ValidationError as exc:
        for e in exc.errors():
            loc = ".".join(str(p) for p in e["loc"]) or "<root>"
            errors.append(f"model[{loc}]: {e['msg']}")

    return Result(path, not errors, errors)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    targets = [Path(a) for a in argv] or [REPO_ROOT / "scenarios"]
    validator = _load_schema()

    manifests: list[Path] = []
    for t in targets:
        manifests.extend(find_manifests(t))

    if not manifests:
        print("no manifests found", file=sys.stderr)
        return 0

    failed = 0
    for path in manifests:
        res = validate_file(path, validator)
        rel = path.relative_to(REPO_ROOT) if REPO_ROOT in path.parents else path
        if res.ok:
            print(f"  ok   {rel}")
        else:
            failed += 1
            print(f"  FAIL {rel}")
            for e in res.errors:
                print(f"         - {e}")

    total = len(manifests)
    print(f"\n{total - failed}/{total} manifests valid")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
