"""The services of a company's old programs, and what AD-07 asks about them."""

import json
import re
from xml.etree import ElementTree as ET

import jinja2
import pytest
import yaml

from adlab.settings import REPO_ROOT, SCENARIOS_DIR

ANSIBLE = REPO_ROOT / "ansible"
LEGACY = SCENARIOS_DIR / "AD-07-legacy"
ROLE = ANSIBLE / "roles/legacy_service"


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def read_text(path):
    return path.read_text(encoding="utf-8")


SERVICES = read(ROLE / "defaults/main.yml")
PLAN = {service["name"]: service for service in SERVICES["legacy_service_plan"]}
SCENARIO = read(ANSIBLE / "roles/scenario_ad07/defaults/main.yml")
each_service = pytest.mark.parametrize("service", PLAN.values(), ids=PLAN)


def script_of(name):
    (task,) = read(ANSIBLE / f"roles/scenario_ad07/tasks/{name}.yml")
    return task["ansible.windows.win_powershell"]["script"]


# ── the services ────────────────────────────────────────────────────────────────────────


def test_wrapper_is_one_release_and_its_digest_is_pinned():
    (download,) = [
        task["ansible.builtin.get_url"]
        for task in read(ROLE / "tasks/wrapper.yml")
        if "ansible.builtin.get_url" in task
    ]

    assert download["checksum"] == "{{ legacy_service_wrapper_digest }}"
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", SERVICES["legacy_service_wrapper_digest"])
    (version,) = re.findall(r"/v([\d.]+)/", SERVICES["legacy_service_wrapper_url"])
    assert version in SERVICES["legacy_service_wrapper"]


def test_every_service_has_an_identity_of_its_own_and_a_path_in_quotation_marks():
    (service,) = [
        task["ansible.windows.win_service"]
        for task in read(ROLE / "tasks/service.yml")
        if "path" in task.get("ansible.windows.win_service", {})
    ]

    assert service["username"] == r"NT SERVICE\{{ legacy_service_item.name }}"
    assert re.fullmatch(r'"[^"]+\.exe"', service["path"])


@each_service
def test_program_and_its_data_lie_apart(service):
    assert (ROLE / "files" / service["program"]).is_file()
    for value in service["settings"].values():
        assert "legacy_service_home" not in str(value)
    for place in service["places"]:
        assert place in SERVICES["legacy_service_places"]


@each_service
def test_service_writes_only_where_its_settings_say(service):
    written = {place for place, right in service["places"].items() if right == "Modify"}
    named = {
        re.search(r"\\(\w+)\\\w+\.csv$", str(value)).group(1)
        for name, value in service["settings"].items()
        if name in ("Plan", "Readings")
    }

    assert written == named


@each_service
def test_program_reads_only_settings_that_it_has(service):
    text = read_text(ROLE / "files" / service["program"])

    assert set(re.findall(r"\$settings\.(\w+)", text)) == set(service["settings"])


def test_test_copy_is_installed_like_the_planner():
    # The briefing says so, and a demonstration on it would prove nothing otherwise.
    planner, copy = PLAN["RoundPlanner"], PLAN["RoundPlannerTest"]
    same = ("program", "operators")

    assert [planner[key] for key in same] == [copy[key] for key in same]
    assert set(planner["settings"]) == set(copy["settings"])
    assert "RoundsTest" in copy["settings"]["Plan"]


@each_service
def test_wrapper_starts_the_program_and_logs_beside_the_data(service):
    template = read_text(ROLE / "templates/service.xml.j2")
    values = {"legacy_service_item": service, "legacy_service_data": "DATA"}
    # The text is this repository's own template.
    config = ET.fromstring(  # noqa: S314
        jinja2.Environment(autoescape=False)  # noqa: S701 - a configuration, never a page
        .from_string(template)
        .render(values)
    )

    assert config.findtext("id") == service["name"]
    assert config.findtext("arguments").endswith(
        rf'-File "%BASE%\{service["program"]}" -Name {service["name"]}'
    )
    assert config.findtext("logpath") == rf"DATA\Logs\{service['name']}"


def test_only_operators_who_were_named_get_more_than_windows_gives():
    (script,) = [
        task["ansible.windows.win_powershell"]["script"]
        for task in read(ROLE / "tasks/service.yml")
        if "sdset" in str(task)
    ]
    lines = re.findall(r"\(A;;(\w+);;;(\$?\w+)\)", script)
    entries = {who: rights for rights, who in lines}

    def split(rights):
        return set(re.findall("..", rights))

    # DC changes the configuration, WD and WO the list and the owner, SD deletes.
    for who in ("SY", "IU", "SU", "$sid"):
        assert not split(entries[who]) & {"DC", "WD", "WO", "SD"}
    assert split(entries["$sid"]) - split(entries["IU"]) == {"RP", "WP"}


# ── the exercise ────────────────────────────────────────────────────────────────────────


