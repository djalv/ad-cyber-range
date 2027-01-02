"""The playbooks the engine runs, against the families that name them."""

import re

import pytest
import yaml

from adlab.engine.naming import COMPANY_WORDS
from adlab.service.gates import name_gate_playbook, name_retest_playbook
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


def tasks_in(node):
    if isinstance(node, list):
        for entry in node:
            yield from tasks_in(entry)
    elif isinstance(node, dict):
        yield node
        for key in ("pre_tasks", "tasks", "post_tasks", "handlers", "block", "rescue", "always"):
            yield from tasks_in(node.get(key))


def logs_on_with_its_item(task):
    name = task.get("loop_control", {}).get("loop_var", "item")
    login = [value for key, value in task.get("vars", {}).items() if key.startswith("ansible_")]
    return re.search(rf"\b{name}\b", str(login)) is not None


def baseline():
    site = yaml.safe_load((PLAYBOOKS / "site.yml").read_text(encoding="utf-8"))
    return [play["ansible.builtin.import_playbook"].removesuffix(".yml") for play in site]


def read_playbook(name):
    """Read a playbook with the task files it includes."""
    text = (PLAYBOOKS / f"{name}.yml").read_text(encoding="utf-8")
    included = [
        PLAYBOOKS / task["ansible.builtin.include_tasks"]
        for play in yaml.safe_load(text)
        for task in tasks_in(play.get("tasks"))
        if "ansible.builtin.include_tasks" in task
    ]
    return "\n".join([text, *(path.read_text(encoding="utf-8") for path in included)])


@pytest.mark.parametrize("path", sorted(PLAYBOOKS.glob("*.yml")), ids=lambda path: path.stem)
def test_no_play_sets_a_variable_that_its_files_set_back(path):
    # Ansible reads vars_files after the play's vars: the file wins, and nothing says so.
    for play in yaml.safe_load(path.read_text(encoding="utf-8")):
        files = [PLAYBOOKS / name for name in play.get("vars_files", [])]
        loaded = [yaml.safe_load(file.read_text(encoding="utf-8")) for file in files]

        assert [name for name in play.get("vars", {}) if any(name in one for one in loaded)] == []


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
    # `adlab report` needs them to tell a false positive (EG-05).
    assert "'look_alikes': " in str(plays[-1])


@each_family
def test_family_has_its_own_retest_and_it_changes_nothing(family):
    if phases_of(family) == baseline():
        pytest.skip("its lab is not written yet, and the engine refuses to deploy it")
    scenario = yaml.safe_load(family.read_text(encoding="utf-8"))["family"]
    name = name_retest_playbook(scenario)
    text = read_playbook(name)
    plays = yaml.safe_load((PLAYBOOKS / f"{name}.yml").read_text(encoding="utf-8"))

    assert [play["name"] for play in plays if "roles" in play] == []
    assert text.count("$Ansible.Changed = $false") == text.count("script: |") > 0
    # A password that was changed is not the one it had.
    assert ("PasswordLastSet" in text) == ("adlab_finished_at" in text)
    assert "'exposure': " in str(plays[-1])
    assert "gate-scenario.json" in str(plays[-1])


def test_account_for_the_fix_always_has_an_end():
    text = (PLAYBOOKS / "remediation.yml").read_text(encoding="utf-8")
    created, ended, deleted = yaml.safe_load(text)[0]["tasks"]

    assert created["when"] == ended["when"] == "adlab_remediation_until | length > 0"
    assert "Set-ADAccountExpiration" in str(ended)
    assert deleted["when"] == "adlab_remediation_until | length == 0"


def test_playbook_about_the_activity_changes_nothing():
    text = (PLAYBOOKS / "activity.yml").read_text(encoding="utf-8")
    plays = yaml.safe_load(text)

    assert [play["name"] for play in plays if "roles" in play] == []
    assert "$Ansible.Changed = $false" in text
    assert "activity.json" in str(plays[-1])


@each_family
def test_company_moves_before_its_variant_is_applied(family):
    if phases_of(family) == baseline():
        pytest.skip("its lab is not written yet, and the engine refuses to deploy it")

    assert phases_of(family)[-2] == "background_activity"


def test_workstation_ends_the_first_run_setup_in_the_baseline():
    tasks = yaml.safe_load((ROLES / "common/tasks/main.yml").read_text(encoding="utf-8"))
    ending = [task for task in tasks if "first_logon.yml" in task.values()]

    assert [task["when"] for task in ending] == [
        "inventory_hostname in groups['workstation'] | default([])"
    ]


