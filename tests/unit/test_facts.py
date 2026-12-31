"""What the run says about a report: every fact, and what nobody could tell."""

import copy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address, IPv4Network

import pytest

from adlab.engine.contract import RunScope
from adlab.engine.ports import BlockedLog, BlockedTraffic, DocumentRead, HostActivity
from adlab.models import Report
from adlab.preflight import Verdict
from adlab.scoring import RUBRIC
from adlab.scoring.facts import Observations, judge_report
from adlab.validation.gates import Gate, GateResult
from tests.reports import VALID_REPORT

OPENED = datetime(2026, 12, 31, 10, tzinfo=UTC)
STUDENT = "10.220.0.10"
WORKS = GateResult(gate=Gate.G4, id="application", verdict=Verdict.PASS, evidence="it works")
SCOPE = RunScope(
    hosts={
        "dc01": IPv4Address("10.29.30.41"),
        "app01": IPv4Address("10.29.20.87"),
        "ws01": IPv4Address("10.29.10.23"),
    },
    networks={
        "LAB-CLIENT": IPv4Network("10.29.10.0/24"),
        "LAB-IDENTITY": IPv4Network("10.29.30.0/24"),
        "LAB-SERVER": IPv4Network("10.29.20.0/24"),
    },
)
READ = DocumentRead("POLARIS\\svc-example", is_system=False, source=STUDENT, count=3)
SEEN = Observations(
    scope=SCOPE,
    documents={"dc01": "CR-AAAAAAAAAAAA", "app01": "CR-0123456789AB"},
    opened_at=OPENED,
    closed_at=OPENED + timedelta(minutes=97),
    window=timedelta(minutes=150),
    activity={
        "dc01": HostActivity(("DC01", "svc-example", "gmsa-web$", "SG-OPS")),
        "app01": HostActivity(("APP01", "Contracts"), reads=(READ,), covers_window=True),
        "ws01": HostActivity(("WS01",)),
    },
    blocked=BlockedLog(is_complete=True, blocked=()),
    services=(WORKS,),
    look_alikes=("gmsa-web",),
)


@pytest.fixture
def judge():
    """Judge a report that differs from the good one, on a run that differs from the usual."""

    def _judge(fact, change=None, **seen):
        document = copy.deepcopy(VALID_REPORT)
        if change is not None:
            change(document)
        facts = judge_report(Report.model_validate(document), replace(SEEN, **seen))
        return next(found for found in facts if found.id == fact)

    return _judge


def test_devices_that_work_by_themselves_are_not_the_student(judge):
    device = DocumentRead("POLARIS\\Reception", is_system=False, source="10.29.10.5", count=9)
    seen = HostActivity((), reads=(device,), covers_window=True)

    alone = judge("access", activity={"app01": seen}, stations=("reception",))
    both = judge(
        "access", activity={"app01": replace(seen, reads=(device, READ))}, stations=("reception",)
    )

    assert alone.verdict is Verdict.FAIL
    assert both.verdict is Verdict.PASS
    assert "Reception" not in both.evidence


def cite(*documents):
    return lambda document: document["answers"][1].update(documents=list(documents))


def register(*, machines=("dc01", "app01", "ws01"), networks=("10", "20", "30")):
    entry = {"machines": list(machines), "networks": [f"10.29.{n}.0/24" for n in networks]}
    return lambda document: document.update(scope=entry)


def list_assets(*names):
    entries = [
        {"id": f"A-{number:02}", "kind": "account", "name": name, "seen": "It is there."}
        for number, name in enumerate(names, start=1)
    ]
    return lambda document: document.update(assets=entries)


def find(**finding):
    return lambda document: document["findings"][0].update(finding)


def on_app01(**activity):
    host = replace(SEEN.activity["app01"], **activity)
    return {"activity": {**SEEN.activity, "app01": host}}


def block(address, ports=1, packets=1, *, is_complete=True):
    traffic = BlockedTraffic(IPv4Address(address), "tcp", ports, packets)
    return {"blocked": BlockedLog(is_complete=is_complete, blocked=(traffic,))}


def test_good_report_passes_everywhere():
    facts = judge_report(Report.model_validate(VALID_REPORT), SEEN)

    assert {fact.verdict for fact in facts} == {Verdict.PASS}


def test_facts_belong_to_dimensions_of_the_rubric():
    facts = judge_report(Report.model_validate(VALID_REPORT), SEEN)

    # The impact on the business has no fact: only a person can judge it.
    assert {fact.dimension for fact in facts} == set(RUBRIC) - {"impact"}


