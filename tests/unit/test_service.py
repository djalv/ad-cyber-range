"""Application service: use cases composed with the repository defaults."""

from adlab import service
from adlab.models import TrainingLevel
from adlab.preflight import Verdict


def test_list_families_filters_by_level():
    families = service.list_families(TrainingLevel.advanced)

    assert {family.level for family in families} == {TrainingLevel.advanced}


def test_check_environment_passes_on_a_healthy_checkout():
    checks = service.check_environment()

    assert service.environment_ready(checks)
    assert checks[-1].detail == "32 families"


def test_check_environment_reports_a_broken_catalog(tmp_path):
    checks = service.check_environment(tmp_path / "absent.yaml")

    assert checks[-1].verdict is Verdict.FAIL
    assert not service.environment_ready(checks)


def test_missing_python_module_fails_its_check(monkeypatch):
    monkeypatch.setattr("adlab.service.environment.find_spec", lambda _name: None)

    checks = service.check_environment()

    module_checks = [check for check in checks if check.name.startswith("python module")]
    assert module_checks
    assert all(check.verdict is Verdict.FAIL for check in module_checks)


def test_validate_manifests_defaults_to_repository_scenarios():
    results = service.validate_manifests()

    assert results
    assert all(result.ok for result in results)