def test_every_variant_says_what_it_leaves():
    # A variant that is not there has not said it, and gate G5 would answer UNKNOWN in the lab.
    variants = SCENARIO["scenario_ad07_variants"]

    assert set(read(LEGACY / "family.yaml")["variants"]) == set(variants)
    assert variants["hardened"] == {"gives": {}, "identities": {}}


def test_gate_and_retest_try_the_doors_in_the_same_way():
    for name in ("gate", "retest"):
        text = read_text(ANSIBLE / f"playbooks/{name}_ad07.yml")
        for tasks in ("doors", "attempts"):
            assert f"../roles/scenario_ad07/tasks/{tasks}.yml" in text


def test_attempts_are_made_from_a_session_on_the_server():
    (task,) = read(ANSIBLE / "roles/scenario_ad07/tasks/attempts.yml")

    # A logon from the network is refused what somebody at the server is not.
    assert task["become_flags"] == "logon_type=interactive logon_flags="
    assert task["when"] == "scenario_ad07_doors.output | default([]) | length > 0"


def test_gate_looks_for_the_records_of_a_program_where_it_is_now():
    """A variant may move a program, and its records have to move with it."""
    play = read(ANSIBLE / "playbooks/gate_ad07.yml")[0]
    (audit,) = [task for task in play["tasks"] if task.get("register") == "gate_ad07_audit"]
    options = audit["ansible.windows.win_powershell"]

    assert "scenario_ad07_doors.output" in options["parameters"]["Folders"]
    assert "legacy_service_home" not in str(options)
    assert "$folders[$service] = Split-Path $program" in script_of("doors")
    assert audit["when"] == "scenario_ad07_doors.output | default([]) | length > 0"


def test_answers_come_as_a_whole_or_not_at_all():
    # A script that stops half-way leaves what it wrote before, which would look like closed doors.
    for name in ("doors", "attempts"):
        script = script_of(name).strip()
        outputs = re.findall(r"^@\{", script, re.MULTILINE)
        assert len(outputs) == 1
        assert script.endswith("}")
    (attempts,) = read(ANSIBLE / "roles/scenario_ad07/tasks/attempts.yml")
    assert attempts["ansible.windows.win_powershell"]["error_action"] == "stop"


def render_retest(answers):
    """Render what the retest writes down for these answers, as Ansible does."""
    groups = ["SG-FIN", "SG-OPS", "SG-EXTERNAL"]
    play = read(ANSIBLE / "playbooks/retest_ad07.yml")[-1]
    content = play["tasks"][0]["ansible.builtin.copy"]["content"]
    environment = jinja2.Environment(autoescape=False, trim_blocks=True)  # noqa: S701 - JSON
    environment.filters["to_json"] = json.dumps
    return json.loads(
        environment.from_string(content).render(
            scenario_ad07_planned=dict.fromkeys(groups),
            scenario_ad07_ways=SCENARIO["scenario_ad07_ways"],
            scenario_ad07_answers=answers,
            scenario_ad07_org={"assessor": {"group": "SG-EXTERNAL"}},
        )
    )["exposure"]


def test_retest_needs_two_people_of_a_department_and_one_assessor():
    closed = {"open": {"TankReadings/results": "x"}}
    exposure = render_retest({"SG-FIN": [closed], "SG-OPS": [closed] * 2, "SG-EXTERNAL": [closed]})

    assert [exposure[f"exposure-{group}"]["passed"] for group in ("SG-FIN", "SG-OPS")] == [
        None,
        True,
    ]
    assert exposure["exposure-SG-EXTERNAL"]["passed"] is True


@pytest.mark.parametrize("way", SCENARIO["scenario_ad07_ways"])
def test_retest_fails_while_one_person_has_one_way(way):
    closed, still = {"open": {}}, {"open": {f"MilkPrice/{way}": "x"}}
    exposure = render_retest({"SG-OPS": [closed, still]})

    assert exposure["exposure-SG-OPS"]["passed"] is False
    assert f"MilkPrice/{way}" in exposure["exposure-SG-OPS"]["evidence"]


def test_retest_does_not_count_what_was_decided():
    decided = {"open": {"TankReadings/operate": "x", "TankReadings/results": "y"}}
    exposure = render_retest({"SG-OPS": [decided, decided]})

    assert exposure["exposure-SG-OPS"]["passed"] is True


# ── the session ─────────────────────────────────────────────────────────────────────────


def test_sessions_are_for_operations_and_the_assessor():
    people = read(ANSIBLE / "roles/remote_desktop/defaults/main.yml")["remote_desktop_people"]

    assert [re.search(r"(Operations|assessor)", person).group(1) for person in people] == [
        "Operations",
        "assessor",
    ]
    assert "Operations" in SCENARIO["scenario_ad07_sessions"]
    assert "assessor" in SCENARIO["scenario_ad07_sessions"]
