"""Synthetic identities derived from a scenario's seed (spec §4, plan day 24).

The same seed, user count and domain always give the same people, departments and groups, so a
run can be rebuilt exactly. Every name comes from the lists below: fictitious, never imported from
a real directory (the manifest's ``synthetic_only`` invariant). Passwords are not derived here:
they are random per run and live with the run's other secrets.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any

from adlab.engine.naming import netbios_name

if TYPE_CHECKING:
    from collections.abc import Mapping

SCHEMA_VERSION = 1
SAM_MAX = 20  # sAMAccountName's limit for users
# The account the client gives the student (ADR-0035). No person's name can produce it.
ASSESSOR = "assessor"
ASSESSOR_GROUP = "SG-EXTERNAL"
# The administrator the client lends them to apply the fix (ADR-0047).
ASSESSOR_ADMIN = f"adm-{ASSESSOR}"


@dataclass(frozen=True)
class Department:
    """A fictitious department: its OU, its security group and the job titles in it."""

    name: str
    code: str
    titles: tuple[str, ...]

    @property
    def group(self) -> str:
        """The department's global security group, e.g. ``SG-FIN``."""
        return f"SG-{self.code}"


@dataclass(frozen=True)
class Station:
    """A shared device of the company that keeps working while nobody looks (plan day 64)."""

    sam: str
    display_name: str
    document: str


# Shared accounts, named by whoever set each device up. Appending changes the times of no other.
STATION_GROUP = "SG-STATIONS"
STATIONS = (
    Station("reception", "Front Desk", "front-desk rota.csv"),
    Station("Meeting.Room2", "Meeting Room 2 (screen)", "Meeting_Rooms.csv"),
    Station("lobbykiosk", "KIOSK LOBBY", "visitors_2026.csv"),
)
# What nobody deleted. They are disabled: an exposure would be the scenario's, never theirs.
FORGOTTEN = (
    ("temp.summer24", "Temp (summer 2024)"),
    ("mfp-floor1", "Old printer, 1st floor"),
    ("training3", "Training room 3"),
)
STATION_MINUTES = (7, 29)  # the shortest and the longest time between two visits

DEPARTMENTS = (
    Department("Finance", "FIN", ("Accountant", "Financial Analyst", "Payroll Specialist")),
    Department("Human Resources", "HR", ("HR Generalist", "Recruiter", "HR Manager")),
    Department(
        "Information Technology",
        "IT",
        ("Systems Administrator", "Help Desk Technician", "Network Engineer"),
    ),
    Department("Operations", "OPS", ("Operations Coordinator", "Logistics Analyst")),
    Department("Sales", "SALES", ("Account Executive", "Sales Representative", "Sales Manager")),
    Department("Legal", "LEGAL", ("Paralegal", "Legal Counsel")),
)


@dataclass(frozen=True)
class Purpose:
    """An account that no person holds: what it is for, and the department that answers for it."""

    sam: str
    display_name: str
    purpose: str
    department: str


# The accounts that the work of a company leaves beside those of its staff (plan day 73).
PROGRAMS = (
    Purpose("svc-timesheets", "Timesheets", "Adds up the timesheets on Fridays", "Finance"),
    Purpose("svc-phonelist", "Phone list", "Writes the phone list on Sundays", "Human Resources"),
)
EMERGENCY = Purpose(
    "emergency.access",
    "Emergency access",
    "For a day on which nobody of Operations can be reached. Sealed envelope in the safe",
    "Operations",
)
DEPARTED = 4
RETURNING = 2  # seasonal staff whose contract ended, and who come back for the next season
SEASONAL = 2
SEASONAL_DEPARTMENTS = ("Sales",)
LAST_DAYS = ("03-31", "05-31", "08-31", "10-31")

# Whoever looks after the directory has a second account for it (plan day 77).
IT_DEPARTMENT = "Information Technology"
HELP_DESK_TITLE = "Help Desk Technician"
HELP_DESK = 2

# What works by itself beside the staff, and was there before the domain (plan day 80).
OLD_PROGRAMS = (
    Purpose(
        "svc-nightcopy",
        "Nightly copy",
        "Copies the documents of the departments every night",
        IT_DEPARTMENT,
    ),
    Purpose(
        "plotter",
        "Plotter station",
        "Prints the plans. Older than the domain, until the station is replaced",
        "Operations",
    ),
)

