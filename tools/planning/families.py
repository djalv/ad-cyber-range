"""The scenario families of the plan: for each one, the study text, then the lab, then the training.

The order is the point: a family's study text is written before its lab, from a public design (the
topology, the briefing and the client's contract) that the lab then implements. Families are data;
the functions below turn one into its days. AD-01 is not here: its days come before the list.
"""

from dataclasses import dataclass

from tools.planning.model import BUILD, F10, F14, F16, F17, F19, F22, TRAINING, Task


@dataclass(frozen=True)
class Level:
    """What the families of one curriculum level share (specification §5.2).

    Attributes:
        name: The level's name.
        phase: The plan phase that builds it.
        milestone: The milestone code of its days.
        window: The engagement's window in hours.
        sessions: Days of engagement; the last level needs several.
        report_day: Whether the report, retest and debrief take a day of their own.
        lab_days: Days to build a family.
        ready: Keys every family of the level depends on.
    """

    name: str
    phase: str
    milestone: str
    window: float
    sessions: int
    report_day: bool
    lab_days: int
    ready: tuple[str, ...]


@dataclass(frozen=True)
class Family:
    """One scenario family.

    Attributes:
        code: Family identifier, e.g. ``"AD-04"``.
        name: Family codename, e.g. ``"Archive"``.
        text: The study text's title: the concepts it teaches, never the exercise's answer.
        concepts: What the text's concept chapters explain.
        defense: What its risk and defense chapters explain.
        lab: What the family teaches, for the lab day's title.
        machines: The machines of a run, as prose.
        build: Steps specific to the family's Ansible roles.
        hardened: How the hardened variant fixes the weakness.
        deliverable: What the student hands in besides the answers.
        needs: Keys the lab depends on besides its study text and its level.
        hours: Estimated effort of the lab day.
    """

    code: str
    name: str
    text: str
    concepts: str
    defense: str
    lab: str
    machines: str
    build: tuple[str, ...]
    hardened: str
    deliverable: str
    needs: tuple[str | int, ...] = ()
    hours: float = 4


FUNDAMENTAL = Level(
    "Fundamental", F10, "M5 (Fund.)", 2.5, 1, report_day=False, lab_days=1, ready=("calibration",)
)
INTERMEDIATE = Level(
    "Intermediate", F14, "M2", 4, 1, report_day=True, lab_days=1, ready=("level-intermediate",)
)
ADVANCED = Level(
    "Advanced", F16, "M3", 8, 2, report_day=True, lab_days=1, ready=("level-advanced",)
)
MONITORED = Level(
    "Specialist", F17, "M4", 12, 3, report_day=True, lab_days=2, ready=("purple-mode",)
)
SPECIALIST = Level(
    "Specialist", F19, "M5", 12, 3, report_day=True, lab_days=2, ready=("level-specialist-data",)
)
FINAL = Level(
    "Specialist", F19, "M5", 16, 4, report_day=True, lab_days=2, ready=("level-specialist-data",)
)

# One technique per lab, on the smallest topology that holds it (ADR-0038).
CRTE = Level("CRTE", F22, "M3-C", 3, 1, report_day=False, lab_days=1, ready=("crte-level",))

ONLY_IN_THE_ROLE = (
    "The risk condition lives only in the `scenario_*` role, which has a README; the maintainer "
    "writes its `default` variant, and the reusable roles stay secure (AGENTS.md, ADR-0025)."
)


def _folder(family: Family) -> str:
    return f"{family.code}-{family.name.lower().replace(' ', '-')}"


def _hours(value: float) -> str:
    return f"{value:g}-hour"


def study_day(family: Family, level: Level, extra_steps: tuple[str, ...] = ()) -> Task:
    """The day that designs a family in public and writes its study text.

    Args:
        family: The family.
        level: Its curriculum level.
        extra_steps: Steps done between the design and the writing.

    Returns:
        The study-text day, keyed ``<code>-text``.
    """
    folder = _folder(family)
    return Task(
        key=f"{family.code}-text",
        phase=level.phase,
        milestone=level.milestone,
        kind=BUILD,
        task=f"Study text for {family.code} {family.name}: {family.text}",
        steps=[
            f"The public design first, in `scenarios/{folder}/`: family.yaml ({family.machines}), briefing.md and engagement.yaml (a fictitious client, two to four questions, the {_hours(level.window)} window, prohibited actions, stop conditions). `adlab validate` passes; nothing private is written yet.",
            *extra_steps,
            f"Outline in `docs/learn/{folder.lower()}/`, modeled on the AD-01 text: concepts, risk and defense, the laboratory. Assume the texts before it and restate only what a chapter needs.",
            f"Concept chapters: {family.concepts}.",
            f"Risk and defense chapters: {family.defense}. Mechanisms and defenses only: no commands, tools or procedures for exploiting them.",
            "Laboratory chapters from the public design only: architecture, how a run is built, the engagement. Objectives, a summary and review questions in every chapter; SVG figures; appendices with a glossary, reference tables, the answers and primary sources.",
            "Spoiler check against the rules of `docs/learn/README.md`: nothing says which identity, object or setting the `default` variant changes, or how to reach the target.",
            "`make textbook`; look at every page; add the row to `docs/learn/README.md`; CHANGELOG; PR.",
        ],
        done=f"The {family.code} PDF is in `docs/learn/`, under 1 MiB and free of spoilers, and the lab has a public design to implement.",
        hours=3,
        needs=level.ready,
        risks="It is written before the lab exists, so it describes the design and never a run. Check defaults that Microsoft is changing against the current documentation.",
        areas=("docs", "scenario"),
    )


def lab_days(family: Family, level: Level) -> list[Task]:
    """The day, or two at the largest level, that builds a family's lab.

    Args:
        family: The family.
        level: Its curriculum level.

    Returns:
        The lab days, keyed ``<code>-lab`` and ``<code>-pilot``.
    """
    design = "Start from the public design written with the study text; if the build proves it wrong, correct both."
    artifact = "Believable target artifacts with a per-run identifier and auditing (SACL); private values and grading criteria in the instructor manifest only."
    finish = [
        f"Hardened variant: {family.hardened}",
        "Gates G4/G5 and `adlab retest` for both variants; time, RAM and disk measured in docs/capacity.md; status `experimental` in the catalog; PR.",
    ]
    two_days = level.lab_days > 1
    lab = Task(
        key=f"{family.code}-lab",
        phase=level.phase,
        milestone=level.milestone,
        kind=BUILD,
        task=f"{family.code} {family.name}: {family.lab}" + (" (1/2: the company)" * two_days),
        steps=[design, *family.build, artifact]
        + (["Every gate up to G4 passes on the hardened state; PR."] if two_days else finish),
        done=f"{family.code}'s company runs, hardened, through G4."
        if two_days
        else f"{family.code} compiles, passes its gates in both variants and has an engagement contract.",
        hours=family.hours,
        needs=(f"{family.code}-text", *family.needs),
        risks=ONLY_IN_THE_ROLE,
        areas=("scenario", "ansible"),
    )
    if not two_days:
        return [lab]
    pilot = Task(
        key=f"{family.code}-pilot",
        phase=level.phase,
        milestone=level.milestone,
        kind=BUILD,
        task=f"{family.code} {family.name}: the exercise and its pilot (2/2)",
        steps=[
            f"Role `scenario_{family.code.replace('-', '').lower()}` + README: the condition at a high level, the distractors and what must not change.",
            "The client's questions can each be answered, or honestly not proven, inside the window; the evidence the lab can check exists for each one.",
            *finish,
            "A technical pilot of the instructor's checks, from the student's network position: starting point, reachability, briefing and timing. No answer goes into an issue or a PR.",
        ],
        done=f"{family.code} passes its gates in both variants and is ready for a blind engagement.",
        hours=4,
        needs=(f"{family.code}-lab",),
        risks=ONLY_IN_THE_ROLE,
        areas=("scenario", "gates"),
    )
    return [lab, pilot]


