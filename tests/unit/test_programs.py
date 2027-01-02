"""The programs of a company, what they do by themselves, and what AD-02 makes of them."""

import json
import re

import jinja2
import pytest
import yaml

from adlab.engine.identities import OLD_PROGRAMS, generate
from adlab.settings import REPO_ROOT, SCENARIOS_DIR

ANSIBLE = REPO_ROOT / "ansible"
GHOST = SCENARIOS_DIR / "AD-02-ghost"


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def defaults_of(role):
    return read(ANSIBLE / "roles" / role / "defaults/main.yml")


def tasks_of(role, name):
    return read(ANSIBLE / "roles" / role / "tasks" / f"{name}.yml")


WORK = defaults_of("program_work")
SERVER = defaults_of("file_server")
SURVEYORS = SERVER["file_server_businesses"]["survey_server"]
SCENARIO = defaults_of("scenario_ad02")
PROGRAMS = {program.sam: program for program in OLD_PROGRAMS}


def render_command(program):
    return (
        jinja2.Environment(autoescape=False)  # noqa: S701 - a command, never a page
        .from_string(WORK["program_work_plan"][program]["command"])
        .render(
            {
                **WORK,
                "program_work_server": "files01",
                "adlab_domain": "cygnus.test",
            }
        )
    )


# ── the accounts ────────────────────────────────────────────────────────────────────────


def test_password_of_a_program_is_set_once_and_lasts():
    (account,) = [
        task["microsoft.ad.user"]
        for task in tasks_of("program_accounts", "main")
        if "microsoft.ad.user" in task
    ]

    assert account["update_password"] == "on_create"  # noqa: S105 - a mode of the module
    assert account["password_never_expires"] is True
    assert "manager" in account["attributes"]["set"]
    assert account["description"] == "{{ program_accounts_program.purpose }}"


def test_reusable_roles_excuse_nobody_from_the_proof():
    for role in ("program_accounts", "program_work", "background_activity"):
        for path in (ANSIBLE / "roles" / role).rglob("*.yml"):
            assert "PreAuth" not in path.read_text(encoding="utf-8")


# ── their work ──────────────────────────────────────────────────────────────────────────


def test_every_program_has_work():
    assert set(WORK["program_work_plan"]) == set(PROGRAMS)


def test_nightly_copy_reads_the_folders_it_copies_and_no_other():
    common = [folder["name"] for folder in SERVER["file_server_common_folders"]]

    assert SURVEYORS["readers"] == ["svc-nightcopy"]
    assert WORK["program_work_copied"] == common


def test_nightly_copy_reports_a_folder_that_it_could_not_copy():
    command = render_command("svc-nightcopy")

    # robocopy's own numbers below 8 are not errors, and the last one decides the task's result.
    assert len(re.findall(r"\(robocopy [^()]+ & if errorlevel 8 exit 1\) & ", command)) == 6
    assert command.endswith(") & exit 0")
    assert "  " not in command
    assert "%" not in command  # the scheduler and the shell would both look for a variable


def test_plotter_opens_a_document_that_is_there():
    command = render_command("plotter")
    (folder,) = [one for one in SURVEYORS["folders"] if "plotter" in one["read"]]
    (document,) = [one for one in SURVEYORS["documents"] if one["folder"] == folder["name"]]

    path = rf"\\files01.cygnus.test\{folder['name']}\{document['file']}"
    assert command == f'type "{path}" > nul'


# ── the exercise ────────────────────────────────────────────────────────────────────────


def test_every_variant_says_what_it_leaves():
    # A variant that is not there has not said it, and gate G5 would answer UNKNOWN in the lab.
    variants = SCENARIO["scenario_ad02_variants"]

    assert set(read(GHOST / "family.yaml")["variants"]) == set(variants)
    assert variants["hardened"] == {"answers": [], "opens": []}


def test_exception_in_every_variant_is_the_one_that_the_briefing_names():
    briefing = (GHOST / "briefing.md").read_text(encoding="utf-8").lower()

    assert SCENARIO["scenario_ad02_excused"] == "plotter"
    for program in PROGRAMS.values():
        assert f"**{program.display_name.lower()}**" in briefing


def test_account_that_was_forgotten_has_to_be_disabled():
    (task,) = tasks_of("scenario_ad02", "exceptions")
    script = task["ansible.windows.win_powershell"]["script"]

    assert script.index("$Forgotten).Enabled) { throw") < script.index("Set-ADAccountControl")


@pytest.mark.parametrize("seed", [1, 57340, 829_140_517_263])
def test_somebody_was_forgotten_with_every_seed(seed):
    assert generate(seed, 30, "cygnus.test")["background"]["forgotten"]


@pytest.mark.parametrize("name", ["gate", "retest"])
def test_gate_and_retest_ask_the_domain_controller_in_the_same_way(name):
    text = (ANSIBLE / f"playbooks/{name}_ad02.yml").read_text(encoding="utf-8")

    assert "../roles/scenario_ad02/tasks/answers.yml" in text


def test_ticket_that_is_given_is_thrown_away():
    (task,) = tasks_of("scenario_ad02", "answers")
    script = task["ansible.windows.win_powershell"]["script"]

    # Only the kind of the answer leaves the script.
    assert "@{ name = $account.sAMAccountName; answer = Get-Answer (Request-Ticket" in script
    assert "if ($Reply[0] -eq 0x6B) { return 'ticket' }" in script
    assert "Out-File" not in script


def test_answers_are_given_for_every_account_or_for_none():
    # Ansible returns what a script wrote before it failed. Half a list would pass for accounts
    # that are gone, which the retest accepts as a fix.
    (task,) = tasks_of("scenario_ad02", "answers")
    lines = task["ansible.windows.win_powershell"]["script"].rstrip().split("\n")

    assert lines[-1] == "$answers"
    assert any(line.startswith("$answers = foreach ($account in ") for line in lines)


@pytest.mark.parametrize(
    ("answer", "passed"),
    [("ticket", False), ("proof", True), ("closed", True), ("error 68", None), (None, True)],
)
def test_retest_passes_only_on_an_answer_that_it_knows(answer, passed):
    # The account that is gone has no answer at all, and one nobody understands proves no fix.
    (_, last) = read(ANSIBLE / "playbooks/retest_ad02.yml")
    environment = jinja2.Environment(autoescape=False)  # noqa: S701 - JSON, never a page
    environment.filters["to_json"] = json.dumps
    seen = {"plotter": "ticket", "apark": "proof"} | ({"kmoss": answer} if answer else {})

    text = environment.from_string(last["tasks"][0]["ansible.builtin.copy"]["content"]).render(
        scenario_ad02_seen=seen,
        scenario_ad02_excused="plotter",
        scenario_ad02_accounts={"SG-OPS": ["apark", "kmoss"], "programs": ["plotter"]},
    )

    exposure = json.loads(text)["exposure"]
    assert exposure["exposure-SG-OPS"]["passed"] is passed
    assert exposure["exposure-programs"]["passed"] is True
