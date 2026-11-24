"""Tests for the manifest validator (what CI/pre-commit run)."""

from pathlib import Path

from adlab.validation.manifest_check import (
    REPO_ROOT,
    _load_schema,
    find_manifests,
    main,
    validate_file,
)


def test_shipped_manifests_are_valid():
    """Every committed scenario manifest must validate — this guards the repo itself."""
    assert main([str(REPO_ROOT / "scenarios")]) == 0


def test_template_is_excluded_from_discovery():
    found = find_manifests(REPO_ROOT / "scenarios")
    assert all("_template" not in p.parts for p in found)
    assert any(p.parent.name == "AD-01-cerberus" for p in found)


def test_bad_manifest_fails(tmp_path: Path):
    bad = tmp_path / "manifest.yaml"
    bad.write_text(
        "schema_version: 1\nscenario: AD-99\nrevision: 1\nmode: blind\nseed: 1\n"
        "topology: {forests: 1, domains: 1, vm_budget: 3}\n"
        "identity: {user_count: 10}\n"
        "policy: {network_profile: x, egress: allow}\n"
        "assessment: {profile: y}\n",
        encoding="utf-8",
    )
    res = validate_file(bad, _load_schema())
    assert not res.ok
    assert any("scenario" in e for e in res.errors)
