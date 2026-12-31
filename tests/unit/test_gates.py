"""The gates' rules: what each one requires, and that not knowing blocks like failing."""

from dataclasses import replace

import pytest

from adlab.engine.compiler import compile_run
from adlab.engine.ports import CheckAnswer, HostIdentity, Pin, ScenarioAnswers, VmFacts
from adlab.models import FamilyDefinition, Installation, ScenarioManifest
from adlab.preflight import Verdict
from adlab.validation.curriculum import check_documents, check_scenario
from adlab.validation.gates import (
    MAX_CLOCK_DRIFT_SECONDS,
    Gate,
    GateResult,
    check_contract,
    check_identity,
    check_infrastructure,
    find_blockers,
)
from tests.conftest import VALID_FAMILY, VALID_INSTALLATION, VALID_MANIFEST

USERS = ("ana.silva", "bruno.costa")


@pytest.fixture
def run():
    return compile_run(
        "lab-local-01-0001",
        ScenarioManifest.model_validate(VALID_MANIFEST),
        FamilyDefinition.model_validate(VALID_FAMILY),
        Installation.model_validate(VALID_INSTALLATION),
    )


@pytest.fixture
def vms(run):
    """The run's VMs as they should be found."""
    return {
        vm.name: VmFacts(
            ref=f"qemu/{vm.vm_id}",
            running=True,
            cores=vm.cores,
            memory_mb=vm.memory_mb,
            disk_gb=vm.disk_gb,
            networks=(f"vmbr1/{vm.vlan_id}",),
        )
        for vm in run.vms
    }


@pytest.fixture
def hosts(run):
    """The run's hosts as they should answer."""
    member = HostIdentity(
        domain=run.dns_domain,
        domain_addresses=tuple(str(address) for address in run.dns_servers),
        domain_controllers=(f"dc01.{run.dns_domain}",),
        clock_offset_seconds=0.02,
        secure_channel=True,
    )
    controller = replace(
        member,
        secure_channel=None,
        failed_dcdiag=(),
        users=USERS,
        assessor_logs_on=True,
        assessor_groups=("SG-EXTERNAL",),
    )
    return {"dc01": controller, "app01": member, "ws01": member}


def verdicts(results):
    return {result.id: result.verdict for result in results}


def find(results, check):
    return next(result for result in results if result.id == check)


# ── blocking ────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("verdict", "blocks"),
    [
        (Verdict.PASS, False),
        (Verdict.WARN, False),
        (Verdict.FAIL, True),
        (Verdict.UNKNOWN, True),
    ],
)
def test_not_knowing_blocks_like_failing(verdict, blocks):
    result = GateResult(gate=Gate.G1, id="vms", verdict=verdict, evidence="")

    assert bool(find_blockers([result])) is blocks


def test_evidence_from_a_host_cannot_control_the_terminal():
    result = GateResult(gate=Gate.G3, id="dns", verdict=Verdict.FAIL, evidence="a\x1b[2J\r\nb")

    assert result.evidence == "a [2J b"


# ── G0 ──────────────────────────────────────────────────────────────────────────────────


def test_contract_passes_with_valid_files_and_installed_pins(run):
    results = check_contract(run, (), (Pin("microsoft.ad", "1.12.1", "1.12.1"),))

    assert {result.gate for result in results} == {Gate.G0}
    assert verdicts(results) == dict.fromkeys(("schema", "versions", "capacity"), Verdict.PASS)
    assert "8.5 of 10.1 GB on pve01" in find(results, "capacity").evidence


def test_contract_fails_with_an_invalid_file(run):
    results = check_contract(run, ("manifest.yaml: seed: missing",), ())

    assert find(results, "schema").verdict is Verdict.FAIL
    assert "manifest.yaml: seed: missing" in find(results, "schema").evidence