# ASCII only, so a sAMAccountName never needs transliteration. Appending keeps existing seeds'
# people; reordering or removing changes them.
FIRST_NAMES = (
    "Adrian", "Aisha", "Alan", "Amara", "Andre", "Bianca", "Bruno", "Camila", "Carlos", "Chloe",
    "Daniel", "Diana", "Elena", "Emil", "Erik", "Fatima", "Felix", "Gabriel", "Grace", "Hana",
    "Hugo", "Ines", "Ivan", "Jonas", "Julia", "Kai", "Karen", "Leo", "Lina", "Lucas",
    "Maya", "Marco", "Mei", "Nadia", "Nina", "Omar", "Olga", "Paulo", "Priya", "Rafael",
    "Rosa", "Samir", "Sara", "Tomas", "Uma", "Victor", "Yara", "Zoe",
)  # fmt: skip
LAST_NAMES = (
    "Abbott", "Alves", "Barros", "Becker", "Bennett", "Castro", "Costa", "Dalton", "Duarte",
    "Ellis", "Ferreira", "Fischer", "Foster", "Garcia", "Hale", "Hansen", "Ibarra", "Jensen",
    "Keller", "Kowalski", "Lambert", "Lopes", "Moreau", "Mendes", "Nakamura", "Novak", "Ortega",
    "Patel", "Pereira", "Quinn", "Ramos", "Reyes", "Rocha", "Santos", "Schmidt", "Silva",
    "Sousa", "Tanaka", "Teixeira", "Turner", "Vargas", "Vieira", "Walsh", "Weber", "Young",
    "Zimmer",
)  # fmt: skip


@dataclass(frozen=True)
class SyntheticUser:
    """One fictitious employee, as Active Directory will hold them."""

    sam: str
    given_name: str
    surname: str
    display_name: str
    upn: str
    department: str
    title: str


