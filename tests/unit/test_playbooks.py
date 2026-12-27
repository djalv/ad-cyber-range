"""The playbooks the engine runs, against the families that name them."""

import pytest
import yaml

from adlab.settings import REPO_ROOT, SCENARIOS_DIR

PLAYBOOKS = REPO_ROOT / "ansible" / "playbooks"
FAMILIES = sorted(SCENARIOS_DIR.glob("AD-*/family.yaml"))

pytestmark = pytest.mark.parametrize("family", FAMILIES, ids=lambda path: path.parent.name)


def phases_of(family):
    return yaml.safe_load(family.read_text(encoding="utf-8"))["phases"]


def test_every_phase_has_a_playbook_that_applies_its_role(family):
    for phase in phases_of(family):
        plays = yaml.safe_load((PLAYBOOKS / f"{phase}.yml").read_text(encoding="utf-8"))
        assert [role["role"] for play in plays for role in play["roles"]] == [phase]


def test_family_starts_with_the_shared_baseline_in_order(family):
    # A member needs the domain before it can use a service account of the domain.
    site = yaml.safe_load((PLAYBOOKS / "site.yml").read_text(encoding="utf-8"))
    baseline = [play["ansible.builtin.import_playbook"].removesuffix(".yml") for play in site]

    assert phases_of(family)[: len(baseline)] == baseline
