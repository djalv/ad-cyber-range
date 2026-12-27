"""Application service: use cases composed with the repository defaults."""

import pytest
import yaml

from adlab import service
from adlab.models import TrainingLevel
from adlab.preflight import Verdict


def test_list_families_filters_by_level():
    families = service.list_families(TrainingLevel.advanced)

    assert {family.level for family in families} == {TrainingLevel.advanced}


def find(scenario):
    return next(family for family in service.list_families() if family.id == scenario)


@pytest.mark.usefixtures("lab")
def test_family_that_fits_the_installation_says_so():
    assert service.check_fit(find("AD-01")) == service.Fit(fits=True)


def test_family_that_does_not_fit_says_what_is_missing(lab, tmp_path, valid_installation):
    assert lab.calls == []
    valid_installation["resources"]["nodes"][0]["ram_gb"] = 8
    (tmp_path / "installation.yaml").write_text(yaml.safe_dump(valid_installation))

    fit = service.check_fit(find("AD-01"))

    assert fit.fits is False
    assert "MiB short" in fit.note


@pytest.mark.usefixtures("lab")
def test_nobody_can_tell_whether_a_planned_family_fits():
    assert service.check_fit(find("AD-02")) == service.Fit(None, "not built yet")


def test_nobody_can_tell_what_fits_without_an_installation_file(tmp_path, monkeypatch):
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(tmp_path / "absent.yaml"))

    fit = service.check_fit(find("AD-01"))

    assert fit.fits is None
    assert "absent.yaml" in fit.note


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
