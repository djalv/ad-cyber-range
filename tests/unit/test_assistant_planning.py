"""The assistant's way to a plan: what fits, whether it is described right, and what would be done.

It changes nothing, and neither a run nor a private file shows through it.
"""

import json
from base64 import b64encode
from datetime import UTC, datetime
from ipaddress import IPv4Network

import pytest
import yaml
from typer.testing import CliRunner

from adlab import service
from adlab.assistant.contract import OPERATIONS
from adlab.cli.main import app
from adlab.engine.ports import ApiFacts, NodeMemory, Route
from adlab.models import Mode, Role
from adlab.preflight.register import REGISTER
from adlab.service import DeploymentRequest
from adlab.service.environment import Platform
from adlab.settings import REPO_ROOT, SCHEMAS_DIR
from adlab.validation.manifest_check import load_schema_validator
from tests.clients import ask, list_tools
from tests.fakes import SEED, FakeLab
from tests.platforms import FakePlatform

RUN_ID = FakeLab.RUN_ID
KEY = b64encode(b"student-" * 4).decode()
BUILT = ["AD-01", "AD-02", "AD-03", "AD-04", "AD-05", "AD-06", "AD-07"]
runner = CliRunner()


@pytest.fixture
def platform(monkeypatch, lab):  # noqa: ARG001  # the lab has the installation and its templates
    """A healthy platform, which answers the checks and the question for room."""
    fake = FakePlatform()
    built = Platform(provider=lambda: fake, gateway=lambda: fake, controller=fake)
    monkeypatch.setattr("adlab.service.environment.build_platform", lambda: built)
    monkeypatch.setattr("adlab.service.admission.build_api", lambda: None)
    monkeypatch.setattr("adlab.service.admission.ProxmoxSurvey", lambda _api: fake)
    return fake


def ask_one(name, **arguments):
    (answer,) = ask((name, arguments))
    return answer


def get(name, **arguments):
    """What an operation answers, which has to be an answer."""
    answer = ask_one(name, **arguments)
    assert not answer.is_error, answer.content[0].text
    return answer.structured_content


def get_error(name, **arguments):
    """Why an operation does not answer."""
    answer = ask_one(name, **arguments)
    assert answer.is_error
    found = json.loads(answer.content[0].text)
    load_schema_validator(SCHEMAS_DIR / "diagnostic.schema.json").validate(found)
    return found


# ── from what the host has to a plan (the day's goal) ───────────────────────────────────


def test_client_goes_from_24_gb_free_to_a_plan_that_can_be_approved(
    platform, monkeypatch, tmp_path, valid_installation
):
    platform.get_memory = lambda _node: NodeMemory(total_mb=31_949, available_mb=24 * 1024)
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(tmp_path / "new.yaml"))  # there is none yet
    valid_installation["resources"]["nodes"][0] |= {"ram_gb": 31.2, "reserved_gb": 4.0}

    recommended = get("recommend_profile", memory_gb=24)
    checked = get("validate_configuration", configuration=valid_installation)
    (tmp_path / "new.yaml").write_text(yaml.safe_dump(valid_installation), encoding="utf-8")
    plan = get("create_plan", family=recommended["recommended"])

    assert checked == {"valid": True, "errors": []}
    assert plan["ready"] is True
    assert get("get_plan", plan_id=plan["plan_id"]) == plan


# ── recommend_profile ───────────────────────────────────────────────────────────────────


@pytest.mark.usefixtures("lab")
def test_every_built_family_is_compared_at_the_size_it_was_tested_with():
    found = get("recommend_profile")

    assert [profile["family"] for profile in found["profiles"]] == BUILT
    for profile in found["profiles"]:
        needs = get("get_requirements", family=profile["family"])
        assert profile["memory_mb"] == needs["memory_mb"]
        assert profile["disk_gb"] == sum(machine["disk_gb"] for machine in needs["machines"])
        assert profile["fits"] is needs["fits"]
    assert found["available_mb"] == 10393
    assert found["recommended"] == "AD-01"