def _closing_steps(family: Family) -> list[str]:
    return [
        f"`adlab finish` (or the window closes); report in the structured template: an answer to each question, {family.deliverable}, evidence, impact, remediation.",
        "`adlab report` builds facts.json: identifier, auditing, out-of-scope attempts, false positives, G4.",
        "REMEDIATING: apply your own fix; `adlab retest` tells you whether it works without breaking the service.",
        "`adlab review` plus a 15-minute simulated debrief; compare with your self-assessment; `adlab destroy`.",
        "Pilot passed → status `validated` in the catalog; frictions become issues.",
    ]


def training_days(family: Family, level: Level) -> list[Task]:
    """The blind engagement against a family: one day, or several with a day for the report.

    Args:
        family: The family.
        level: Its curriculum level.

    Returns:
        The training days, keyed ``<code>-training``, ``<code>-session-N`` and ``<code>-report``.
    """
    built = f"{family.code}-pilot" if level.lab_days > 1 else f"{family.code}-lab"
    title = f"{family.code} {family.name}"
    sessions = f" (session 1 of {level.sessions})" if level.sessions > 1 else ""
    opening = [
        f"Before the day: read the {family.code} study text (`docs/learn/`) and answer its review questions.",
        f"`adlab deploy {family.code} --mode blind`; gates PASS; read the contract (client questions, scope, window).",
        f"Kali from the “kali-clean” snapshot; `adlab vpn export`; stay in scope and inside the {_hours(level.window)} window.",
        "Keep the scope register, asset register and evidence ledger as you go.",
    ]
    days = [
        Task(
            key=f"{family.code}-training",
            phase=level.phase,
            milestone=level.milestone,
            kind=TRAINING,
            task=f"🎯 Blind engagement — {title}{sessions}",
            steps=opening + ([] if level.report_day else _closing_steps(family)),
            done=f"{family.code}'s first session is over, with the registers up to date."
            if level.report_day
            else f"{family.code} pilot passed: report, facts.json, retest and review.",
            hours=4,
            needs=(built,),
            risks="The short window is deliberate: answering the client comes first. A gate failed? Do not train.",
            areas=("scenario",),
        )
    ]
    for number in range(2, level.sessions + 1):
        days.append(
            Task(
                key=f"{family.code}-session-{number}",
                phase=level.phase,
                milestone=level.milestone,
                kind=TRAINING,
                task=f"🎯 Blind engagement — {title} (session {number} of {level.sessions})",
                steps=[
                    "Resume the run; its gates and the access pass again before you start.",
                    "Reread the client's questions and the registers: what is proven, what is a hypothesis, what is left of the window.",
                    "Continue inside the scope; write down the hypotheses you reject and why.",
                    "End the session with the evidence sanitized and named; pause the run.",
                ],
                done="Every client question has evidence, or a list of what was tried.",
                hours=4,
                needs=(days[-1].key,),
                risks="A question that cannot be proven in the window is a valid answer when the attempts are documented.",
                areas=("scenario",),
            )
        )
    if level.report_day:
        days.append(
            Task(
                key=f"{family.code}-report",
                phase=level.phase,
                milestone=level.milestone,
                kind=TRAINING,
                task=f"🎯 Report, retest and debrief — {title}",
                steps=_closing_steps(family),
                done=f"{family.code} pilot passed: report, facts.json, retest and review.",
                hours=3.5,
                needs=(days[-1].key,),
                risks="Write the report from the registers, not from memory: what is not in the ledger was not proven.",
                areas=("scenario",),
            )
        )
    return days


def family_days(family: Family, level: Level) -> list[Task]:
    """A family's days, in the order they are done: study text, lab, training.

    Args:
        family: The family.
        level: Its curriculum level.

    Returns:
        The tasks.
    """
    return [study_day(family, level), *lab_days(family, level), *training_days(family, level)]


def variants_day(level: Level, part: int, families: str, needs: tuple[str, ...]) -> Task:
    """A day that adds approved variants to half of a level (specification §5.1).

    Args:
        level: The curriculum level.
        part: 1 or 2.
        families: The families covered, as prose.
        needs: Keys this day depends on.

    Returns:
        The task, keyed ``variants-<level>-<part>``.
    """
    return Task(
        key=f"variants-{level.name.lower()}-{part}",
        phase=level.phase,
        milestone=level.milestone,
        kind=BUILD,
        task=f"Three approved variants per family ({part}/2): {families}",
        steps=[
            "On paper first: two more variants per family with the same objectives and level, where another service, team or boundary carries the problem. Renaming accounts is not a variant.",
            "The maintainer writes each `tasks/<variant>.yml`; the hardened variant and the private checks cover all of them.",
            "Each variant through G4, G5 and `adlab retest`, and three unseen seeds that must meet the contract's verifiable conditions.",
            "Teaching review with a checklist: solvable, not trivial, not harder than advertised, more than one reading ruled out. By someone else, or by you on another day.",
            "Only approved variants enter the draw; blind runs never show which one was drawn; PR.",
        ],
        done="A family can be trained on again without knowing the answer.",
        hours=4,
        needs=needs,
        risks="You trained on these families: a variant you design is spoiled for you, so train on it after a few weeks or have someone else choose.",
        areas=("scenario", "ansible"),
    )


