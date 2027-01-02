"""Unit tests for the seed-driven synthetic identities and the use case that writes them."""

import json
import re
import stat

import pytest
from typer.testing import CliRunner

from adlab.cli.main import EXIT_ERROR, app
from adlab.engine.identities import (
    DEPARTMENTS,
    SAM_MAX,
    generate,
    list_administration,
    list_life_cycle,
)
from adlab.engine.runs import SECRETS_DIR
from adlab.errors import ManifestError
from adlab.service.identities import (
    IDENTITIES_FILE,
    PASSWORDS_FILE,
    PROGRAM_PASSWORD_LENGTH,
    write_identities,
)
from adlab.service.run_secrets import PASSWORD_LENGTH, load_passwords

runner = CliRunner()


def test_the_same_seed_gives_the_same_people():
    assert generate(82914, 25, "polaris.test") == generate(82914, 25, "polaris.test")


def test_another_seed_gives_other_people():
    assert generate(82914, 25, "polaris.test")["users"] != generate(1, 25, "polaris.test")["users"]


def test_ad01_first_user_is_pinned():
    # A changed derivation would silently change every existing run's directory.
    first = generate(82914, 25, "polaris.test")["users"][0]
    assert (first["sam"], first["department"], first["title"]) == (
        "ateixeira",
        "Information Technology",
        "Help Desk Technician",
    )


def test_users_are_unique_and_well_formed():
    org = generate(82914, 200, "polaris.test")
    users = org["users"]
    assert len(users) == 200
    assert len({u["sam"] for u in users}) == 200
    assert len({(u["given_name"], u["surname"]) for u in users}) == 200
    assert all(len(u["sam"]) <= SAM_MAX and u["sam"].isascii() for u in users)
    assert all(u["upn"] == f"{u['sam']}@polaris.test" for u in users)
    titles = {d.name: d.titles for d in DEPARTMENTS}
    assert all(u["title"] in titles[u["department"]] for u in users)


def test_the_organization_describes_itself():
    org = generate(7, 3, "helios.test")
    assert org["company"] == "Helios"
    assert org["user_count"] == 3
    assert [d["group"] for d in org["departments"]] == [d.group for d in DEPARTMENTS]


def test_students_account_belongs_to_nobody_in_the_company():
    org = generate(82914, 200, "polaris.test")

    assert org["assessor"] == {
        "sam": "assessor",
        "display_name": "External Assessor",
        "upn": "assessor@polaris.test",
        "group": "SG-EXTERNAL",
    }
    assert "assessor" not in [user["sam"] for user in org["users"]]
    assert "SG-EXTERNAL" not in [department["group"] for department in org["departments"]]


def test_accounts_of_the_stations_are_nobodys_and_of_no_department():
    org = generate(82914, 200, "polaris.test")
    background = org["background"]
    names = [account["sam"] for account in (*background["stations"], *background["forgotten"])]

    assert background["group"] not in [department["group"] for department in org["departments"]]
    assert background["group"] != org["assessor"]["group"]
    assert not set(names) & {*(user["sam"] for user in org["users"]), org["assessor"]["sam"]}
    assert len(names) == len(set(names))
    assert all(len(name) <= SAM_MAX for name in names)
    assert len(background["forgotten"]) in {1, 2}


def test_stations_work_at_times_of_their_seed():
    def times(seed):
        stations = generate(seed, 5, "polaris.test")["background"]["stations"]
        return [(station["first_minute"], station["every_minutes"]) for station in stations]

    assert times(82914) == times(82914)
    assert len({tuple(times(seed)) for seed in range(20)}) == 20
    # Often enough to be seen in an engagement, and never so often that it costs something.
    assert all(7 <= every <= 29 and first < every for first, every in times(82914))


@pytest.mark.parametrize("seed", [1, 50923, 829_140_517_263])
def test_accounts_of_the_life_cycle_are_nobodys_who_works_there(seed):
    org = generate(seed, 30, "nimbus.test")
    names = [account["sam"] for account in list_life_cycle(org)]
    people = [*org["users"], *(org["life_cycle"][kind][0] for kind in ("departed", "returning"))]
    background = org["background"]
    others = [*org["users"], org["assessor"], *background["stations"], *background["forgotten"]]

    assert len(names) == len(set(names))
    assert not {name.lower() for name in names} & {account["sam"].lower() for account in others}
    assert all(len(name) <= SAM_MAX for name in names)
    assert len({person["display_name"] for person in people}) == len(people)


@pytest.mark.parametrize("seed", [1, 50923, 829_140_517_263])
def test_every_account_without_a_person_has_an_owner_who_works_there(seed):
    org = generate(seed, 30, "nimbus.test")
    staff = {user["sam"] for user in org["users"]}
    cycle = org["life_cycle"]

    owners = [account["owner"] for account in (*cycle["programs"], cycle["emergency"])]

    assert set(owners) <= staff
    assert cycle["absent"] in staff - set(owners)


def test_somebody_who_left_planned_the_work_of_the_others():
    cycle = generate(50923, 30, "nimbus.test")["life_cycle"]

    assert cycle["departed"][0]["department"] == "Operations"
    days = [account["left"] for account in cycle["departed"]]
    assert all(re.fullmatch(r"\d\d-\d\d", day) for day in days)
    assert len(set(days)) == len(days)


def test_a_company_of_one_has_a_life_cycle_too():
    org = generate(1, 1, "nimbus.test")

    assert org["life_cycle"]["emergency"]["owner"] == org["users"][0]["sam"]


