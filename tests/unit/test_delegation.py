"""Work in the directory given by a plan, and what AD-06 makes of it."""

import re

import jinja2
import pytest
import yaml

from adlab.engine.identities import ASSESSOR_GROUP, DEPARTMENTS, generate
from adlab.settings import REPO_ROOT, SCENARIOS_DIR

ANSIBLE = REPO_ROOT / "ansible"
LOCKSMITH = SCENARIOS_DIR / "AD-06-locksmith"


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def defaults_of(role):
    return read(ANSIBLE / "roles" / role / "defaults/main.yml")


def tasks_of(role, name):
    return read(ANSIBLE / "roles" / role / "tasks" / f"{name}.yml")


DELEGATION = defaults_of("delegation")
SCENARIO = defaults_of("scenario_ad06")
STAFF = {department.group for department in DEPARTMENTS}
DESK = DELEGATION["delegation_plan"][0]
ROWS = DELEGATION["delegation_plan"] + SCENARIO["scenario_ad06_plan"]

each_row = pytest.mark.parametrize("row", ROWS, ids=lambda row: row["work"])


# ── the plan ────────────────────────────────────────────────────────────────────────────


def test_help_desk_is_given_its_agreed_work_and_nothing_else():
    # The briefing promises it to the client: a new password, its change, and unlocking.
    assert DELEGATION["delegation_plan"] == [DESK]
    assert DESK["rights"] == ["password", "pwdLastSet", "lockoutTime"]
    assert DESK["class"] == "user"
    assert DESK["places"] == "{{ delegation_units }}"


@each_row
def test_row_of_the_plan_can_be_reviewed(row):
    assert set(row) == {"group", "work", "rights", "class", "places", "agreed_with", "until"}
    assert all(row[name] for name in ("work", "agreed_with", "until"))
    assert set(row["rights"]) <= set(DELEGATION["delegation_rights"])
    assert row["class"] in {"", *DELEGATION["delegation_classes"]}


def test_every_right_is_over_one_thing_and_none_is_full_control():
    for right in DELEGATION["delegation_rights"].values():
        assert re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", right["object"])
        assert right["access"] in {"ExtendedRight", "ReadProperty, WriteProperty"}


def test_whoever_looks_after_the_directory_is_out_of_the_units_that_are_delegated():
    # Otherwise a technician could become a colleague, or an administrator.
    accounts = [
        task["microsoft.ad.user"]
        for task in tasks_of("delegation", "accounts")
        if "microsoft.ad.user" in task
    ]

    assert [account["path"] for account in accounts] == ["{{ delegation_ou }}"]
    assert [account["update_password"] for account in accounts] == ["on_create"]
    assert "company" not in DELEGATION["delegation_ou"]


def test_help_desk_has_no_members_but_its_technicians():
    groups = [
        task["microsoft.ad.group"]
        for task in tasks_of("delegation", "accounts")
        if "microsoft.ad.group" in task
    ]
    desk = next(group for group in groups if "set" in group.get("members", {}))

    assert desk["name"] == "{{ delegation_help_desk }}"
    assert "help_desk" in desk["members"]["set"]


# ── the exercise ────────────────────────────────────────────────────────────────────────


def test_every_variant_says_what_it_leaves():
    # A variant that is not there has not said it, and gate G5 would answer UNKNOWN in the lab.
    variants = SCENARIO["scenario_ad06_variants"]

    assert set(read(LOCKSMITH / "family.yaml")["variants"]) == set(variants)
    assert variants["hardened"] == {"gives": {}}


def test_what_only_looks_wrong_gives_nothing():
    (row,) = SCENARIO["scenario_ad06_plan"]
    made = tasks_of("scenario_ad06", "distractors")[0]["microsoft.ad.group"]

    assert row["group"] in STAFF
    assert made["category"] == "distribution"
    assert row["places"] == ["CN={{ scenario_ad06_list }},{{ scenario_ad06_company_dn }}"]


@pytest.mark.parametrize("seed", [1, 73106, 829_140_517_263])
def test_whoever_administered_once_looks_after_nothing_today(seed):
    organization = generate(seed, 30, "procyon.test")
    administration = organization["administration"]
    accounts = [*administration["help_desk"], administration["administrator"]]
    template = jinja2.Environment(autoescape=True).from_string(
        SCENARIO["scenario_ad06_former"].replace("first }}", "map(attribute='sam') | first }}")
    )

    former = template.render(
        scenario_ad06_org=organization, scenario_ad06_second_accounts=accounts
    ).strip()

    assert former in {user["sam"] for user in organization["users"]}
    others = [user for user in organization["users"] if user["department"].startswith("Info")]
    if len(others) > len(accounts):
        assert former not in {account["person"] for account in accounts}


@pytest.mark.parametrize("name", ["gate", "retest"])
def test_gate_and_retest_ask_in_the_same_way(name):
    text = (ANSIBLE / f"playbooks/{name}_ad06.yml").read_text(encoding="utf-8")

    for shared in (
        "scenario_ad06/tasks/rights.yml",
        "file_server/tasks/ways.yml",
        "file_server/tasks/requests.yml",
    ):
        assert f"../roles/{shared}" in text


def test_everybody_who_could_have_a_right_is_asked():
    for who in (SCENARIO["scenario_ad06_people"], SCENARIO["scenario_ad06_pairs"]):
        assert "unique(attribute='department')" in who
        assert "scenario_ad06_desk" in who
        assert "assessor" in who


def test_password_that_is_tried_is_one_that_no_policy_accepts():
    (task,) = tasks_of("scenario_ad06", "rights")
    script = task["ansible.windows.win_powershell"]["script"]

    assert "ConvertTo-SecureString 'a'" in script
    # Windows would take it for these two, or give them another.
    assert "-ne 'krbtgt'" in script
    assert "-band 0x20" in script


def test_account_made_to_try_the_work_is_deleted_whatever_happens():
    (task,) = tasks_of("scenario_ad06", "work")
    script = task["ansible.windows.win_powershell"]["script"]
    made, deleted = script.index("New-ADUser $name -Sam"), script.rindex("Remove-ADUser")

    assert made < script.index("finally") < deleted


def test_briefing_and_plan_name_the_same_group():
    briefing = (LOCKSMITH / "briefing.md").read_text(encoding="utf-8")

    assert f"`{DELEGATION['delegation_help_desk']}`" in briefing
    assert DELEGATION["delegation_help_desk"] not in {*STAFF, ASSESSOR_GROUP}