# ───────────────────────── Fundamental ─────────────────────────
ECHO = Family(
    code="AD-03",
    name="Echo",
    text="Local Administration in a Domain",
    concepts="the local account database and the Administrators group, logon types, access tokens and remote administration, how a local identity differs from a domain identity",
    defense="why a credential shared between hosts removes the boundary between them, Windows LAPS, separate administrative accounts and tiers, the logon events that show local administration, remediation that keeps legitimate support working",
    lab="",  # its lab and its training are written out in plan.py: they are the MVP's pilot
    machines="domain controller, two member servers, workstation",
    build=(),
    hardened="",
    deliverable="",
)
FUNDAMENTAL_FAMILIES = [
    Family(
        code="AD-04",
        name="Archive",
        text="File Services and Authorization",
        concepts="SMB shares, security descriptors, NTFS permissions and inheritance, how share and NTFS permissions combine into effective access, role-based groups",
        defense="how planned and effective access drift apart, access reviews, object-access auditing (SACL), remediation with positive and negative access tests",
        lab="share permissions (reusable `file_server` role)",
        machines="domain controller, file server, workstation",
        build=(
            "Reusable role `file_server` (secure by default): per-department shares, NTFS/ACLs by group, fictitious documents from the seed.",
            "Role `scenario_ad04` + README: a gap between planned and effective access, plus correctly restricted distractors.",
        ),
        hardened="role-based groups and an inheritance review, with positive and negative access tests.",
        deliverable="the authorization decision behind each access",
    ),
    Family(
        code="AD-05",
        name="Sentinel",
        text="Account Lifecycle and Password Policy",
        concepts="the joiner, mover and leaver cycle, account states and attributes, organizational units, domain password and lockout policy, fine-grained password policies",
        defense="the exposure of accounts nobody owns, what lockout does and does not prevent, monitoring authentication failures, stale-account reviews, remediation without locking out legitimate users",
        lab="account hygiene and password policy",
        machines="domain controller, internal service, workstation",
        build=(
            "Reusable role `account_lifecycle`: OUs, the domain password and lockout policy, and FGPP, secure by default.",
            "Role `scenario_ad05` + README: disabled accounts and still-active accounts of fictitious former employees; rules of engagement with an authentication-attempt limit set by the instructor.",
        ),
        hardened="stale accounts disabled, sound policies and failure monitoring.",
        deliverable="a risk inventory of the accounts and the effective policy",
        hours=3.5,
    ),
    Family(
        code="AD-06",
        name="Locksmith",
        text="Directory Permissions and Delegated Administration",
        concepts="the security descriptor of a directory object, access control entries, extended rights and property sets, inheritance between organizational units, protected accounts, delegation of control",
        defense="how a delegation outgrows the job it was made for, reviewing effective permissions, auditing directory changes, least-privilege delegation that keeps the help desk working",
        lab="ACLs and delegated administration",
        machines="domain controller, member server, workstation",
        build=(
            "Reusable role `delegation`: an OU delegated to the help desk with the rights its job needs.",
            "Role `scenario_ad06` + README: one excessive permission on a synthetic object, outside the help desk's job.",
        ),
        hardened="tightened delegation that keeps the help desk's legitimate tasks; the gate compares effective permissions before and after.",
        deliverable="the effective permissions compared with the team's job",
    ),
    Family(
        code="AD-02",
        name="Ghost",
        text="Kerberos Pre-Authentication",
        concepts="the Authentication Service exchange in depth, what pre-authentication proves, encryption types and key derivation, why compatibility exceptions exist",
        defense="what a missing proof of identity exposes and why password strength then matters, the authentication events that show it, reviewing exceptions, supported alternatives and verification that normal authentication still works",
        lab="Kerberos pre-authentication",
        machines="domain controller, file server, workstation",
        build=(
            "Reuse the AD-04 `file_server` role.",
            "Role `scenario_ad02` + README: authentication exceptions inherited from a fictitious “migration”, plus legitimate service accounts as distractors.",
        ),
        hardened="the exception removed or a supported alternative; a defensive test shows normal authentication still works.",
        deliverable="observed attributes kept apart from what they imply",
        needs=("AD-04-lab",),
        hours=3.5,
    ),
    Family(
        code="AD-07",
        name="Legacy",
        text="Windows Services and Local Privilege",
        concepts="the Service Control Manager, the identities services run as, access tokens, privileges and integrity levels, the permissions on a service, its files and its registry keys, what a child process inherits from its parent",
        defense="how a legacy application accumulates privilege, service-configuration reviews, the events that record service changes, remediation that keeps the application available",
        lab="local privileges and services",
        machines="domain controller, Windows server, workstation",
        build=(
            "Reusable role `legacy_service`: a fictitious legacy application running as a Windows service (a wrapper with a reviewed license, e.g. WinSW/MIT), secure by default.",
            "Role `scenario_ad07` + README: the service's execution context; legitimate services that must not change (distractors plus an availability test).",
        ),
        hardened="corrected permissions and a reviewed service account, with the application still available.",
        deliverable="the local boundary, kept apart from the domain's",
    ),
]
VAULT = Family(
    code="AD-08",
    name="Vault",
    text="Stored Credentials and Data Protection",
    concepts="user profiles, Credential Manager, the Data Protection API and its key hierarchy, the role of the domain in key recovery, how password managers and browsers build on it, what Credential Guard isolates",
    defense="why a stored credential inherits the exposure of the profile that holds it, reducing what is stored, separating identities, audit evidence, remediation that keeps legitimate workflows",
    lab="credential storage",
    machines="domain controller, two workstations as the capacity decision placed them, file server",
    build=(
        "Reusable role `workstation_profiles`: fictitious user profiles with synthetic data.",
        "Role `scenario_ad08` + README: stored credentials for fictitious resources (Credential Manager/DPAPI); nothing real.",
    ),
    hardened="minimal credential storage and separated identities; legitimate workflows keep working.",
    deliverable="an exposure assessment with no secret material in it",
    needs=("AD-04-lab", "node-capacity"),
)