@pytest.mark.parametrize(
    ("pin", "evidence"),
    [
        (Pin("microsoft.ad", "1.12.1", "1.11.0"), "microsoft.ad 1.11.0, not 1.12.1"),
        (Pin("microsoft.ad", "1.12.1", None), "microsoft.ad 1.12.1 is not installed"),
        (Pin("microsoft.ad", ">=1.6.0", "1.12.1"), "microsoft.ad is not pinned (>=1.6.0)"),
    ],
)
def test_contract_fails_when_a_version_is_not_the_pinned_one(run, pin, evidence):
    result = find(check_contract(run, (), (pin,)), "versions")

    assert result.verdict is Verdict.FAIL
    assert evidence in result.evidence


def test_no_pin_at_all_is_unknown(run):
    assert find(check_contract(run, (), ()), "versions").verdict is Verdict.UNKNOWN


# ── G1 ──────────────────────────────────────────────────────────────────────────────────


def test_infrastructure_passes_when_the_vms_are_the_defined_ones(run, vms):
    results = check_infrastructure(run, vms.values())

    assert {result.gate for result in results} == {Gate.G1}
    assert verdicts(results) == dict.fromkeys(("vms", "hardware", "networks"), Verdict.PASS)


def test_missing_vm_fails(run, vms):
    del vms["ws01"]

    result = find(check_infrastructure(run, vms.values()), "vms")

    assert result.verdict is Verdict.FAIL
    assert "ws01 (qemu/1003) is missing" in result.evidence


def test_nobody_vouches_for_the_hardware_of_a_missing_vm(run, vms):
    del vms["ws01"]

    results = verdicts(check_infrastructure(run, vms.values()))

    assert {results["hardware"], results["networks"]} == {Verdict.UNKNOWN}


def test_stopped_vm_fails(run, vms):
    vms["app01"] = replace(vms["app01"], running=False)

    result = find(check_infrastructure(run, vms.values()), "vms")

    assert result.verdict is Verdict.FAIL
    assert "app01 (qemu/1002) is not running" in result.evidence


def test_anything_else_with_the_runs_tag_fails(run, vms):
    vms["stray"] = replace(vms["app01"], ref="qemu/1009")

    result = find(check_infrastructure(run, vms.values()), "vms")

    assert result.verdict is Verdict.FAIL
    assert "qemu/1009 carries the run's tag" in result.evidence


@pytest.mark.parametrize(
    "change", [{"cores": 1}, {"memory_mb": 1024}, {"disk_gb": 40}, {"disk_gb": None}]
)
def test_vm_smaller_than_defined_fails(run, vms, change):
    vms["dc01"] = replace(vms["dc01"], **change)

    result = find(check_infrastructure(run, vms.values()), "hardware")

    assert result.verdict is Verdict.FAIL
    assert "dc01" in result.evidence


def test_template_disk_larger_than_the_definition_is_fine(run, vms):
    vms["dc01"] = replace(vms["dc01"], disk_gb=64)

    assert find(check_infrastructure(run, vms.values()), "hardware").verdict is Verdict.PASS


@pytest.mark.parametrize(
    "networks",
    [
        pytest.param((), id="no-nic"),
        pytest.param(("vmbr1/20",), id="another-segment"),
        pytest.param(("vmbr1",), id="no-vlan"),
        pytest.param(("vmbr0/30",), id="management-bridge"),
        pytest.param(("vmbr1/30", "vmbr0"), id="second-nic"),
    ],
)
def test_vm_wired_anywhere_else_fails(run, vms, networks):
    vms["dc01"] = replace(vms["dc01"], networks=networks)

    result = find(check_infrastructure(run, vms.values()), "networks")

    assert result.verdict is Verdict.FAIL
    assert "dc01" in result.evidence


# ── G3 ──────────────────────────────────────────────────────────────────────────────────


def test_identity_passes_on_a_healthy_domain(run, hosts):
    results = check_identity(run, USERS, hosts)

    assert {result.gate for result in results} == {Gate.G3}
    checks = ("dns", "time", "directory", "membership", "identities", "assessor")
    assert verdicts(results) == dict.fromkeys(checks, Verdict.PASS)