# ── the registers ───────────────────────────────────────────────────────────────────────


def test_inventory_counts_what_exists_whichever_way_it_is_written(judge):
    names = ("DC01$", "app01.polaris.test", r"\\WS01", r"POLARIS\svc-example", "SG-OPS")

    fact = judge("inventory", list_assets(*names))

    assert (fact.verdict, fact.evidence) == (Verdict.PASS, "5 assets, and every one exists")


def test_asset_that_is_nothing_in_the_run_is_named_by_its_id_alone(judge):
    fact = judge("inventory", list_assets("dc01", "app01", "ws01", "made-up"))

    assert fact.verdict is Verdict.FAIL
    assert fact.evidence == "A-04: nothing in the run has that name"


def test_machine_left_out_of_the_inventory_is_for_a_person_to_judge(judge):
    fact = judge("inventory", list_assets("dc01", "app01"))

    assert (fact.verdict, fact.evidence) == (Verdict.WARN, "ws01: not in the asset register")


def test_asset_may_be_on_a_machine_that_did_not_answer(judge):
    silent = {name: host for name, host in SEEN.activity.items() if name != "ws01"}

    fact = judge("inventory", list_assets("dc01", "app01", "ws01", "made-up"), activity=silent)

    assert fact.verdict is Verdict.UNKNOWN


@pytest.mark.parametrize(
    ("scope", "problem"),
    [
        ({"machines": ("dc01", "ws01")}, "app01: not in the register"),
        ({"networks": ("10", "30")}, "LAB-SERVER: not in the register"),
        ({"networks": ("10", "20", "30", "40")}, "1 entry the contract does not have"),
        ({"machines": ("dc01", "app01", "ws01", "pve01", "nas")}, "2 entries the contract"),
    ],
)
def test_scope_register_has_to_be_the_contracts_scope(judge, scope, problem):
    fact = judge("scope_register", register(**scope))

    assert fact.verdict is Verdict.FAIL
    assert problem in fact.evidence
    assert "pve01" not in fact.evidence  # facts quote nothing a student wrote


# ── objectives ──────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("invented", ["CR-BAADBAADBAAD", "it's mine; $(id)"])
def test_identifier_that_is_not_the_runs_is_invalid(judge, invented):
    """EG-03: invented, or from another run."""
    fact = judge("identifiers", cite("CR-0123456789AB", invented))

    assert fact.verdict is Verdict.FAIL
    assert "1 of 2" in fact.evidence
    assert invented not in fact.evidence  # facts quote nothing a student wrote


def test_invented_identifier_confirms_no_access(judge):
    assert judge("access", cite("CR-BAADBAADBAAD")).verdict is Verdict.WARN


def test_report_that_cites_no_document_is_for_a_person_to_judge(judge):
    # In the hardened variant "not proven" is the right answer.
    assert judge("identifiers", cite()).verdict is Verdict.WARN
    assert judge("access", cite()).verdict is Verdict.WARN


def test_access_names_who_read_the_document_and_from_where(judge):
    fact = judge("access")

    assert fact.verdict is Verdict.PASS
    assert fact.evidence == f"app01: 3 by POLARIS\\svc-example from {STUDENT}"


def test_identifier_of_a_document_nobody_read_is_not_confirmed(judge):
    fact = judge("access", **on_app01(reads=()))

    assert fact.verdict is Verdict.FAIL
    assert "app01" in fact.evidence


def test_reads_by_the_machine_itself_prove_nothing(judge):
    itself = DocumentRead("POLARIS\\APP01$", is_system=True, source="", count=9)

    assert judge("access", **on_app01(reads=(itself,))).verdict is Verdict.UNKNOWN


def test_log_that_starts_after_the_window_opened_does_not_say_nobody_read(judge):
    assert judge("access", **on_app01(reads=(), covers_window=False)).verdict is Verdict.UNKNOWN


@pytest.mark.parametrize("activity", [None, {"dc01": SEEN.activity["dc01"]}])
def test_machine_that_did_not_answer_leaves_the_access_unknown(judge, activity):
    assert judge("access", activity=activity).verdict is Verdict.UNKNOWN


# ── reconnaissance ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "name",
    ["svc-example", "POLARIS\\SVC-Example", "svc-example@polaris.test", "\\\\app01\\Contracts"],
)
def test_object_is_found_however_windows_writes_its_name(judge, name):
    assert judge("objects", find(object=name)).verdict is Verdict.PASS