# ───────────────────────── Intermediate ─────────────────────────
INTERMEDIATE_FAMILIES = [
    Family(
        code="AD-09",
        name="Mirror",
        text="NTLM, Signing and Channel Protection",
        concepts="the NTLM exchange and what it proves to whom, sessions and message integrity, SMB and LDAP signing, channel binding and extended protection, how a service states what it requires",
        defense="why an authentication that is not bound to its service can be used somewhere else, reading the controls actually in effect, the events that show NTLM use, reducing NTLM in stages without breaking what still needs it",
        lab="NTLM and channel protection",
        machines="domain controller, SMB server, application server, workstation",
        build=(
            "Roles `file_server` and `app_iis` gain their protection settings as data: signing required, extended protection on, NTLM auditing.",
            "Role `scenario_ad09` + README: services with different protection policies, one of them out of step with the others; a legacy client that legitimately needs NTLM.",
            "An inventory of the controls in effect on each service, checked by G4 against what the design says.",
        ),
        hardened="SMB signing, the protections each service supports and a staged reduction of NTLM, with the legacy client still working.",
        deliverable="a comparison of the services and the controls in effect on each",
        needs=("AD-04-lab",),
    ),
    Family(
        code="AD-14",
        name="Oracle",
        text="SQL Server in a Domain",
        concepts="Windows authentication in SQL Server, logins, users, roles and ownership, the service account and its rights on the host, linked servers, the chain from application to database to host to domain",
        defense="how privileges accumulate along that chain, minimal roles, service-account management with a gMSA, database auditing, a review that keeps the application's operations",
        lab="domain-integrated SQL Server",
        machines="domain controller, SQL Server, application, file server, workstation",
        build=(
            "The application uses the `mssql` role's database with an identity of its own; the number of databases and objects comes from the seed.",
            "Role `scenario_ad14` + README: an authorization on a test resource beyond what the application needs; correctly restricted databases as distractors.",
            "Database auditing on, and its events tied to the run.",
        ),
        hardened="minimal roles, a managed service account and auditing, with every authorized operation of the application still working.",
        deliverable="the identity chain, from the application to the resource, and where it stops",
        needs=("AD-04-lab",),
    ),
    Family(
        code="AD-10",
        name="Phantom",
        text="Authentication Material and Local Authorization",
        concepts="what Windows keeps after a logon and for how long, alternative authentication material as a concept, network and interactive sessions, the difference between being authenticated and being authorized",
        defense="why isolated identities limit a compromise, protecting authentication material (Protected Users, Credential Guard, restricted administration), administrative tiers, the logon events that tell one session from another",
        lab="NTLM authentication and local privilege",
        machines="domain controller, two member servers, workstation",
        build=(
            "Reuse AD-03's administration policy as data: which team administers which host, and with which kind of account.",
            "Role `scenario_ad10` + README: an operations team whose identities have different reach on each host; hosts where access is legitimately denied as distractors.",
            "Marker resources per host, so proof never needs more than reading one file.",
        ),
        hardened="separate identities per tier, protected authentication material and fewer exposed services; operations keep working.",
        deliverable="a matrix of identity, host and proven access, with no secret material",
        needs=("AD-03-training",),
    ),
    Family(
        code="AD-11",
        name="Chimera",
        text="The Life of a Kerberos Ticket",
        concepts="ticket-granting and service tickets, lifetimes and renewal, caches and logon sessions, how a service decides from a ticket, the dependence on DNS, names and clocks",
        defense="what the holder of a session can and cannot do, protecting sessions and privileged identities, telling an infrastructure failure from a control, correlating ticket events on the controller and the service",
        lab="Kerberos sessions and tickets",
        machines="domain controller, two service servers, workstation",
        build=(
            "Two integrated services with different authorization rules, both on names registered by the role.",
            "Role `scenario_ad11` + README: sessions of fictitious users with different reach, and one infrastructure fault that looks like a control.",
            "G3 checks names and clock drift, so that the only fault is the intended one.",
        ),
        hardened="session limits, privileged identities out of reach and corrected service configuration, with single sign-on still working.",
        deliverable="how far one session reaches, with authentication and authorization evidence side by side",
    ),
    Family(
        code="AD-12",
        name="Hydra",
        text="Kerberos Delegation",
        concepts="why a service acts for a user, unconstrained, constrained and resource-based constrained delegation, protocol transition, who may configure each one, accounts that cannot be delegated",
        defense="comparing the business need with the trust configured, mapping who trusts whom, restricting delegation, the directory changes and ticket events worth watching",
        lab="Kerberos delegation",
        machines="domain controller, three service servers, workstation",
        build=(
            "Reusable role `delegated_app`: a multi-tier application whose front end reaches the back end as the user, with the narrowest delegation by default.",
            "Role `scenario_ad12` + README: one trust relationship wider than the application needs; the others are correct and stay as distractors.",
            "G4 proves the application works end to end under a normal user.",
        ),
        hardened="delegation restricted to the services the application calls, sensitive accounts excluded, and the application still working.",
        deliverable="a map of the trust relationships, needed against configured",
    ),
    Family(
        code="AD-13",
        name="Monarch",
        text="Group Policy and Who Controls It",
        concepts="policy objects, links, precedence, security and WMI filtering, what applies where and when, WMI filters as objects with permissions of their own, Restricted Groups, editing, linking and creating as separate rights",
        defense="how a right over a policy becomes a right over the machines it reaches, separating administration by team, change control and backups of policies, the events a policy change leaves",
        lab="Group Policy administration",
        machines="domain controller, two members, workstation",
        build=(
            "The `gpo` role builds workstation and server policies with a different team delegated on each.",
            "Role `scenario_ad13` + README: a delegation whose reach does not match the team; policies that look alike but do not apply, as distractors.",
            "A marker resource shows a policy's effect without changing any other setting.",
        ),
        hardened="edit and link rights by responsibility and change monitoring, with both teams still able to do their job.",
        deliverable="the policy's real scope, from the delegation to the machines",
    ),
    Family(
        code="AD-15",
        name="Bastion",
        text="IIS and the Identities of an Application",
        concepts="application pools and the worker process, virtual and managed service accounts, impersonation and the user's identity, configuration files and secrets, access to a back end",
        defense="separating pools and identities, file permissions of an application, authentication settings, keeping secrets out of configuration, logs that tie a request to an identity",
        lab="IIS and application identities",
        machines="domain controller, IIS, application server, file server, workstation",
        build=(
            "Role `app_iis` hosts several sites, each with its own pool and identity, and one back end behind them.",
            "Role `scenario_ad15` + README: one authorization boundary between two applications that does not hold; configuration files that prove nothing, as distractors.",
            "G4 checks each application with an authorized and an unauthorized user.",
        ),
        hardened="pools and file permissions separated, authentication reviewed and secrets managed, with every site still answering.",
        deliverable="a map of the execution identities and what each one can reach",
        needs=("AD-04-lab",),
    ),
    Family(
        code="AD-16",
        name="Bloodline",
        text="Nested Groups and Transitive Rights",
        concepts="group scopes and nesting, how a token collects memberships, transitive rights, relationship graphs and what an edge means, why a collected graph ages",
        defense="simplifying nesting, reviewing transitive membership and delegations, telling a hypothesis from a proven access, watching changes in privileged groups",
        lab="nested groups and transitive relationships",
        machines="domain controller, two member servers, two workstations",
        build=(
            "The identity generator adds hundreds of role, department and service groups with realistic nesting.",
            "Role `scenario_ad16` + README: a chain of memberships nobody intended, among many harmless ones; relationships that are visible in the directory and no longer give access.",
            "The tools the student may use to read the directory are named in the rules of engagement.",
        ),
        hardened="simpler groups, restricted delegations and a reviewed transitive membership, with every role still able to work.",
        deliverable="a graph in plain technical language, with evidence for each relationship",
        needs=("AD-06-lab",),
    ),
]