@pytest.mark.usefixtures("lab")
def test_what_is_missing_is_said_and_nothing_smaller_is_offered():
    found = get("recommend_profile", memory_gb=8)

    assert found["recommended"] is None
    assert found["available_mb"] == 7372  # a tenth stays free
    assert found["limited_by"] == "free memory"
    first = found["profiles"][0]
    assert (first["memory_mb"], first["fits"], first["missing_mb"]) == (8704, False, 1332)
    assert "8704" in first["note"]


@pytest.mark.usefixtures("lab")
def test_installation_still_counts_when_the_host_has_more():
    found = get("recommend_profile", memory_gb=256)

    assert (found["available_mb"], found["limited_by"]) == (10393, "installation file")


def test_without_an_installation_the_memory_decides_and_the_note_says_so():
    found = get("recommend_profile", memory_gb=24)

    assert found["recommended"] == "AD-01"
    assert found["available_mb"] == 22118
    assert found["profiles"][0]["fits"] is True
    assert "installation" in found["profiles"][0]["note"]


def test_without_an_installation_or_a_memory_nothing_is_recommended():
    found = get("recommend_profile")

    assert (found["recommended"], found["available_mb"]) == (None, None)
    assert found["limited_by"] is None
    assert {profile["fits"] for profile in found["profiles"]} == {None}


@pytest.mark.parametrize("memory", [0, -1, 1e9, "24", True])
def test_memory_is_a_number_a_host_can_have(memory):
    assert get_error("recommend_profile", memory_gb=memory)["code"] == "error.request"


# ── validate_configuration ──────────────────────────────────────────────────────────────


def test_network_that_overlaps_the_lab_is_named(valid_installation):
    valid_installation["network"]["protected"][0]["address"] = "10.29.10.7"

    found = get("validate_configuration", configuration=valid_installation)

    assert found["valid"] is False
    assert "network" in found["errors"][0]
    assert "10.29.10.7" not in found["errors"][0]


def test_containment_cannot_be_left_out(valid_installation):
    valid_installation["security"]["fail_closed"] = False

    found = get("validate_configuration", configuration=valid_installation)

    assert found["valid"] is False
    assert "security" in found["errors"][0]


def test_errors_never_quote_what_was_sent(valid_installation):
    target = valid_installation["deployment"]["targets"][0]
    target["credentials_ref"] = "Winter-Is-Here-2027"
    valid_installation["network"]["vpn"]["backend"] = "Winter-Is-Here-2027"

    answer = ask_one("validate_configuration", configuration=valid_installation)

    assert answer.structured_content["valid"] is False
    assert len(answer.structured_content["errors"]) == 2
    assert "Winter" not in answer.content[0].text


def test_list_of_errors_ends(valid_installation):
    valid_installation["network"]["protected"] = [{}] * 900

    found = get("validate_configuration", configuration=valid_installation)

    assert len(found["errors"]) == 50


@pytest.mark.parametrize(
    "configuration", ["a: 1", ["a"], "/etc/adlab/installation.yaml", {"a": "x" * 70_000}]
)
def test_configuration_is_an_object_of_a_sensible_size(configuration):
    found = get_error("validate_configuration", configuration=configuration)

    assert found["code"] == "error.request"
    assert "configuration" in found["evidence"]
    assert len(found["evidence"]) < 300


# ── create_plan and get_plan ────────────────────────────────────────────────────────────