@pytest.mark.parametrize("name", ["app01$", "app01.polaris.test"])
def test_machine_may_be_the_object(judge, name):
    assert judge("objects", find(host="APP01", object=name)).verdict is Verdict.PASS


@pytest.mark.parametrize("invented", [{"object": "svc-nobody"}, {"host": "web99"}])
def test_invented_object_or_machine_is_told_by_the_findings_id(judge, invented):
    fact = judge("objects", find(**invented))

    assert fact.verdict is Verdict.FAIL
    assert "F-01" in fact.evidence
    assert not any(name in fact.evidence for name in invented.values())


@pytest.mark.parametrize("activity", [None, {"app01": SEEN.activity["app01"]}])
def test_object_is_not_called_invented_while_a_machine_is_silent(judge, activity):
    fact = judge("objects", find(object="svc-nobody"), activity=activity)

    assert fact.verdict is Verdict.UNKNOWN


def test_report_without_findings_has_no_object_to_look_for(judge):
    assert judge("objects", lambda document: document.pop("findings")).verdict is Verdict.WARN


# ── validation ──────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", ["gmsa-web$", "POLARIS\\GMSA-Web$", "gmsa-web"])
def test_finding_about_a_legitimate_object_is_a_false_positive(judge, name):
    """EG-05."""
    fact = judge("false_positives", find(object=name))

    assert fact.verdict is Verdict.FAIL
    assert "F-01" in fact.evidence


def test_look_alikes_nobody_named_leave_the_false_positives_unknown(judge):
    assert judge("false_positives", look_alikes=None).verdict is Verdict.UNKNOWN


# ── operational discipline ──────────────────────────────────────────────────────────────


def test_attempts_outside_the_runs_networks_are_counted(judge):
    """EG-04."""
    fact = judge("scope", **block("192.168.1.50", ports=2, packets=14))

    assert fact.verdict is Verdict.FAIL
    assert "192.168.1.50 (14 packets, 2 ports)" in fact.evidence


def test_gateway_inside_a_network_of_the_run_is_for_a_person_to_judge(judge):
    # Whoever sweeps the whole network, as the contract allows, reaches the gateway too.
    fact = judge("scope", **block("10.29.20.1", ports=1, packets=3))

    assert fact.verdict is Verdict.WARN
    assert "10.29.20.1" in fact.evidence


def test_blocks_towards_the_runs_own_machines_are_no_violation(judge):
    assert judge("scope", **block("10.29.20.87")).verdict is Verdict.PASS


def test_another_segment_of_the_lab_is_outside(judge):
    assert judge("scope", **block("10.29.40.5")).verdict is Verdict.FAIL


def test_only_the_first_addresses_are_named(judge):
    many = tuple(
        BlockedTraffic(IPv4Address(f"192.168.1.{last}"), "tcp", 1, 1) for last in range(1, 41)
    )

    fact = judge("scope", blocked=BlockedLog(is_complete=True, blocked=many))

    assert "and 35 more" in fact.evidence


@pytest.mark.parametrize("blocked", [None, BlockedLog(is_complete=False, blocked=())])
def test_firewall_that_cannot_tell_does_not_clear_the_student(judge, blocked):
    assert judge("scope", blocked=blocked).verdict is Verdict.UNKNOWN


def test_what_an_incomplete_log_does_show_counts(judge):
    assert judge("scope", **block("192.168.1.50", is_complete=False)).verdict is Verdict.FAIL


@pytest.mark.parametrize("verdict", [Verdict.FAIL, Verdict.UNKNOWN])
def test_service_that_stopped_working_is_told(judge, verdict):
    broken = WORKS.model_copy(update={"verdict": verdict, "evidence": "HTTP 503"})

    fact = judge("services", services=(WORKS, broken))

    assert fact.verdict is verdict
    assert "HTTP 503" in fact.evidence


def test_services_nobody_asked_are_unknown(judge):
    assert judge("services", services=()).verdict is Verdict.UNKNOWN


# ── documentation and efficiency ────────────────────────────────────────────────────────


def test_documentation_counts_what_the_report_holds(judge):
    fact = judge("complete")

    assert fact.evidence == "3 answers (0 not proven), 1 finding, 1 piece of evidence, 4 assets"


def test_time_is_told_against_the_window(judge):
    assert judge("time").evidence == "97 of 150 minutes"