# ───────────────────────── Advanced ─────────────────────────
ADVANCED_FAMILIES = [
    Family(
        code="AD-17",
        name="Crown",
        text="Certificates and Certificate Templates",
        concepts="what a certificate proves, enterprise CAs, templates, purposes and issuance requirements, enrollment rights, how a certificate maps to an account and how that mapping changed, the classes of weakness a review of AD CS looks for",
        defense="comparing a template with its business purpose, requirements and approvals, strong mapping, issuance auditing, corrections that keep legitimate enrollment",
        lab="AD CS certificate templates",
        machines="domain controller, enterprise CA, application server, two workstations",
        build=(
            "The `ad_cs` role publishes templates for users and applications, each with a stated purpose.",
            "Role `scenario_ad17` + README: a gap between a template's policy and its purpose, on a variant the current Windows version and mapping rules allow; correct templates as distractors.",
            "Record the Windows build and updates the variant was tested on: enforcement changes with them.",
        ),
        hardened="the template corrected: legitimate enrollment works and unauthorized requests are refused.",
        deliverable="the issuance policy compared with the business purpose, with no key or certificate attached",
        needs=("role-pki",),
    ),
    Family(
        code="AD-24",
        name="Janus",
        text="Trusts Between Domains and Forests",
        concepts="domains, trees and forests as boundaries, direction and transitivity, referrals across a trust, selective authentication, SID history and filtering, foreign principals",
        defense="why a trust is not an authorization, choosing the right kind and limits, reviewing cross-boundary memberships, name resolution and time as prerequisites, events on both sides",
        lab="trusts between domains",
        machines="three domain controllers, two member servers, two workstations, up to two forests",
        build=(
            "`ad_trust` joins the units with the direction and filtering of the design; DNS and time between sites are proven first.",
            "Role `scenario_ad24` + README: cross access wider than the shared services need; a trust that looks broad and grants nothing, as a distractor.",
            "G3 and G4 in both forests, and from each side to the other.",
        ),
        hardened="cross access restricted to the intended services, which keep working from both sides.",
        deliverable="a map of the boundaries, with trust and authorization kept apart",
    ),
    Family(
        code="AD-18",
        name="Authority",
        text="Running a Certificate Authority",
        concepts="CA roles and their separation, the CA's own permissions, protection of its key, chains and trust stores, approval and revocation, backup and recovery",
        defense="separation of duties, permission reviews, auditing the authority, protecting and recovering the key, what a compromised CA means for the domain",
        lab="CA administration and security",
        machines="domain controller, CA, administrative server, application, workstation",
        build=(
            "The `ad_cs` role gains separate operator, approver and auditor teams with only their rights.",
            "Role `scenario_ad18` + README: an administrative role that reaches further than its duty; the templates are correct, so the finding is not AD-17's.",
            "G4 validates the chain, an approval and a revocation.",
        ),
        hardened="duties separated, permissions reviewed and the authority audited, with issuance still working.",
        deliverable="how the administrative role relates to the issuance or trust risk",
        needs=("AD-17-lab",),
    ),
    Family(
        code="AD-19",
        name="Blacksmith",
        text="Managed Credentials: Windows LAPS and gMSA",
        concepts="Windows LAPS and the older solution it replaces, where a managed password lives and who can read it, group managed service accounts and their hosts, rotation and history",
        defense="readers, administrators and authorized hosts as three separate reviews, encryption of managed passwords, auditing reads, keeping rotation and the applications running",
        lab="LAPS and gMSA",
        machines="domain controller, two members, application server, workstation",
        build=(
            "Reusable roles for Windows LAPS and gMSA, with readers and hosts as data and auditing of reads.",
            "Role `scenario_ad19` + README: a delegation over managed credentials that does not match the teams; correct delegations as distractors.",
            "G4 checks rotation, the application under its gMSA, one authorized reader and one unauthorized.",
        ),
        hardened="readers, administrators and hosts restricted, with rotation and the applications untouched.",
        deliverable="who can read, administer or use each managed identity, with no password copied",
        needs=("AD-03-training",),
    ),
    Family(
        code="AD-21",
        name="Doppelganger",
        text="Key-Based Sign-In and Directory Integrity",
        concepts="public-key authentication in Kerberos, key credentials on a directory object, what writes them legitimately, the dependencies on domain controllers and certificates",
        defense="why the right to write an authentication attribute is the right to authenticate, reviewing write permissions, auditing attribute changes, protecting the objects that matter",
        lab="key credentials and identity",
        machines="domain controller, two member servers, two workstations",
        build=(
            "Domain controllers with the certificates key-based sign-in needs, through the `ad_cs` role; check that the chosen build supports it.",
            "Role `scenario_ad21` + README: a delegated administration that reaches an authentication attribute of a synthetic identity; legitimate uses of the attribute as distractors.",
            "Auditing of attribute changes, tied to the run.",
        ),
        hardened="write permissions reviewed and attribute changes audited, with legitimate key-based sign-in still working.",
        deliverable="which identities hold authority over the object, and the boundary at risk",
        needs=("role-pki", "AD-06-lab"),
    ),
    Family(
        code="AD-22",
        name="Dominion",
        text="Directory Replication and Critical Privileges",
        concepts="how controllers replicate, naming contexts, the rights replication needs, which services ask for them, privileged groups and protected objects",
        defense="why replication rights equal access to everything the directory holds, telling a synchronization service from an excessive right, reviewing and monitoring who replicates",
        lab="replication and critical privileges",
        machines="two domain controllers, administrative server, member server, workstation",
        build=(
            "A fictitious identity-synchronization service with the rights it documents, on the administrative server.",
            "Role `scenario_ad22` + README: a grant related to identity services that exceeds its purpose; the legitimate service stays as a distractor.",
            "G3 checks replication health before and after; proof is reading a marker, never exporting the directory.",
        ),
        hardened="the excessive grant removed, with replication and the synchronization service healthy.",
        deliverable="the rights granted, who uses them and the events that show it",
    ),
    Family(
        code="AD-23",
        name="Pandora",
        text="Trust in Tickets and Recovering a Domain",
        concepts="which keys sign which tickets, the KRBTGT account, the reach of a domain key against a service key, golden and silver tickets as concepts, why time and rotation matter",
        defense="bounding an incident, rotating keys in order without an outage, rebuilding from a clean base, the anomalies such tickets leave in the events, proving that trust is back",
        lab="ticket trust and recovery",
        machines="two domain controllers, two service servers, workstation",
        build=(
            "The exercise is an investigation: a prepared, sanitized incident record (events, timeline, statements) about this run's fictitious domain.",
            "Role `scenario_ad23` + README: the traces of the incident and the misleading ones; no cryptographic material is handed out or reused from another run.",
            "Recovery actions the student may take, and G3/G4 as the proof that service continued.",
        ),
        hardened="the domain after a correct recovery: keys rotated, services authenticated, detections in place.",
        deliverable="the incident's bounds and a recovery plan in order, with its dependencies",
        needs=("AD-11-lab",),
    ),
]
LEVIATHAN = Family(
    code="AD-20",
    name="Leviathan",
    text="Endpoint Management as a Control Plane",
    concepts="what an endpoint manager can do on every client, sites, collections and deployments, administrative roles and scopes, the service identities it needs",
    defense="treating the management plane as the most privileged tier, role-based administration, separating the identities, auditing deployments",
    lab="endpoint management with MECM",
    machines="domain controller, management server, database, two clients, administrative workstation",
    build=(
        "The company on the prepared site: collections per department, administrative roles per team.",
        "Role `scenario_ad20` + README: an authorization inconsistency on a fictitious collection; nothing is deployed outside the marker resource.",
        "Automate only the features the exercise uses, and say which ones the family does not cover.",
    ),
    hardened="roles and scopes corrected and service identities reviewed, with inventory and distribution still working.",
    deliverable="the authority of each role over the endpoints, with the documented impact limits",
    needs=("mecm-site",),
)
MECM_SITE = Task(
    key="mecm-site",
    phase=F16,
    milestone="M3",
    kind=BUILD,
    task="AD-20 Leviathan: can Configuration Manager be automated here?",
    steps=[
        "Current evaluation terms, supported SQL Server and Windows versions, prerequisites and the real RAM and disk of a minimal site.",
        "A site installed from code on the target the capacity decision chose; time it and measure it.",
        "Decide: build AD-20 as specified, build it with a reduced feature set, or mark it unavailable with the reason.",
        "If it is unavailable, keep the design and the study text; the lab and the training wait, and the catalog says so.",
        "ADR; docs/support-matrix.md; PR.",
    ],
    done="A minimal site comes up from code within a known budget, or the catalog says why not.",
    hours=4,
    needs=("AD-20-text", "AD-14-lab"),
    risks="The most expensive family to run (spec §6.3): do not start it before the numbers fit.",
    areas=("ansible", "infra"),
)