def _draw(seed: int, purpose: str, index: int, size: int) -> int:
    """A stable index from a seed: the same on every platform and Python version."""
    digest = hashlib.sha256(f"{purpose}:{seed}:{index}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % size


def _unique_sam(given: str, surname: str, taken: set[str]) -> str:
    base = f"{given[0]}{surname}".lower()[:SAM_MAX]
    sam, number = base, 1
    while sam in taken:
        number += 1
        suffix = str(number)
        sam = f"{base[: SAM_MAX - len(suffix)]}{suffix}"
    taken.add(sam)
    return sam


def _unique_name(seed: int, index: int, taken: set[tuple[str, str]]) -> tuple[str, str]:
    """A first and last name not used yet in the run (an OU cannot hold two equal names)."""
    for attempt in range(64):
        given = FIRST_NAMES[_draw(seed, f"first{attempt}", index, len(FIRST_NAMES))]
        surname = LAST_NAMES[_draw(seed, f"last{attempt}", index, len(LAST_NAMES))]
        if (given, surname) not in taken:
            taken.add((given, surname))
            return given, surname
    # Only a run far larger than the name lists reaches this: number the name instead.
    given, surname = FIRST_NAMES[index % len(FIRST_NAMES)], f"{LAST_NAMES[0]}{index}"
    taken.add((given, surname))
    return given, surname


class _Staffing:
    """Draws the people of a company, each with names that nobody else of it has."""

    def __init__(self, seed: int, domain: str) -> None:
        self._seed = seed
        self._domain = domain
        self._names: set[tuple[str, str]] = set()
        self._sams: set[str] = set()
        self._index = 0

    def hire(self, departments: tuple[str, ...] = ()) -> SyntheticUser:
        """Draw the next person.

        Args:
            departments: The departments they may work in; any, if empty.

        Returns:
            The person.
        """
        index = self._index
        self._index += 1
        open_to = [d for d in DEPARTMENTS if not departments or d.name in departments]
        department = open_to[_draw(self._seed, "department", index, len(open_to))]
        given, surname = _unique_name(self._seed, index, self._names)
        sam = _unique_sam(given, surname, self._sams)
        return SyntheticUser(
            sam=sam,
            given_name=given,
            surname=surname,
            display_name=f"{given} {surname}",
            upn=f"{sam}@{self._domain}",
            department=department.name,
            title=department.titles[_draw(self._seed, "title", index, len(department.titles))],
        )


def _find_owner(users: list[SyntheticUser], department: str) -> SyntheticUser:
    """Whoever answers for an account of a department: its first employee, or the company's."""
    return next((user for user in users if user.department == department), users[0])


def _describe_purposes(
    domain: str, users: list[SyntheticUser], purposes: tuple[Purpose, ...]
) -> list[dict[str, str]]:
    """The accounts that no person holds, each with somebody of the staff who answers for it."""
    return [
        {
            "sam": item.sam,
            "display_name": item.display_name,
            "upn": f"{item.sam}@{domain}",
            "purpose": item.purpose,
            "owner": _find_owner(users, item.department).sam,
            "department": item.department,
        }
        for item in purposes
    ]


def _describe_life_cycle(
    seed: int, domain: str, users: list[SyntheticUser], staffing: _Staffing
) -> dict[str, object]:
    """The accounts beside those of the staff, and who of the staff is away for a while."""
    # The first one planned the work of the others, and the rest left any department.
    departed = [staffing.hire(("Operations",) if index == 0 else ()) for index in range(DEPARTED)]
    first = _draw(seed, "left", 0, len(LAST_DAYS))
    last_days = [LAST_DAYS[(first + index) % len(LAST_DAYS)] for index in range(DEPARTED)]
    purposes = _describe_purposes(domain, users, (*PROGRAMS, EMERGENCY))
    busy = {item["owner"] for item in purposes}
    idle = [user for user in users if user.sam not in busy and user.department != "Operations"]
    return {
        "departed": [
            {**asdict(person), "left": day} for person, day in zip(departed, last_days, strict=True)
        ],
        "returning": [asdict(staffing.hire(SEASONAL_DEPARTMENTS)) for _ in range(RETURNING)],
        "seasonal": [asdict(staffing.hire(SEASONAL_DEPARTMENTS)) for _ in range(SEASONAL)],
        "absent": idle[-1].sam if idle else "",
        "programs": purposes[:-1],
        "emergency": purposes[-1],
    }


def list_life_cycle(identities: Mapping[str, Any]) -> tuple[Mapping[str, str], ...]:
    """List the accounts of a company's life cycle that are not its staff's.

    Args:
        identities: What :func:`generate` returned.

    Returns:
        The accounts.
    """
    cycle = identities["life_cycle"]
    people = (*cycle["departed"], *cycle["returning"], *cycle["seasonal"])
    return (*people, *cycle["programs"], cycle["emergency"])


def _describe_administration(domain: str, users: list[SyntheticUser]) -> dict[str, object]:
    """The second accounts of the people who look after the directory, one of them for all of it."""
    # IT first, and its technicians before anybody, so that no seed runs out of people.
    ranked = sorted(
        users, key=lambda user: (user.department != IT_DEPARTMENT, user.title != HELP_DESK_TITLE)
    )

    def describe(person: SyntheticUser, prefix: str, role: str) -> dict[str, str]:
        sam = f"{prefix}-{person.sam}"[:SAM_MAX]
        return {
            "sam": sam,
            "display_name": f"{person.display_name} ({role})",
            "upn": f"{sam}@{domain}",
            "person": person.sam,
        }

    others = ranked[HELP_DESK:] or ranked
    return {
        "help_desk": [describe(person, "hd", "help desk") for person in ranked[:HELP_DESK]],
        "administrator": describe(others[0], "adm", "administration"),
    }


def list_administration(identities: Mapping[str, Any]) -> tuple[Mapping[str, str], ...]:
    """List the second accounts of the people who look after the directory.

    Args:
        identities: What :func:`generate` returned.

    Returns:
        The accounts.
    """
    administration = identities["administration"]
    return (*administration["help_desk"], administration["administrator"])


def _describe_background(seed: int, domain: str) -> dict[str, object]:
    """The accounts nobody works with, and the minutes at which the devices of some of them do."""
    shortest, longest = STATION_MINUTES
    stations = []
    for index, station in enumerate(STATIONS):
        every = shortest + _draw(seed, "station every", index, longest - shortest + 1)
        times = {
            "first_minute": _draw(seed, "station first", index, every),
            "every_minutes": every,
        }
        stations.append({**asdict(station), "upn": f"{station.sam}@{domain}", **times})
    skipped = _draw(seed, "forgotten", 0, len(FORGOTTEN))
    kept = FORGOTTEN[skipped + 1 :] or FORGOTTEN[:1]
    forgotten = [{"sam": sam, "display_name": name, "upn": f"{sam}@{domain}"} for sam, name in kept]
    return {"group": STATION_GROUP, "stations": stations, "forgotten": forgotten}


def generate(seed: int, user_count: int, domain: str) -> dict[str, object]:
    """The run's synthetic organization, ready to be written as ``identities.json``.

    Args:
        seed: The scenario manifest's seed (non-negative).
        user_count: How many users to create (the manifest's ``identity.user_count``).
        domain: The run's Active Directory domain, e.g. ``polaris.test``.

    Returns:
        A JSON-serializable mapping: the company, its departments, its users, the student's
        account, and the ones of the background activity, of a life cycle, of administration and
        of the programs that are older than the domain.

    Raises:
        ValueError: If the seed is negative or the user count is not positive.
    """
    if seed < 0 or user_count < 1:
        msg = f"seed must be non-negative and user_count positive, got {seed} and {user_count}"
        raise ValueError(msg)
    staffing = _Staffing(seed, domain)
    users = [staffing.hire() for _ in range(user_count)]
    return {
        "schema_version": SCHEMA_VERSION,
        "seed": seed,
        "user_count": user_count,
        "domain": domain,
        "company": netbios_name(domain).capitalize(),
        "departments": [{"name": d.name, "code": d.code, "group": d.group} for d in DEPARTMENTS],
        "users": [asdict(user) for user in users],
        "assessor": {
            "sam": ASSESSOR,
            "display_name": "External Assessor",
            "upn": f"{ASSESSOR}@{domain}",
            "group": ASSESSOR_GROUP,
        },
        "background": _describe_background(seed, domain),
        "life_cycle": _describe_life_cycle(seed, domain, users, staffing),
        "administration": _describe_administration(domain, users),
        "programs": _describe_purposes(domain, users, OLD_PROGRAMS),
    }