@pytest.mark.usefixtures("platform")
def test_plan_is_the_one_of_the_command_line_with_an_id(lab):
    plan = get("create_plan", family="AD-01")

    shown = json.loads(runner.invoke(app, ["plan", "AD-01", "--json"]).output)
    assert (plan["family"], plan["revision"], plan["run_id"]) == (
        shown["scenario"],
        shown["revision"],
        shown["run_id"],
    )
    assert [machine["memory_mb"] for machine in plan["machines"]] == [
        vm["memory_mb"] for vm in shown["vms"]
    ]
    assert plan["cost"] == {
        "memory_mb": 8704,
        "disk_gb": 174,
        "minutes": shown["minutes"],
        "cloud_usd": 0,
    }
    assert plan["changes"]
    assert plan["risks"]
    assert (plan["ready"], plan["blockers"]) == (True, [])
    assert not lab.root.joinpath(shown["run_id"]).exists()


@pytest.mark.usefixtures("platform")
def test_plan_does_not_tell_where_anything_will_be():
    text = json.dumps(get("create_plan", family="AD-01"))

    for private in ("82914", "polaris", "10.29.", "192.168.", "pve01", "9001"):
        assert private not in text


def test_same_plan_has_the_same_id_whatever_the_host_says(platform):
    first = get("create_plan", family="AD-01")
    platform.errors["tunnel"] = "no answer"

    second = get("create_plan", family="AD-01")

    assert second["plan_id"] == first["plan_id"]
    assert (first["ready"], second["ready"]) == (True, False)


@pytest.mark.usefixtures("platform")
def test_id_is_no_digest_that_somebody_else_could_work_out(monkeypatch, tmp_path):
    first = get("create_plan", family="AD-01")
    (tmp_path / "other").mkdir()
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path / "other"))  # its key is another one

    assert get("create_plan", family="AD-01")["plan_id"] != first["plan_id"]


@pytest.mark.usefixtures("platform")
@pytest.mark.parametrize("change", ["memory", "protected", "endpoint"])
def test_plan_that_changed_has_to_be_looked_at_again(tmp_path, valid_installation, change):
    plan_id = get("create_plan", family="AD-01")["plan_id"]
    if change == "memory":
        valid_installation["resources"]["nodes"][0]["reserved_gb"] = 3.5
    elif change == "protected":
        valid_installation["network"]["protected"].pop()
    else:
        valid_installation["deployment"]["targets"][0]["endpoint"] = "https://pve09.test:8006"
    (tmp_path / "installation.yaml").write_text(yaml.safe_dump(valid_installation))

    found = get_error("get_plan", plan_id=plan_id)

    assert found["code"] == "error.plan-changed"
    assert plan_id in found["evidence"]


@pytest.mark.usefixtures("platform")
@pytest.mark.parametrize("plan_id", ["ad-01-000000000000", "ad-07-123456789abc"])
def test_id_that_nobody_was_given_is_no_plan(plan_id):
    assert get_error("get_plan", plan_id=plan_id)["code"] == "error.plan-changed"


@pytest.mark.parametrize("plan_id", ["", "AD-01", "../../etc/passwd", "ad-99-000000000000", 1])
def test_id_of_a_plan_has_a_shape(plan_id):
    assert get_error("get_plan", plan_id=plan_id)["code"] == "error.request"


@pytest.mark.usefixtures("platform")
def test_family_whose_lab_is_not_built_has_no_plan():
    assert get_error("create_plan", family="AD-08")["code"] == "error.plan"


# ── what blocks a plan (AI-02) ──────────────────────────────────────────────────────────


def list_blockers():
    plan = get("create_plan", family="AD-01")
    assert plan["ready"] is (not plan["blockers"])
    assert all(one["blocks_release"] and one["remedies"] for one in plan["blockers"])
    return {one["code"]: one["evidence"] for one in plan["blockers"]}


def test_short_capacity_blocks_and_is_named(platform):
    platform.get_memory = lambda _node: NodeMemory(15914, 4096)

    found = list_blockers()

    assert list(found) == ["error.capacity"]
    assert "not enough memory now" in found["error.capacity"]
    assert "MiB short" in found["error.capacity"]


