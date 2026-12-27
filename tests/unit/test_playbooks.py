"""The playbooks the engine runs, against the families that name them."""

import re

import pytest
import yaml

from adlab.engine.naming import COMPANY_WORDS
from adlab.service.gates import name_gate_playbook
from adlab.settings import REPO_ROOT, SCENARIOS_DIR

PLAYBOOKS = REPO_ROOT / "ansible" / "playbooks"
ROLES = REPO_ROOT / "ansible" / "roles"
REUSABLE_ROLE_FILES = sorted(
    path
    for path in ROLES.rglob("*.yml")
    if not path.relative_to(ROLES).parts[0].startswith("scenario_")
)
FAMILIES = sorted(SCENARIOS_DIR.glob("AD-*/family.yaml"))

each_family = pytest.mark.parametrize("family", FAMILIES, ids=lambda path: path.parent.name)


def phases_of(family):
    return yaml.safe_load(family.read_text(encoding="utf-8"))["phases"]


def baseline():
    site = yaml.safe_load((PLAYBOOKS / "site.yml").read_text(encoding="utf-8"))
    return [play["ansible.builtin.import_playbook"].removesuffix(".yml") for play in site]


@each_family
def test_every_phase_has_a_playbook_that_applies_its_role(family):
    for phase in phases_of(family):
        plays = yaml.safe_load((PLAYBOOKS / f"{phase}.yml").read_text(encoding="utf-8"))
        assert [role["role"] for play in plays for role in play["roles"]] == [phase]


@each_family
def test_family_has_its_own_gate_playbook_and_it_applies_no_role(family):
    if phases_of(family) == baseline():
        pytest.skip("its lab is not written yet, and the engine refuses to deploy it")
    scenario = yaml.safe_load(family.read_text(encoding="utf-8"))["family"]
    path = PLAYBOOKS / f"{name_gate_playbook(scenario)}.yml"

    plays = yaml.safe_load(path.read_text(encoding="utf-8"))

    assert [play["name"] for play in plays if "roles" in play] == []
    assert "gate-scenario.json" in str(plays[-1])


@each_family
def test_every_variant_a_run_may_select_is_written(family):
    # A missing one would only show in the last phase, half an hour into the deployment.
    definition = yaml.safe_load(family.read_text(encoding="utf-8"))
    tasks = ROLES / f"scenario_{definition['family'].lower().replace('-', '')}" / "tasks"

    assert [name for name in definition["variants"] if not (tasks / f"{name}.yml").exists()] == []


@each_family
def test_family_starts_with_the_shared_baseline_in_order(family):
    # A member needs the domain before it can use a service account of the domain.
    assert phases_of(family)[: len(baseline())] == baseline()


@pytest.mark.parametrize("path", REUSABLE_ROLE_FILES, ids=lambda path: str(path.relative_to(ROLES)))
def test_role_names_no_directory_path_of_one_seed(path):
    # The run's domain and its company's OU change with the seed; AD-01's own gives Polaris.
    settings = str(yaml.safe_load(path.read_text(encoding="utf-8")))
    names = "|".join(COMPANY_WORDS)

    assert re.findall(rf"(?:OU|DC)=(?:{names})|(?:{names})\.test", settings, re.IGNORECASE) == []