@pytest.mark.parametrize("seed", [1, 73106, 829_140_517_263])
def test_whoever_looks_after_the_directory_has_a_second_account(seed):
    org = generate(seed, 30, "procyon.test")
    staff = {user["sam"]: user for user in org["users"]}
    accounts = list_administration(org)
    people = [account["person"] for account in accounts]

    assert len(accounts) == len(set(people)) == 3
    assert set(people) <= set(staff)
    assert not {account["sam"] for account in accounts} & set(staff)
    assert all(len(account["sam"]) <= SAM_MAX for account in accounts)


def test_help_desk_is_two_technicians_if_the_company_has_them():
    org = generate(73106, 30, "procyon.test")
    staff = {user["sam"]: user for user in org["users"]}

    desk = [staff[account["person"]] for account in org["administration"]["help_desk"]]

    assert [person["department"] for person in desk] == ["Information Technology"] * 2


def test_a_company_of_one_is_administered_too():
    org = generate(1, 1, "procyon.test")

    people = {account["person"] for account in list_administration(org)}

    assert people == {org["users"][0]["sam"]}


@pytest.mark.parametrize("seed", [1, 57340, 829_140_517_263])
def test_every_program_older_than_the_domain_has_an_owner_who_works_there(seed):
    org = generate(seed, 30, "cygnus.test")
    staff = {user["sam"]: user["department"] for user in org["users"]}

    assert [program["sam"] for program in org["programs"]] == ["svc-nightcopy", "plotter"]
    for program in org["programs"]:
        assert program["sam"] not in staff
        assert staff[program["owner"]] == program["department"]


def test_more_users_than_names_still_get_unique_names():
    users = generate(5, 2500, "polaris.test")["users"]
    assert len({(u["given_name"], u["surname"]) for u in users}) == 2500


@pytest.mark.parametrize(("seed", "count"), [(-1, 5), (5, 0)])
def test_bad_input_is_refused(seed, count):
    with pytest.raises(ValueError, match="seed must be non-negative"):
        generate(seed, count, "polaris.test")


def test_write_identities_keeps_passwords_across_reruns(tmp_path, write_manifest, valid_manifest):
    manifest = write_manifest(valid_manifest)
    first = write_identities(manifest, tmp_path)
    passwords = first.passwords_path.read_text()
    second = write_identities(manifest, tmp_path)

    org = json.loads(first.identities_path.read_text())
    background = org["background"]
    others = [*background["stations"], *background["forgotten"], "student"]
    others += [*list_life_cycle(org), *list_administration(org), *org["programs"]]
    assert first.new_passwords == first.users + len(others)
    assert second.new_passwords == 0
    assert first.passwords_path == tmp_path / SECRETS_DIR / PASSWORDS_FILE
    assert first.passwords_path.read_text() == passwords
    for path in (first.identities_path, first.passwords_path):
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    data = json.loads((tmp_path / IDENTITIES_FILE).read_text())
    assert "password" not in json.dumps(data).lower()
    assert passwords.count("!unsafe") == first.new_passwords


def test_write_identities_adds_passwords_for_new_users(tmp_path, write_manifest, valid_manifest):
    write_identities(write_manifest(valid_manifest), tmp_path)
    bigger = {**valid_manifest, "identity": {**valid_manifest["identity"], "user_count": 30}}
    result = write_identities(write_manifest(bigger, name="bigger.yaml"), tmp_path)

    assert result.new_passwords == 30 - valid_manifest["identity"]["user_count"]


def test_programs_get_longer_passwords_than_people(tmp_path, write_manifest, valid_manifest):
    result = write_identities(write_manifest(valid_manifest), tmp_path)
    org = json.loads(result.identities_path.read_text())
    passwords = load_passwords(result.passwords_path, "adlab_identity_passwords")
    programs = {account["sam"] for account in (*org["life_cycle"]["programs"], *org["programs"])}

    lengths = {name: len(password) for name, password in passwords.items()}

    assert {lengths.pop(name) for name in programs} == {PROGRAM_PASSWORD_LENGTH}
    assert set(lengths.values()) == {PASSWORD_LENGTH}


def test_write_identities_rejects_a_bad_manifest(tmp_path):
    bad = tmp_path / "manifest.yaml"
    bad.write_text("scenario: [not, a, manifest]\n")
    with pytest.raises(ManifestError, match=r"cannot read .*manifest\.yaml"):
        write_identities(bad, tmp_path)


def test_cli_writes_identities(tmp_path, write_manifest, valid_manifest):
    result = runner.invoke(
        app, ["identities", str(write_manifest(valid_manifest)), "--out", str(tmp_path)]
    )

    assert result.exit_code == 0, result.output
    assert "identities for" in result.output
    assert (tmp_path / IDENTITIES_FILE).exists()


def test_cli_needs_an_existing_directory(tmp_path, write_manifest, valid_manifest):
    missing = tmp_path / "nope"
    result = runner.invoke(
        app, ["identities", str(write_manifest(valid_manifest)), "--out", str(missing)]
    )

    assert result.exit_code == EXIT_ERROR


def test_cli_reports_a_bad_manifest(tmp_path):
    bad = tmp_path / "manifest.yaml"
    bad.write_text("not: valid\n")
    result = runner.invoke(app, ["identities", str(bad), "--out", str(tmp_path)])

    assert result.exit_code == EXIT_ERROR
