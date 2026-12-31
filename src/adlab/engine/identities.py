"""Synthetic identities derived from a scenario's seed (spec §4, plan day 24).

The same seed, user count and domain always give the same people, departments and groups, so a
run can be rebuilt exactly. Every name comes from the lists below: fictitious, never imported from
a real directory (the manifest's ``synthetic_only`` invariant). Passwords are not derived here:
they are random per run and live with the run's other secrets.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass

from adlab.engine.naming import netbios_name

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


def generate(seed: int, user_count: int, domain: str) -> dict[str, object]:
    """The run's synthetic organization, ready to be written as ``identities.json``.

    Args:
        seed: The scenario manifest's seed (non-negative).
        user_count: How many users to create (the manifest's ``identity.user_count``).
        domain: The run's Active Directory domain, e.g. ``polaris.test``.

    Returns:
        A JSON-serializable mapping: the company, its departments, its users and the student's
        account.

    Raises:
        ValueError: If the seed is negative or the user count is not positive.
    """
    if seed < 0 or user_count < 1:
        msg = f"seed must be non-negative and user_count positive, got {seed} and {user_count}"
        raise ValueError(msg)
    names: set[tuple[str, str]] = set()
    sams: set[str] = set()
    users = []
    for index in range(user_count):
        department = DEPARTMENTS[_draw(seed, "department", index, len(DEPARTMENTS))]
        given, surname = _unique_name(seed, index, names)
        sam = _unique_sam(given, surname, sams)
        title = department.titles[_draw(seed, "title", index, len(department.titles))]
        users.append(
            SyntheticUser(
                sam=sam,
                given_name=given,
                surname=surname,
                display_name=f"{given} {surname}",
                upn=f"{sam}@{domain}",
                department=department.name,
                title=title,
            )
        )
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
    }