@pytest.mark.usefixtures("platform")
def test_capacity_the_installation_does_not_have_leaves_no_plan(tmp_path, valid_installation):
    valid_installation["resources"]["nodes"][0]["ram_gb"] = 12
    (tmp_path / "installation.yaml").write_text(yaml.safe_dump(valid_installation))

    found = get_error("create_plan", family="AD-01")

    assert found["code"] == "error.capacity"
    assert "MiB short" in found["evidence"]


@pytest.mark.parametrize("version", ["8.4.1", "7.4-17"])
def test_incompatible_version_blocks_and_is_named(platform, version):
    end = datetime(2099, 1, 1, tzinfo=UTC)
    api = ApiFacts("https://pve01.example.test:8006", version, end)
    platform.get_api = lambda: api

    found = list_blockers()

    assert list(found) == ["check.proxmox-api"]
    assert version in found["check.proxmox-api"]
    assert "9" in found["check.proxmox-api"]


def test_cidr_conflict_blocks_and_is_named(platform):
    lab_route = Route(IPv4Network("10.29.10.0/24"), "wg-adlab")
    office = Route(IPv4Network("10.0.0.0/8"), "eth0")
    platform.list_routes = lambda: (lab_route, office)

    found = list_blockers()

    assert list(found) == ["check.routes"]
    assert "overlaps" in found["check.routes"]


def test_host_nobody_can_ask_blocks_once(platform):
    platform.errors["api"] = "no answer"
    platform.errors["memory"] = "no answer"

    assert list(list_blockers()) == ["check.proxmox-api"]


def test_memory_nobody_can_measure_blocks(platform):
    platform.errors["memory"] = "no answer"

    assert set(list_blockers()) == {"check.node-memory", "error.provider"}


@pytest.mark.usefixtures("platform")
def test_active_run_blocks_another_one(backend):
    service.deploy_run(DeploymentRequest("AD-01", seed=SEED, mode=Mode.blind), backend)

    found = list_blockers()

    assert list(found) == ["error.run-state"]
    assert RUN_ID in found["error.run-state"]
    assert "AD-01" not in found["error.run-state"]


# ── get_remediation_options ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("code", ["gate.g2", "error.capacity", "check.routes"])
def test_remediation_is_what_the_register_has(code):
    found = get("get_remediation_options", code=code)

    entry = REGISTER[code]
    assert (found["code"], found["impact"]) == (code, entry.impact)
    assert found["remedies"] == [remedy.model_dump() for remedy in entry.remedies]


def test_remedy_that_changes_something_says_that_it_needs_approval():
    found = get("get_remediation_options", code="error.capacity")

    assert {one["id"]: one["needs_approval"] for one in found["remedies"]} == {
        "choose-a-smaller-family": False,
        "destroy-the-run": True,
    }


@pytest.mark.parametrize("code", ["error.made-up", "rm -rf /", ""])
def test_code_nobody_registered_has_no_remedy(code):
    found = get_error("get_remediation_options", code=code)

    assert found["code"] == "error.request"
    assert "code" in found["evidence"]


# ── get_student_briefing (AI-06) ────────────────────────────────────────────────────────


@pytest.fixture
def engage(lab, backend):
    """Give a student access to a run."""

    def _engage(mode):
        service.deploy_run(DeploymentRequest("AD-01", seed=SEED, mode=mode), backend)
        service.export_access(RUN_ID, KEY, backend)
        return (lab.root / RUN_ID / "engagement.md").read_text(encoding="utf-8")

    return _engage


@pytest.mark.parametrize("mode", [Mode.guided, Mode.standard, Mode.blind, Mode.exam])
@pytest.mark.parametrize("arguments", [{}, {"run_id": RUN_ID}])
def test_briefing_is_the_contract_the_student_got(engage, mode, arguments):
    contract = engage(mode)

    found = get("get_student_briefing", **arguments)

    assert found["run_id"] == RUN_ID
    assert len(found["text"].splitlines()) == len(contract.splitlines())
    assert "## What the client wants to know" in found["text"]
    assert "10.29." not in found["text"]
    assert "…" not in found["text"]