@pytest.mark.parametrize(
    ("host", "change", "check"),
    [
        ("ws01", {"domain_addresses": ("10.29.30.99",)}, "dns"),
        ("ws01", {"domain_addresses": ()}, "dns"),
        ("app01", {"domain_controllers": ()}, "dns"),
        ("app01", {"clock_offset_seconds": -(MAX_CLOCK_DRIFT_SECONDS + 1)}, "time"),
        ("dc01", {"failed_dcdiag": ("Advertising",)}, "directory"),
        ("app01", {"domain": "WORKGROUP"}, "membership"),
        ("app01", {"secure_channel": False}, "membership"),
        ("dc01", {"users": USERS[:1]}, "identities"),
        ("dc01", {"assessor_logs_on": False}, "assessor"),
        ("dc01", {"assessor_groups": ("Domain Users", "SG-EXTERNAL")}, "assessor"),
        ("dc01", {"assessor_groups": ()}, "assessor"),
    ],
)
def test_identity_problem_fails_only_its_own_check(run, hosts, host, change, check):
    hosts[host] = replace(hosts[host], **change)

    results = check_identity(run, USERS, hosts)

    assert {r.id for r in results if r.verdict is not Verdict.PASS} == {check}
    assert find(results, check).verdict is Verdict.FAIL


@pytest.mark.parametrize(
    ("host", "change", "check"),
    [
        ("app01", {"clock_offset_seconds": None}, "time"),
        ("dc01", {"failed_dcdiag": None}, "directory"),
        ("app01", {"secure_channel": None}, "membership"),
        ("dc01", {"users": None}, "identities"),
        ("dc01", {"assessor_logs_on": None}, "assessor"),
        ("dc01", {"assessor_groups": None}, "assessor"),
    ],
)
def test_what_a_host_did_not_say_is_unknown(run, hosts, host, change, check):
    hosts[host] = replace(hosts[host], **change)

    assert find(check_identity(run, USERS, hosts), check).verdict is Verdict.UNKNOWN


def test_host_that_did_not_answer_is_unknown(run, hosts):
    del hosts["ws01"]

    results = verdicts(check_identity(run, USERS, hosts))

    assert results["dns"] is results["time"] is results["membership"] is Verdict.UNKNOWN


def test_known_failure_is_not_hidden_by_an_unknown(run, hosts):
    del hosts["ws01"]
    hosts["app01"] = replace(hosts["app01"], domain="WORKGROUP")

    result = find(check_identity(run, USERS, hosts), "membership")

    assert result.verdict is Verdict.FAIL
    assert "app01" in result.evidence
    assert "ws01" in result.evidence


def test_event_log_tests_say_nothing_about_a_fresh_directory(run, hosts):
    hosts["dc01"] = replace(hosts["dc01"], failed_dcdiag=("DFSREvent", "SystemLog"))

    assert find(check_identity(run, USERS, hosts), "directory").verdict is Verdict.PASS


def test_user_added_by_the_exercise_is_not_a_problem(run, hosts):
    hosts["dc01"] = replace(hosts["dc01"], users=(*USERS, "svc-web"))

    assert find(check_identity(run, USERS, hosts), "identities").verdict is Verdict.PASS


# ── G4 and G5 ───────────────────────────────────────────────────────────────────────────

WORKS = CheckAnswer(passed=True, evidence="it works")


def test_scenario_passes_when_its_own_checks_did():
    results = check_scenario(ScenarioAnswers({"application": WORKS}, {"artifact": WORKS}))

    assert [(result.gate, result.id) for result in results] == [
        (Gate.G4, "application"),
        (Gate.G5, "artifact"),
    ]
    assert set(verdicts(results).values()) == {Verdict.PASS}
    assert find(results, "application").evidence == "it works"


@pytest.mark.parametrize(
    ("passed", "verdict"), [(False, Verdict.FAIL), (None, Verdict.UNKNOWN)], ids=["no", "unknown"]
)
def test_scenario_check_that_did_not_pass_blocks(passed, verdict):
    answer = CheckAnswer(passed=passed, evidence="HTTP 500")

    results = check_scenario(ScenarioAnswers({"application": answer}, {"artifact": WORKS}))

    assert find(results, "application").verdict is verdict
    assert find(results, "application").evidence == "HTTP 500"
    assert find(results, "artifact").verdict is Verdict.PASS