def test_automatic_logon_leaves_no_password_behind():
    path = ROLES / "common/tasks/first_logon.yml"
    ending = yaml.safe_load(path.read_text(encoding="utf-8"))[-1]
    armed = ending["block"][0]
    disarmed = ending["always"][0]

    assert armed["no_log"] is True
    assert {"AutoAdminLogon", "DefaultPassword", "AutoLogonCount"} == set(disarmed["loop"])
    assert disarmed["ansible.windows.win_regedit"]["state"] == "absent"
    assert set(disarmed["loop"]) < {value["name"] for value in armed["loop"]}
    assert "logoff" in str(ending["always"][-1])


def test_every_device_is_tried_when_it_is_created():
    tasks = ROLES / "background_activity/tasks"
    created = yaml.safe_load((tasks / "stations.yml").read_text(encoding="utf-8"))
    (tried,) = yaml.safe_load((tasks / "once.yml").read_text(encoding="utf-8"))

    assert created[-1]["ansible.builtin.include_tasks"] == "once.yml"
    assert tried["loop"] == "{{ background_activity_stations }}"
    assert "Start-ScheduledTask" in str(tried)
    assert "throw" in str(tried)


def test_background_activity_leaves_the_target_objects_alone():
    role = ROLES / "background_activity"
    texts = {path: path.read_text(encoding="utf-8") for path in role.rglob("*.yml")}
    documents = yaml.safe_load(
        (ROLES / "target_artifact/defaults/main.yml").read_text(encoding="utf-8")
    )["target_artifact_documents"]
    targets = [
        value for document in documents.values() for value in (document["share"], document["file"])
    ]

    found = [(path.name, name) for path, text in texts.items() for name in targets if name in text]

    assert found == []
    assert "target_artifact" not in "".join(texts.values())


def test_forgotten_accounts_are_disabled():
    path = ROLES / "background_activity/tasks/accounts.yml"
    tasks = yaml.safe_load(path.read_text(encoding="utf-8"))
    created = [task for task in tasks if "forgotten" in str(task.get("loop"))]

    assert [task["microsoft.ad.user"]["enabled"] for task in created] == [False]


@each_family
def test_every_variant_a_run_may_select_is_written(family):
    if phases_of(family) == baseline():
        pytest.skip("its lab is not written yet, and the engine refuses to deploy it")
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


def test_delegated_loop_never_logs_on_with_its_item():
    # Ansible reads a delegated host's login from variables that lack the loop's: the task fails.
    files = [*PLAYBOOKS.glob("*.yml"), *ROLES.glob("*/tasks/*.yml")]
    plays = [yaml.safe_load(path.read_text(encoding="utf-8")) for path in files]
    delegated = [task for task in tasks_in(plays) if "delegate_to" in task]

    assert delegated
    loops = [task for task in delegated if "loop" in task]
    assert [task["name"] for task in loops if logs_on_with_its_item(task)] == []


def test_delegated_logons_as_somebody_else_take_turns():
    # Windows starts the service behind runas on demand, and two logons at once may both start it:
    # one of them then fails with "already running".
    files = [*PLAYBOOKS.glob("*.yml"), *ROLES.glob("*/tasks/*.yml")]
    plays = [yaml.safe_load(path.read_text(encoding="utf-8")) for path in files]
    runas = [
        task
        for task in tasks_in(plays)
        if "delegate_to" in task and str(task.get("become_method")).endswith("runas")
    ]

    assert runas
    assert [task["name"] for task in runas if task.get("throttle") != 1] == []


def role_defaults(task_file):
    """The defaults of the role a task file belongs to; a playbook's tasks have none."""
    defaults = task_file.parent.parent / "defaults" / "main.yml"
    return yaml.safe_load(defaults.read_text(encoding="utf-8")) if defaults.exists() else {}


def test_win_regedit_paths_name_a_registry_root():
    # Only Windows refuses `HKLM\SOFTWARE...`: YAML, lint and these tests on Linux accept it, and
    # the phase fails half an hour into a deployment.
    roots = re.compile(r"^HK(LM|CU|U|CC):\\")
    files = [*PLAYBOOKS.glob("*.yml"), *ROLES.glob("*/tasks/*.yml")]
    paths = []

    for path in files:
        defaults = role_defaults(path)
        for task in tasks_in(yaml.safe_load(path.read_text(encoding="utf-8"))):
            module = task.get("ansible.windows.win_regedit")
            if not isinstance(module, dict):
                continue
            value = str(module.get("path", ""))
            variable = re.match(r"\{\{\s*(\w+)\s*\}\}", value)
            if variable:
                value = f"{defaults.get(variable.group(1))}{value[variable.end() :]}"
            paths.append((path, value))

    # The repository writes registry values; an empty scan would prove nothing.
    assert len(paths) >= 3
    bad = [(path, value) for path, value in paths if not roots.match(str(value))]
    assert bad == []