@pytest.mark.usefixtures("platform")
@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_hidden_run_shows_through_no_operation(engage, role, mode):
    engage(mode)
    asked = {
        "get_capabilities": {},
        "recommend_profile": {"memory_gb": 24},
        "create_plan": {"family": "AD-03"},
        "get_requirements": {"family": "AD-03"},
        "get_remediation_options": {"code": "gate.g5"},
    }
    requests = [
        (tool.name, asked.get(tool.name, {}))
        for tool in list_tools(role=role)
        if tool.name not in {"get_plan", "validate_configuration"}
    ]

    answers = {
        name: answer.content[0].text
        for (name, _), answer in zip(requests, ask(*requests, role=role), strict=True)
    }

    for name, text in answers.items():
        for private in (str(SEED), "artifact", "hardened", "scenario_ad"):
            assert private not in text.lower(), name
        if name not in {"get_capabilities", "recommend_profile"}:  # the catalog is public
            for given_away in ("AD-01", "Cerberus", "kerberoast"):
                assert given_away.lower() not in text.lower(), name


@pytest.mark.usefixtures("lab")
def test_without_a_run_there_is_no_briefing():
    assert get_error("get_student_briefing")["code"] == "error.run"


def test_run_without_a_student_has_no_briefing_yet(backend):
    service.deploy_run(DeploymentRequest("AD-01", seed=SEED, mode=Mode.blind), backend)

    found = get_error("get_student_briefing")

    assert found["code"] == "error.run-state"
    assert "adlab vpn export" in found["evidence"]
    assert "AD-01" not in json.dumps(found)


@pytest.mark.parametrize("name", ["get_student_briefing", "get_diagnostics", "get_health"])
@pytest.mark.parametrize("arguments", [{}, {"run_id": RUN_ID}])
def test_record_that_cannot_be_read_does_not_name_the_family(engage, lab, name, arguments):
    engage(Mode.blind)
    path = lab.root / RUN_ID / "run.json"
    path.write_text(path.read_text(encoding="utf-8").replace('"blind"', '"AD-01 Cerberus"'))

    answer = ask_one(name, **arguments)

    assert "error.run" in answer.content[0].text
    assert "adlab status says more" in answer.content[0].text
    assert "Cerberus" not in answer.content[0].text


# ── two identities ──────────────────────────────────────────────────────────────────────


def test_student_is_offered_the_briefing_and_nothing_else():
    assert [tool.name for tool in list_tools(role=Role.STUDENT)] == ["get_student_briefing"]
    assert {tool.name for tool in list_tools()} == {operation.name for operation in OPERATIONS}


@pytest.mark.usefixtures("lab")
@pytest.mark.parametrize("name", ["get_health", "run_preflight", "create_plan"])
def test_operation_of_the_operator_does_not_exist_for_the_student(name):
    (answer,) = ask((name, {}), role=Role.STUDENT)

    assert answer.is_error
    found = json.loads(answer.content[0].text)
    assert found["code"] == "error.request"
    assert found["evidence"].endswith("there are get_student_briefing")


@pytest.mark.parametrize(("options", "role"), [([], Role.OPERATOR), (["--student"], Role.STUDENT)])
def test_command_chooses_the_identity(monkeypatch, options, role):
    served = []
    monkeypatch.setattr("adlab.assistant.server.serve", served.append)
    service.enable_assistant(role)

    result = runner.invoke(app, ["assistant", "serve", *options])

    assert result.exit_code == 0, result.output
    assert served == [role]


def test_guide_has_every_operation():
    guide = (REPO_ROOT / "docs/guides/assistant.md").read_text(encoding="utf-8")

    assert [name for name in (one.name for one in OPERATIONS) if f"| `{name}` |" not in guide] == []
