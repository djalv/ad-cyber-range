"""The accounts beside the staff's, the rules that protect them, and what AD-05 makes of both."""

import re
from datetime import UTC, date, datetime

import jinja2
import pytest
import yaml

from adlab.engine.identities import DEPARTMENTS, generate
from adlab.service.identities import PROGRAM_PASSWORD_LENGTH
from adlab.service.run_secrets import PASSWORD_LENGTH
from adlab.settings import REPO_ROOT, SCENARIOS_DIR
from tests.fakes import SEED

ANSIBLE = REPO_ROOT / "ansible"
SENTINEL = SCENARIOS_DIR / "AD-05-sentinel"


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def defaults_of(role):
    return read(ANSIBLE / "roles" / role / "defaults/main.yml")


LIFECYCLE = defaults_of("account_lifecycle")
RULES = LIFECYCLE["account_lifecycle_rules"]
VARIANTS = defaults_of("scenario_ad05")["scenario_ad05_variants"]
ACCOUNT_TASKS = read(ANSIBLE / "roles/account_lifecycle/tasks/accounts.yml")


def templates():
    """Return Jinja with the one filter of Ansible that the roster needs."""
    environment = jinja2.Environment(trim_blocks=True, autoescape=True)
    environment.filters["to_datetime"] = datetime.strptime
    return environment


def render_roster(organization):
    path = ANSIBLE / "roles/app_iis/templates/roster_server.html.j2"
    return (
        templates()
        .from_string(path.read_text(encoding="utf-8"))
        .render(
            app_iis_org=organization,
            app_iis_season_end="2027-09-30",
            inventory_hostname="app01",
        )
    )


def render_date(text, day):
    moment = datetime(day.year, day.month, day.day, tzinfo=UTC)
    return templates().from_string(text).render(now=lambda **_: moment)


def find_task(words):
    return next(task for task in ACCOUNT_TASKS if words in task["name"])


# ── the rules ───────────────────────────────────────────────────────────────────────────


def test_passwords_that_the_engine_draws_obey_the_rules_they_are_under():
    longest = LIFECYCLE["account_lifecycle_program_length"]

    assert RULES["MinimumPasswordLength"] <= PASSWORD_LENGTH
    assert RULES["MinimumPasswordLength"] < longest <= PROGRAM_PASSWORD_LENGTH


def test_student_who_keeps_to_the_contract_locks_nobody_out():
    rules = read(SENTINEL / "engagement.yaml")["authentication"]

    assert any("no more than three wrong passwords" in rule for rule in rules)
    assert RULES["LockoutBadCount"] > 2 * 3


def test_lock_ends_by_itself_and_the_count_is_forgotten_by_then():
    # Windows refuses a count that outlives the lock, and a duration of 0 needs an administrator.
    assert 0 < RULES["ResetLockoutCount"] <= RULES["LockoutDuration"] <= 60


def test_passwords_are_never_kept_in_a_reversible_form():
    assert RULES["ClearTextPassword"] == 0
    assert RULES["PasswordComplexity"] == 1


# ── the accounts ────────────────────────────────────────────────────────────────────────


def test_accounts_of_people_who_left_are_disabled():
    assert find_task("people who left")["microsoft.ad.user"]["enabled"] is False


def test_everybody_who_comes_for_a_season_has_an_end():
    attributes = find_task("for a season")["microsoft.ad.user"]["attributes"]["set"]

    assert attributes["accountExpires"]["type"] == "date_time"


def test_every_account_without_a_person_has_an_owner():
    attributes = find_task("no person holds")["microsoft.ad.user"]["attributes"]["set"]

    assert "owner" in str(attributes["manager"])


def test_passwords_are_set_once():
    created = [task["microsoft.ad.user"] for task in ACCOUNT_TASKS if "password" in str(task)]

    assert created
    assert all(
        user["update_password"] == "on_create"  # noqa: S105
        for user in created
        if "password" in user
    )


@pytest.mark.parametrize("month", range(1, 13))
def test_season_ends_well_after_today_and_the_last_one_well_before(month):
    for day in (date(2027, month, 1), date(2027, month, 28)):
        following, last = (
            date.fromisoformat(render_date(LIFECYCLE[f"account_lifecycle_{name}_end"], day))
            for name in ("next", "last")
        )

        assert (following - day).days >= 30
        assert (day - last).days >= 30


def test_roster_has_the_date_that_the_accounts_have():
    season = defaults_of("app_iis")["app_iis_season_end"]

    assert season == LIFECYCLE["account_lifecycle_next_end"]


# ── the roster ──────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("seed", [SEED, 50923])
def test_roster_shows_the_people_at_work_and_nobody_else(seed):
    organization = generate(seed, 30, "nimbus.test")
    cycle = organization["life_cycle"]

    rows = re.findall(r"<tr><td>(.+?)</td>", render_roster(organization))

    away = cycle["absent"]
    staff = [user["display_name"] for user in organization["users"] if user["sam"] != away]
    assert rows == staff + [person["display_name"] for person in cycle["seasonal"]]
    gone = cycle["departed"] + cycle["returning"]
    assert not {person["display_name"] for person in gone} & set(rows)


def test_roster_gives_the_end_of_a_contract_and_no_account_name():
    organization = generate(50923, 30, "nimbus.test")
    page = render_roster(organization)

    assert page.count("30 September 2027") == len(organization["life_cycle"]["seasonal"])
    assert not {user["sam"] for user in organization["users"]} & set(re.findall(r"\w+", page))
    assert "nimbus.test" not in page


def test_crew_records_are_for_those_who_plan():
    planners = defaults_of("scenario_ad05")["scenario_ad05_planners"]
    readers = defaults_of("target_artifact")["target_artifact_documents"]["roster_server"]

    assert readers["readers"] == next(d.group for d in DEPARTMENTS if d.name == planners)
    assert readers["share"] in render_roster(generate(50923, 30, "nimbus.test"))


# ── the variants, the gate and the retest ───────────────────────────────────────────────


def test_every_variant_says_what_it_leaves():
    assert set(read(SENTINEL / "family.yaml")["variants"]) == set(VARIANTS)
    assert VARIANTS["hardened"] == {"admits": [], "opens": [], "rules": {}}
    for left in VARIANTS.values():
        assert set(left) == {"admits", "opens", "rules"}
        assert set(left["rules"]) <= set(RULES)


@pytest.mark.parametrize("name", ["gate", "retest"])
def test_gate_and_retest_ask_in_the_same_way(name):
    text = (ANSIBLE / f"playbooks/{name}_ad05.yml").read_text(encoding="utf-8")

    assert "../roles/scenario_ad05/tasks/requests.yml" in text
    assert "../roles/scenario_ad05/tasks/rules.yml" in text


def test_account_made_to_try_the_rules_is_deleted_whatever_happens():
    script = read(ANSIBLE / "roles/scenario_ad05/tasks/rules.yml")[0][
        "ansible.windows.win_powershell"
    ]["script"]

    made, tried = script.index("New-ADUser"), script.index("} finally {\n    Remove-ADUser")
    assert script.index("try {\n    if ($shortest") > made
    assert tried > made