# ───────────────────────── Specialist ─────────────────────────
WATCHTOWER = Family(
    code="AD-30",
    name="Watchtower",
    text="Seeing an Attack: Events, Detection and Evidence",
    concepts="what Windows, Sysmon and the network each record, event sources and their limits, correlating by identity, host and time, a timeline and a hypothesis",
    defense="coverage before volume, detections that survive a change of tool, handling false positives, evidence that supports or refutes a hypothesis, improving a policy and proving it",
    lab="a monitored environment",
    machines="domain controller, application and file servers, workstations, gateway, event collector",
    build=(
        "The company from existing roles, with the telemetry of phase F17 on every machine and background activity all day.",
        "The student cannot disable a control to make the exercise easier: a gate watches the agents during the engagement.",
        "Detections already in place, some of them noisy, as a real team would inherit them.",
    ),
    hardened="better policies and event coverage, verified by repeating the exercise and comparing the events.",
    deliverable="a timeline that ties each action to its events, and the detections to add",
    needs=("AD-04-lab", "AD-15-lab"),
)
SPECIALIST_FAMILIES = [
    Family(
        code="AD-25",
        name="Citadel",
        text="Perimeter, DMZ and Internal Networks",
        concepts="zones and the flows between them, what belongs in a DMZ, publishing an application, identity services behind a perimeter, dependencies as paths",
        defense="segmentation that matches the business, separate identities per zone, ranking perimeter and identity fixes by impact, checking a boundary from both sides",
        lab="perimeter and internal network",
        machines="scenario firewall, DMZ server, domain controller, application, file server, two workstations",
        build=(
            "A consulting firm: a fictitious external portal in the DMZ, its application and files inside, and only the flows the business needs.",
            "The starting point is outside the company's perimeter, on a simulated external network that never reaches the real one.",
            "Containment tests for the simulated routes and services.",
        ),
        hardened="the flows, identities and exposure corrected, with the portal still serving its clients.",
        deliverable="an inventory, the hypotheses and a ranking of the fixes by impact",
        needs=("AD-15-lab",),
    ),
    Family(
        code="AD-26",
        name="Nexus",
        text="Sites, Branches and Distributed Administration",
        concepts="AD sites, subnets and replication, name resolution across sites, authentication when a link is down, administration per unit",
        defense="separating administration by branch, limiting access between branches, reducing dependencies, telling a configuration problem from a connectivity problem",
        lab="headquarters and branches",
        machines="lab router, three domain controllers, two branch servers, two workstations",
        build=(
            "A regional company: a headquarters and two branches as sites, each with its administrative policy and its flows.",
            "Placement across targets where the capacity decision allows it, over the routed link and never a stretched network.",
            "One connectivity problem that is not a security finding, stated in the private manifest.",
        ),
        hardened="access between units restricted to the flows the sites need, with replication healthy.",
        deliverable="a map of the sites and the identity relationships between them",
        needs=("AD-24-lab", "targets-distributed"),
    ),
    Family(
        code="AD-27",
        name="Ouroboros",
        text="Identity After a Merger",
        concepts="two forests with two histories, duplicate and similar identities, inherited services and exceptions, migration and coexistence",
        defense="an inventory before a trust, account rationalization, reviewing cross access by business need, a migration in stages with a way back",
        lab="post-acquisition integration",
        machines="domain controllers for two forests, legacy servers, application, file server, two workstations",
        build=(
            "Two fictitious companies with different naming, policies and age, generated from two seeds and joined by the design's trust.",
            "Similar names that are different people, and services that still depend on the old company.",
            "Documentation that is out of date in ways the manifest lists.",
        ),
        hardened="cross access reduced to the dependencies that justify it, with both companies working.",
        deliverable="prioritized findings and a gradual migration plan",
        needs=("AD-24-lab",),
    ),
    Family(
        code="AD-28",
        name="Titan",
        text="Between IT and OT",
        concepts="why availability comes first in operations, zones and conduits, jump servers and remote administration, identity dependencies of an operations network",
        defense="independent accounts, controlled administrative access, conduits with an owner, maintenance windows, assessing impact without testing it on the process",
        lab="simulated IT/OT separation",
        machines="router, domain controller, jump server, IT services, OT simulators, workstations",
        build=(
            "Reusable role `ot_simulator`: harmless simulated devices and a supervision screen, with a fictitious process and no real protocol stack exposed outside the run.",
            "Zones and conduits in the scenario firewall; remote maintenance through the jump server.",
            "An availability check on the simulated process runs during the whole engagement: interrupting it counts against discipline.",
        ),
        hardened="zones, conduits and separate administration in place, with the process uninterrupted.",
        deliverable="the IT/OT limits and the impact on availability of each finding",
        needs=("linux-image",),
    ),
    Family(
        code="AD-29",
        name="Eclipse",
        text="Active Directory for Linux Systems",
        concepts="joining Linux to a domain, SSSD, Kerberos and name services, mapping users and groups, local privileges and sudo, where authentication and authorization differ from Windows",
        defense="consistent group mapping, local privilege reviews, service-account and keytab management, central logs from both systems",
        lab="Windows/Linux integration",
        machines="domain controller, two Linux servers, two Windows servers, two workstations",
        build=(
            "Reusable role `linux_member`: a supported integration, documented in a compatibility matrix, with access by group.",
            "A synthetic service that both systems use, with the same users and different rules.",
            "G3 and G4 for Linux members: sign-in, group mapping, time and logs.",
        ),
        hardened="mapping, local privileges and service accounts corrected, with sign-in and the service working on both systems.",
        deliverable="which controls belong to each system, and where the boundary is inconsistent",
        needs=("linux-image", "telemetry-collector"),
    ),
    Family(
        code="AD-31",
        name="Fort Knox",
        text="Segregated Administration",
        concepts="tiers and the enterprise access model, privileged access workstations, jump servers, authentication policies and silos, exceptions and how they last",
        defense="reviewing the model as it is applied and not as it is drawn, controlling exceptions, monitoring privileged sessions, keeping the business available",
        lab="segregated administration",
        machines="domain controllers, business servers, privileged workstations, jump servers, workstations, telemetry",
        build=(
            "Reusable role `tiering`: administrative tiers, privileged workstations, logon restrictions and authentication policies, right by default.",
            "A fictitious financial institution with teams, maintenance exceptions and their expiry dates.",
            "Telemetry of privileged sessions, and a budget for ten machines on its target.",
        ),
        hardened="the model applied as designed, its exceptions closed or watched, with operations and business working.",
        deliverable="the boundary affected and its business impact, with availability and data in view",
        needs=("AD-30-lab", "AD-19-lab"),
    ),
]
RAGNAROK = Family(
    code="AD-32",
    name="Ragnarok",
    text="Assessing a Whole Organization",
    concepts="planning a long engagement, combining evidence from identity, applications and administration, dependencies between business units, working with contradictory evidence",
    defense="priorities an executive can act on, recovery and validation of the fixes, a program instead of a list, limits and honesty in a report",
    lab="a full corporate simulation",
    machines="domain controllers, business servers, workstations, firewalls and telemetry, twelve in all",
    build=(
        "Composition: the engine combines approved modules (identity, applications, administration, sites) from the seed and refuses incompatible ones; it is not a concatenation of earlier scenarios.",
        "One coherent fictitious company: names, history, documents and flows that agree with each other.",
        "Capacity for twelve machines on its target, with the pause between sessions tested.",
    ),
    hardened="the same company with the selected controls in place and every business service working.",
    deliverable="an executive report, a technical report and the hypotheses you rejected",
    needs=(
        "AD-25-pilot",
        "AD-26-pilot",
        "AD-27-pilot",
        "AD-28-pilot",
        "AD-29-pilot",
        "AD-31-pilot",
    ),
)