@pytest.mark.parametrize(
    ("answers", "gate"),
    [
        (ScenarioAnswers({}, {"artifact": WORKS}), Gate.G4),
        (ScenarioAnswers({"application": WORKS}, {}), Gate.G5),
    ],
    ids=["services", "curriculum"],
)
def test_gate_that_checked_nothing_is_unknown(answers, gate):
    blockers = find_blockers(check_scenario(answers))

    assert [(result.gate, result.verdict) for result in blockers] == [(gate, Verdict.UNKNOWN)]


CONTRACT = """
schema_version: 1
family: AD-01
client: {name: A company, contact: Somebody, context: They ask.}
questions: [{id: Q1, text: Which one}, {id: Q2, text: How}]
guidance: {theme: Something, references: [a text]}
blind:
  client: {name: A company, contact: Somebody, context: They ask.}
  questions: [{id: Q1, text: What}, {id: Q2, text: Why}, {id: Q3, text: And now}]
scope:
  in_scope: {networks: [LAB-IDENTITY, LAB-SERVER, LAB-CLIENT], hosts: [dc01, app01, ws01]}
  out_of_scope: [the rest]
access: [an account]
window: {duration_minutes: 150}
prohibited: [damage]
authentication: [three tries]
stop_conditions: [damage]
evidence: {retention_days: 90}
"""


def check_texts(run, briefing="Assess the exposure.", contract=CONTRACT, secrets=("Hunter2",)):
    documents = {"briefing.md": briefing, "engagement.yaml": contract}
    return check_documents(run, documents, lambda text: any(secret in text for secret in secrets))


def test_documents_pass_when_they_match_the_run_and_hold_no_secret(run):
    results = check_texts(run)

    assert verdicts(results) == {"sanitized": Verdict.PASS, "contract": Verdict.PASS}
    assert {result.gate for result in results} == {Gate.G5}


def test_secret_of_the_run_in_a_document_fails_without_being_quoted(run):
    result = find(check_texts(run, briefing="Log on with Hunter2."), "sanitized")

    assert result.verdict is Verdict.FAIL
    assert "briefing.md" in result.evidence
    assert "Hunter2" not in result.evidence


@pytest.mark.parametrize(
    "text",
    [
        "the password is: Winter-1234",
        "PASSWORD=Winter-1234",
        "-----BEGIN ED25519 PRIVATE KEY-----",
        "$krb5tgs$23$*svc",
        "0123456789abcdef" * 2,
    ],
    ids=["password", "assignment", "private-key", "ticket", "hash"],
)
def test_text_that_looks_like_a_secret_fails(run, text):
    result = find(check_texts(run, briefing=f"See:\n{text}\n"), "sanitized")

    assert result.verdict is Verdict.FAIL
    assert result.evidence == "briefing.md, line 2, looks like it holds a secret"


@pytest.mark.parametrize(
    ("before", "after", "evidence"),
    [
        ("family: AD-01", "family: AD-03", "it is about AD-03"),
        (", ws01]", ", ws01, fs01]", "fs01 is in scope and not in the run"),
        (", ws01]", "]", "ws01 is in the run and not in scope"),
        ("LAB-SERVER, ", "", "LAB-SERVER is in the run and not in scope"),
        (", {id: Q2, text: How}", "", "it asks 1 question, not 2 to 4"),
        (", {id: Q2, text: Why}, {id: Q3, text: And now}", "", "it asks 1 question, not 2 to 4"),
    ],
    ids=["family", "extra-host", "missing-host", "missing-network", "questions", "blind"],
)
def test_contract_about_another_run_fails(run, before, after, evidence):
    result = find(check_texts(run, contract=CONTRACT.replace(before, after)), "contract")

    assert result.verdict is Verdict.FAIL
    assert evidence in result.evidence


@pytest.mark.parametrize("contract", ["", "scope: [", "family: AD-01"])
def test_unreadable_contract_fails(run, contract):
    assert find(check_texts(run, contract=contract), "contract").verdict is Verdict.FAIL
