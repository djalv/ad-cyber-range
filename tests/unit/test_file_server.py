"""The plan of a run's file server, for each business, and the folders AD-04 puts beside it."""

import csv
import io
import re

import jinja2
import pytest
import yaml

from adlab.engine.identities import (
    ASSESSOR_GROUP,
    DEPARTMENTS,
    OLD_PROGRAMS,
    STATION_GROUP,
    generate,
)
from adlab.settings import REPO_ROOT, SCENARIOS_DIR
from adlab.validation.curriculum import SECRET_SHAPES

ROLES = REPO_ROOT / "ansible" / "roles"
STAFF = {department.group for department in DEPARTMENTS}
PROGRAMS = {program.sam for program in OLD_PROGRAMS}
# Principals that stand for everybody, or almost: a folder of one department never names them.
WIDE = re.compile(r"Everyone|Authenticated Users|Domain Users|BUILTIN\\Users", re.IGNORECASE)


def defaults_of(role):
    return yaml.safe_load((ROLES / role / "defaults/main.yml").read_text(encoding="utf-8"))


def tasks_of(role, name="*"):
    files = sorted((ROLES / role / "tasks").glob(f"{name}.yml"))
    return [task for path in files for task in yaml.safe_load(path.read_text(encoding="utf-8"))]


SERVER = defaults_of("file_server")
ARCHIVE = defaults_of("scenario_ad04")
BUSINESSES = SERVER["file_server_businesses"]
TARGETS = defaults_of("target_artifact")["target_artifact_documents"]
TARGET = TARGETS["document_server"]
# AD-04 is the family that puts folders beside the plan.
BESIDE = {"document_server": ARCHIVE["scenario_ad04_folders"]}
BESIDE_DOCUMENTS = {"document_server": ARCHIVE["scenario_ad04_documents"]}


def folders_of(business):
    readers = BUSINESSES[business].get("readers", [])
    common = [
        {**folder, "read": folder["read"] + readers}
        for folder in SERVER["file_server_common_folders"]
    ]
    return common + BUSINESSES[business]["folders"] + BESIDE.get(business, [])


def documents_of(business):
    own = BUSINESSES[business]["documents"] + BESIDE_DOCUMENTS.get(business, [])
    return SERVER["file_server_common_documents"] + own


# As Ansible renders them; a CSV file has nothing to escape.
TEMPLATES = jinja2.Environment(trim_blocks=True, autoescape=False)  # noqa: S701

each_business = pytest.mark.parametrize("business", BUSINESSES)
each_document = pytest.mark.parametrize(
    "document",
    [
        pytest.param(document, id=f"{business}-{document['file']}")
        for business in BUSINESSES
        for document in documents_of(business)
    ],
)


def render(document, seed):
    text = TEMPLATES.from_string(document["content"])
    organization = generate(seed, 30, "kepler.test")
    return text.render(file_server_org=organization)


def test_every_department_works_in_one_folder_of_its_own():
    owners = [folder["change"] for folder in SERVER["file_server_common_folders"]]

    assert sorted(owners) == sorted([group] for group in STAFF)


@each_business
def test_plan_gives_a_folder_to_some_departments_and_never_to_all(business):
    for folder in folders_of(business):
        audience = folder["read"] + folder["change"]

        assert set(audience) - PROGRAMS < STAFF
        assert len(audience) == len(set(audience)) > 0
        assert not {ASSESSOR_GROUP, STATION_GROUP} & set(audience)


@each_business
def test_no_program_opens_what_was_filed(business):
    folder = next(one for one in folders_of(business) if one["name"] == TARGETS[business]["share"])

    assert not PROGRAMS & {*folder["read"], *folder["change"]}


@each_business
def test_folders_have_different_names(business):
    names = [folder["name"].casefold() for folder in folders_of(business)]

    assert len(names) == len(set(names))


def test_role_names_nobody_wide_and_gives_full_control_to_administrators_alone():
    texts = [path.read_text(encoding="utf-8") for path in (ROLES / "file_server").rglob("*.yml")]
    full = [
        user
        for task in tasks_of("file_server")
        for user in task.get("vars", {}).get("file_server_administrators", [])
    ]

    assert [WIDE.findall(text) for text in texts] == [[]] * len(texts)
    assert full == [r"BUILTIN\Administrators", r"NT AUTHORITY\SYSTEM"]
    assert "".join(texts).count("FullControl") == 1


def test_permissions_are_set_before_the_documents_arrive():
    # Created in a finished folder, a document inherits what the plan gives it.
    steps = [
        task["ansible.builtin.include_tasks"]
        for task in tasks_of("file_server", "main")
        if "ansible.builtin.include_tasks" in task
    ]

    assert steps == ["groups.yml", "folders.yml", "shares.yml", "documents.yml"]


@each_business
def test_target_document_is_in_a_folder_of_the_plan(business):
    # Two roles describe its share: different words, and each run would undo what the other did.
    target = TARGETS[business]
    folder = next(one for one in folders_of(business) if one["name"] == target["share"])

    assert target["description"] == folder["description"]
    assert target["readers"] == f"FS-{folder['name']}-Read"
    assert folder["read"]
    assert folder["change"] == []


@each_business
def test_every_folder_has_something_to_read(business):
    filled = {document["folder"] for document in documents_of(business)}

    names = {folder["name"] for folder in folders_of(business)}

    assert names == filled | {TARGETS[business]["share"]}


@each_document
@pytest.mark.parametrize("seed", [1, 61874, 829_140_517_263])
def test_document_is_a_table_of_the_companys_own_people(document, seed):
    text = render(document, seed)
    rows = list(csv.reader(io.StringIO(text)))

    assert len(rows) > 1
    assert {len(row) for row in rows} == {len(rows[0])}
    assert render(document, seed) == text
    assert not SECRET_SHAPES.search(text)
    assert str(seed) not in text or seed == 1


def test_what_only_looks_open_is_named_for_the_report():
    # `adlab report` compares a finding's object with these names (EG-05).
    names = {folder["name"] for folder in ARCHIVE["scenario_ad04_folders"]}
    files = {document["file"] for document in ARCHIVE["scenario_ad04_documents"]}

    assert names | files < set(ARCHIVE["scenario_ad04_look_alikes"])
    assert TARGET["share"] not in ARCHIVE["scenario_ad04_look_alikes"]


@each_business
def test_every_business_is_the_file_server_of_a_family(business):
    families = [
        yaml.safe_load(path.read_text("utf-8")) for path in SCENARIOS_DIR.glob("AD-*/family.yaml")
    ]
    roles = {
        machine["role"]
        for family in families
        if "file_server" in family["phases"]
        for machine in family["vms"].values()
    }

    assert business in roles


def test_every_variant_says_what_it_leaves():
    # A variant that is not there has not said it, and gate G5 would answer UNKNOWN in the lab.
    family = yaml.safe_load((SCENARIOS_DIR / "AD-04-archive/family.yaml").read_text("utf-8"))

    assert set(family["variants"]) == set(ARCHIVE["scenario_ad04_variants"])
    assert ARCHIVE["scenario_ad04_variants"]["hardened"] == {"opens": {}, "folders": []}


def test_gate_and_retest_ask_the_same_question():
    playbooks = REPO_ROOT / "ansible/playbooks"
    texts = [(playbooks / f"{name}_ad04.yml").read_text("utf-8") for name in ("gate", "retest")]

    for text in texts:
        assert "../roles/file_server/tasks/ways.yml" in text
        assert "../roles/file_server/tasks/requests.yml" in text