# ───────────────────────── CRTE track ─────────────────────────
OWN_KEYS = (
    "The run's own keys are part of this exercise (ADR-0038): they die with the run, never leave it and "
    "never enter a report."
)
# In the order they are done: inside one forest, then between forests, then the special ones.
CRTE_FOREST_FAMILIES = [
    Family(
        code="AD-33",
        name="Lineage",
        text="Domains of One Forest and the Keys Between Them",
        concepts="parent and child domains, the automatic trust between them and its key, how a referral crosses domains, additional SIDs and SID history in a ticket, what a whole forest shares",
        defense="why the forest and not the domain is the security boundary, what a compromised child domain means for the root, protecting and rotating the KRBTGT and trust keys, the events of a ticket that carries SIDs of another domain, when a separate forest is the answer",
        lab="from a child domain to the forest root",
        machines="two domain controllers, root and child, and one server of the root",
        build=(
            "`ad_ds` builds the root and the child from data, one Server Core controller each.",
            "Role `scenario_ad33` + README: the client asks what an administrator of the branch's domain can reach in the group's root; by contract, the student starts with that administration.",
            f"{OWN_KEYS} G6 proves that nothing is kept.",
        ),
        hardened="the branch in a forest of its own behind a filtered trust: the shared service works, and the branch's administration stops at its boundary.",
        deliverable="the two paths to the root compared, each with the key it depends on named and never shown",
        needs=("AD-24-lab", "AD-23-lab"),
    ),
    Family(
        code="AD-34",
        name="Compass",
        text="Sites, Site Policies and the Configuration Partition",
        concepts="sites, subnets and links as objects, the configuration partition and which controllers can write in it, policies linked to a site, which computers and controllers a site policy reaches",
        defense="why a site policy ignores the limits of a domain, who may link a policy to a site, auditing changes in the configuration partition, telling the replication topology from the right to replicate",
        lab="a policy that reaches across domains through a site",
        machines="two domain controllers, root and child, and one server of the root",
        build=(
            "Reuse AD-33's forest; `ad_ds` puts the controllers and their subnets in sites from data.",
            "Role `scenario_ad34` + README: a right over a site that the branch's team does not need; a policy linked to an empty site, as a distractor.",
            "A marker resource shows the policy's effect on the root's side without changing any other setting.",
        ),
        hardened="the rights over sites and their policies back with the forest's administrators and every link change audited, with the legitimate site policy still applied.",
        deliverable="every computer the site policy reaches, and the domain each one belongs to",
        needs=("AD-33-lab", "AD-13-lab"),
    ),
    Family(
        code="AD-35",
        name="Embassy",
        text="SID Filtering and Delegation Across Forests",
        concepts="what crosses a forest trust and what the filter removes, SID history after a migration, resource-based delegation between forests, SMB and WinRM as two uses of one right",
        defense="choosing and verifying the filter, closing SID history when a migration ends, who can write the delegation attribute of a computer, selective authentication, events on both sides",
        lab="SID filtering and delegation between two forests",
        machines="two domain controllers, one per forest, and two member servers",
        build=(
            "`ad_trust` joins two forests; a migration that ended explains why SID history was once allowed.",
            "Role `scenario_ad35` + README: two independent conditions, one on the trust and one on a computer of the other forest; a right that looks useful and is filtered, as a distractor.",
            "G4 proves, from each forest, one access that must cross and one that must not, by SMB and by WinRM.",
        ),
        hardened="SID history closed and the delegation removed, with the shared service reachable from both sides.",
        deliverable="for each SID of the identity used, whether it crossed the trust and why",
        needs=("AD-24-lab", "AD-12-lab"),
    ),
    Family(
        code="AD-38",
        name="Detour",
        text="External Trusts and Transitivity",
        concepts="external and forest trusts, transitivity and where it ends, how a client finds a path through referrals, the ticket each domain issues on the way",
        defense="mapping the trusts nobody remembers, telling what a trust stops from what a permission stops, retiring trusts, selective authentication, authentication events that arrive through a third domain",
        lab="a domain with no direct trust",
        machines="three domain controllers, three domains in two or three forests, and one server",
        build=(
            "Three small organizations on Server Core, joined by one forest trust and one external trust.",
            "Role `scenario_ad38` + README: the client believes that two of them are unrelated because no trust joins them; the documentation names a path that does not exist, as a distractor.",
            "G3 reads the attributes of every trust and compares them with the design.",
        ),
        hardened="the obsolete trust retired or limited by selective authentication, with the direct partners still working together.",
        deliverable="a map of the paths: what the trusts allow, what the permissions allow and what was proven",
        needs=("AD-24-lab",),
    ),
    Family(
        code="AD-36",
        name="Notary",
        text="One Certificate Authority for Two Forests",
        concepts="enrollment across a forest trust, the PKI objects each forest needs, which authorities a domain accepts for sign-in, how each controller maps a certificate and why its update level matters",
        defense="deciding whether two forests should share an authority, enrollment rights for principals of the other forest, strong mapping on every controller, issuance logs both sides read",
        lab="certificates across a forest trust",
        machines="two domain controllers, one per forest, an enterprise CA and one server",
        build=(
            "`ad_cs` gains enrollment across a trust, with the PKI objects of both forests kept in step.",
            "Role `scenario_ad36` + README: a template whose enrollment crosses the trust says more about identity than its purpose needs; correct templates as distractors.",
            "Record the build and update level of both controllers: the mapping rules change with them.",
        ),
        hardened="the template corrected and its enrollment limited, with the legitimate certificates of both forests still issued.",
        deliverable="which forest accepted the certificate, and through which mapping, with no key or certificate attached",
        needs=("AD-17-lab", "AD-24-lab"),
    ),
    Family(
        code="AD-37",
        name="Conduit",
        text="Linked Servers Between Two Forests",
        concepts="linked servers, the ways a link maps identities, remote procedures, the service account behind an instance, why a link does not follow the direction of a trust",
        defense="an inventory of links, least-privilege mappings, turning off what a link does not use, separate service accounts, auditing that follows a request across instances",
        lab="SQL Server links across a forest",
        machines="two domain controllers, one per forest, and two SQL Servers",
        build=(
            "Budget first: two instances at their measured minimum on pve01, or one forest on the second node.",
            "The `mssql` role installs one instance per forest, joined by the link a fictitious report needs.",
            "Role `scenario_ad37` + README: a mapping that grants more on the far side than the report needs; a second link that leads nowhere, as a distractor.",
        ),
        hardened="the link mapped to a read-only identity and its remote procedures off, with the report still produced.",
        deliverable="the chain of identities, instance by instance, to the marker resource",
        needs=("AD-14-lab", "AD-24-lab"),
    ),
    Family(
        code="AD-39",
        name="Sanctum",
        text="Administrative Forests and Time-Limited Membership",
        concepts="the administrative forest, the privileged access management trust, shadow principals, memberships with a time to live, the isolated environments Microsoft still recommends this design for",
        defense="who approves a membership and who can write it, reviewing shadow principals next to the groups they stand for, clocks and expiry, what still protects production when the administrative forest is right",
        lab="an administrative forest and its shadow principals",
        machines="two domain controllers, production and administrative forest, and one jump server",
        build=(
            "`ad_trust` gains the privileged access management trust, with both forests at the functional level it needs.",
            "Role `scenario_ad39` + README: one membership that no request explains, among approved and expired ones.",
            "G3 checks the time to live of each membership and the clocks of both forests.",
        ),
        hardened="memberships only through approved requests that expire, and their changes audited, with planned maintenance still possible.",
        deliverable="who holds production's privileges now, until when and approved by whom",
        needs=("AD-24-lab",),
    ),
    Family(
        code="AD-40",
        name="Heir",
        text="Delegated Managed Service Accounts",
        concepts="why dMSA exists, the migration from an old service account step by step, the two links between the accounts and which one the controller believes, what the update for CVE-2025-53779 changed",
        defense="who may create or write objects in an organizational unit and why it matters more now, the update level of every Windows Server 2025 controller, the events of a migration, finishing or cancelling one",
        lab="service account succession in Windows Server 2025",
        machines="a Windows Server 2025 domain controller and one server",
        build=(
            "Decide first which update level the exercise runs at, and record it: the update for CVE-2025-53779 (August 2025) changed what the condition needs. The text teaches both states.",
            "Role `scenario_ad40` + README: a team's right over an organizational unit wider than its job; a genuine migration in progress, as a distractor.",
            "G4 completes a legitimate migration end to end, and the application keeps running under the new account.",
        ),
        hardened="the right narrowed to the team's job and the controller at the current update level, with the genuine migration still completing.",
        deliverable="the succession as the domain controller reads it, before and after the update",
        needs=("image-ws2025", "AD-19-lab"),
    ),
]
WARDEN = Family(
    code="AD-41",
    name="Warden",
    text="Application Control and Endpoint Detection",
    concepts="App Control for Business and what a policy lets run, PowerShell's language modes, AMSI and what it sees, signatures and behavior, what an endpoint sensor sends and to whom, a managed account on a protected host",
    defense="auditing before enforcing, keeping a policy without holes, attack surface reduction rules, alerts a team can act on, telling a policy's refusal from an antivirus block and from an access denied",
    lab="a managed account on a host that is watched",
    machines="domain controller, one server under application control, workstation",
    build=(
        "Reusable role `app_control`: a policy in audit and then enforced, with the business application allowed by rule.",
        "The two servers get the real Microsoft Defender for Endpoint sensor; without a tenant the run uses the local profile of `mde-sensor`'s day, and the run's record says which one it had.",
        "Role `scenario_ad41` + README: a reader of a managed password that should not be one, on a host whose controls stay on; a gate watches that nobody turns them off.",
    ),
    hardened="the readers restricted, the policy's exception closed and the event nobody saw now raised as an alert, with the application running.",
    deliverable="for each action, what stopped it, what recorded it and what nobody saw",
    needs=("mde-sensor", "AD-19-lab"),
)
SKYBRIDGE = Family(
    code="AD-42",
    name="Skybridge",
    text="Hybrid Identity with Microsoft Entra ID",
    concepts="two directories and what synchronization copies, password hash synchronization, the synchronization server and its identities on each side, source of authority and matching, what the tenant may write back",
    defense="the synchronization server as a tier 0 machine, cloud-only administrators, application-based authentication and its certificate, logs on both sides, recovering when either side is in doubt",
    lab="a synchronized directory",
    machines="domain controller, a synchronization server with Desktop Experience and the lab's own Entra ID tenant",
    build=(
        "Microsoft Entra Connect Sync, current version with application-based authentication, and password hash synchronization of one organizational unit of synthetic people. Microsoft asks for the full desktop and 6 GB: with the controller, 8 GB at home.",
        "Role `scenario_ad42` + README: who administers the synchronization server does not match what it is worth. The condition is on the lab's side; nothing in the tenant is weakened.",
        "Only that server crosses the controlled egress. `adlab destroy` removes the synchronized people and the application from the tenant, and proves it.",
    ),
    hardened="the server administered as tier 0 and the tenant's administrators out of its reach, with synchronization working.",
    deliverable="which identity of each directory holds authority over the other, within Microsoft's rules of engagement",
    needs=("entra-tenant", "cloud-egress-gate", "image-ws2025", "AD-22-lab"),
)
CRTE_FAMILIES = [*CRTE_FOREST_FAMILIES, WARDEN, SKYBRIDGE]
