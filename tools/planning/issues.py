"""Labels, milestones and one GitHub issue per plan day, generated from ``plan.py``.

Every command is idempotent and dry-run by default: it prints what it would change and only
touches GitHub with ``apply=True``. ``sync_issues`` refuses to overwrite an issue that already
has ticked steps, because the ticks are the maintainer's progress record.
"""

import datetime as dt
import re
import time

from tools.planning import plan
from tools.planning.github import JSON, GitHub
from tools.planning.plan import Day

LONGEST_ROUTINE = 3  # consecutive review and light days: Dec 31, Jan 1 and a Sunday
AREA = "D4C5F9"
# name → (color, description)
LABELS = {
    "build": ("2A78D6", "Platform construction task from the daily plan"),
    "training": ("1BAF7A", "Training session or engagement: you as the student"),
    "review": ("C3C2B7", "Weekly review: close the week, catch up, back up"),
    "bug": ("D03B3B", "Something does not work as specified"),
    "docs": ("86B6EF", "Documentation only"),
    "dependencies": ("8A8A8A", "Dependency updates (Dependabot)"),
    "github_actions": ("8A8A8A", "Updates to GitHub Actions (Dependabot)"),
    "infra": (AREA, "Proxmox host, storage and hardware"),
    "network": (AREA, "OPNsense, WireGuard, VLANs and containment rules"),
    "packer": (AREA, "Base images and templates"),
    "terraform": (AREA, "Provisioning modules and stacks"),
    "ansible": (AREA, "Configuration roles and playbooks"),
    "engine": (AREA, "adlab CLI, application service and scenario engine"),
    "gates": (AREA, "Acceptance and containment gates"),
    "scenario": (AREA, "Scenario families, manifests, contracts and briefings"),
    "ai": (AREA, "MCP assistant and post-engagement AI reviewer"),
    "devops": (AREA, "CI, repository and project tooling"),
    "blocked": ("B60205", "Waiting on something; see the latest comment"),
    "security-review": (
        "FBCA04",
        "Touches containment, secrets or isolation: needs the security review",
    ),
}
LABEL_RENAMES = {"documentation": "docs"}
LABELS_TO_DELETE = [
    "accessibility",
    "duplicate",
    "enhancement",
    "good first issue",
    "help wanted",
    "invalid",
    "question",
    "wontfix",
]

# title → description; the due date and the plan days come from the plan (``milestones``).
MILESTONES = {
    "M0 — Foundation": "Host, containment (OPNsense + WireGuard), the Kali station and the image templates.",
    "M1 — MVP": "Terraform + Ansible, AD-01 and AD-03, the engine (plan/deploy/destroy/reset/next), gates, preflight, the installer with its TUI, acceptance tests and release v0.1.0.",
    "M1-C/D — Engagement and AI review": "Engagement mode (contract, finish, verified report, retest, background activity, the six modes) and the post-engagement AI reviewer with calibration. ADR-0021 and ADR-0022.",
    "M5 — Fundamental catalog": "AD-02 and AD-04…AD-08: study text, lab, then a blind engagement for each; approved variants; release v0.2.0.",
    "M2-N — Second node": "A second Proxmox node for capacity (ADR-0024): a hardened pve02, a cluster where pve01 keeps quorum, the lab trunk on a direct cable with G2 on both nodes, per-node templates and placement, and a per-node budget. Done when the node arrives.",
    "M1-A/B — AI assistant (MCP)": "An optional, local MCP server: read-only diagnostics and planning first, then operation requests approved outside the model. AI-01 to AI-08.",
    "M2 — Several targets and the Intermediate catalog": "N targets behind one contract, a run spread over two sites, and AD-09 to AD-16 with their study texts; the capacity decision for the upper levels; release v0.3.0.",
    "M3 — AWS and the Advanced catalog": "The EC2 backend (private VPC, gateway, cost limits, expiry, two certified pilots) and AD-17 to AD-24 with PKI and several domains; release v0.4.0.",
    "M4 — Observability and alternative VPNs": "Collector, agents, Purple Team mode and AD-30; Tailscale, Headscale and a remote training station behind the same access contract.",
    "M5 — Specialist catalog": "Sites, a DMZ and organizations of up to a thousand identities; AD-25 to AD-32; release v0.5.0 with the 32 families.",
    "M6 — Optimization and stable release": "Concurrent runs, blue-green, scheduler, coordinated snapshots and metrics; regression, guides, licenses, verifiable releases and v1.0.0.",
}
MILESTONE_BY_CODE = {
    "M0": "M0 — Foundation",
    "M1": "M1 — MVP",
    "M1-A": "M1-A/B — AI assistant (MCP)",
    "M1-B": "M1-A/B — AI assistant (MCP)",
    "M1-C": "M1-C/D — Engagement and AI review",
    "M1-D": "M1-C/D — Engagement and AI review",
    "M2": "M2 — Several targets and the Intermediate catalog",
    "M2-N": "M2-N — Second node",
    "M3": "M3 — AWS and the Advanced catalog",
    "M4": "M4 — Observability and alternative VPNs",
    "M5": "M5 — Specialist catalog",
    "M5 (Fund.)": "M5 — Fundamental catalog",
    "M6": "M6 — Optimization and stable release",
}
KIND_LABEL = {plan.BUILD: "build", plan.TRAINING: "training", plan.REVIEW: "review"}
# Days 1 to 33; the tasks after them carry their own area labels.
AREAS_BY_DAY = {
    1: ["infra"],
    2: ["devops"],
    3: ["devops"],
    5: ["infra", "security-review"],
    6: ["infra", "network", "security-review"],
    7: ["infra", "security-review"],
    8: ["network", "security-review"],
    9: ["network", "gates", "security-review"],
    10: ["network", "security-review"],
    12: ["network", "security-review"],
    13: ["packer"],
    14: ["packer"],
    15: ["packer"],
    16: ["packer", "devops"],
    17: ["terraform"],
    19: ["terraform", "security-review"],
    20: ["ansible"],
    21: ["ansible"],
    24: ["ansible", "engine"],
    26: ["ansible", "scenario"],
    27: ["scenario", "gates", "security-review"],
    28: ["scenario"],
    31: ["engine"],
    33: ["engine"],
}
TITLE_PATTERN = re.compile(r"D(\d{2,3}) ·")
TICKED = re.compile(r"^- \[x\] ", re.MULTILINE)


def issue_title(number: int, day: Day) -> str:
    """The issue title for a plan day, e.g. ``D07 · <task>``.

    Args:
        number: Plan day number (1-based).
        day: The day.

    Returns:
        The title.
    """
    return f"D{number:02d} · {day.task}"


def labels_for(number: int, day: Day) -> list[str]:
    """The kind label plus the area labels of a plan day.

    Args:
        number: Plan day number.
        day: The day.

    Returns:
        Label names.
    """
    return [KIND_LABEL[day.kind], *(day.areas or AREAS_BY_DAY.get(number, ()))]


def milestone_for(number: int, day: Day) -> str:
    """The GitHub milestone title a plan day belongs to.

    A review has no milestone in the plan: it closes a week of the work before it.

    Args:
        number: Plan day number.
        day: The day.

    Returns:
        The milestone title.
    """
    while day.phase == plan.ROUTINE:
        number -= 1
        day = plan.DAYS[number - 1]
    return MILESTONE_BY_CODE[day.milestone]


def milestones() -> list[tuple[str, dt.date, str]]:
    """The plan's milestones, each due on its last day.

    Returns:
        ``(title, due date, description)``, in the order of ``MILESTONES``.
    """
    days: dict[str, list[int]] = {title: [] for title in MILESTONES}
    for number, day in enumerate(plan.DAYS, start=1):
        if day.phase != plan.ROUTINE:
            days[MILESTONE_BY_CODE[day.milestone]].append(number)
    return [
        (
            title,
            plan.START + dt.timedelta(days=days[title][-1] - 1),
            f"{description} Plan days {day_ranges(days[title])}.",
        )
        for title, description in MILESTONES.items()
    ]


def day_ranges(numbers: list[int]) -> str:
    """Day numbers as prose, e.g. ``"69–83, 93–99"``; a gap of a review day does not split them.

    Args:
        numbers: Day numbers, in order.

    Returns:
        The ranges.
    """
    ranges: list[list[int]] = []
    for number in numbers:
        if ranges and number - ranges[-1][1] <= LONGEST_ROUTINE + 1:
            ranges[-1][1] = number
        else:
            ranges.append([number, number])
    return ", ".join(f"{a}–{b}" if a != b else str(a) for a, b in ranges)


def parse_deps(dep: str) -> list[int]:
    """Expand a dependency field such as ``"1, 4"`` or ``"5–10"`` into day numbers.

    Args:
        dep: The plan's dependency text (``"—"`` for none).

    Returns:
        The days, in the order written.
    """
    days: list[int] = []
    for part in (p.strip() for p in re.split(r",\s*", dep)):
        if not part or part == "—":
            continue
        if "–" in part:
            low, high = (int(x) for x in part.split("–"))
            days += list(range(low, high + 1))
        else:
            days.append(int(part))
    return days


def branch_name(number: int, day: Day) -> str:
    """The suggested branch for a day: ``feat/dNN-`` plus the first five words of its task.

    Args:
        number: Plan day number.
        day: The day.

    Returns:
        The branch name.
    """
    words = re.sub(r"[^a-z0-9 ]", " ", day.task.replace("🎯", "").lower()).split()
    return f"feat/d{number:02d}-{'-'.join(words[:5])}"


def render_body(number: int, day: Day, issue_of: dict[int, int]) -> str:
    """The Markdown body of a day's issue: metadata, steps, done-when, dependencies and tips.

    Args:
        number: Plan day number.
        day: The day.
        issue_of: Plan day → issue number, to link dependencies that have an issue.

    Returns:
        The issue body.
    """
    date = plan.START + dt.timedelta(days=number - 1)
    steps = "\n".join(f"- [ ] {step}" for step in day.steps)
    dep_lines = []
    for dep in (d for d in parse_deps(day.dep) if d != number):
        if dep in issue_of:
            dep_lines.append(f"- #{issue_of[dep]}")
        else:
            dep_lines.append(f"- Day {dep} ({plan.DAYS[dep - 1].task})")
    deps = "\n".join(dep_lines) if dep_lines else "_None._"
    risks = day.risks if day.risks != "—" else "_None noted._"
    footer = (
        f"<sub>From day {number} of `docs/planning/AD-Cyber-Range_Daily-Plan.xlsx`. "
        f"Routine: branch `{branch_name(number, day)}` → `make lint validate test` → PR with "
        "green CI that says `Closes` this issue.</sub>"
    )
    return f"""| Day | Planned date | Phase | Estimate |
|---|---|---|---|
| {number} | {date:%a} {date.isoformat()} | {day.phase} | {day.hours:g} h |

## Steps

{steps}

## Done when

{day.done}

## Depends on

{deps}

## Risks and tips

{risks}

---
{footer}
"""


def existing_issues(gh: GitHub) -> dict[int, dict[str, JSON]]:
    """The plan issues already on GitHub, keyed by plan day.

    Args:
        gh: GitHub client.

    Returns:
        Plan day → ``{"id", "number", "title", "body"}``.
    """
    found = gh.run(
        "issue",
        "list",
        "-R",
        gh.repo,
        "--state",
        "all",
        "--limit",
        "1000",
        "--json",
        "id,number,title,body",
    )
    issues: dict[int, dict[str, JSON]] = {}
    for issue in found if isinstance(found, list) else []:
        match = TITLE_PATTERN.match(str(issue["title"]))
        if match:
            issues[int(match.group(1))] = issue
    return issues


def setup_labels(gh: GitHub, *, apply: bool) -> None:
    """Create or update the plan's labels, rename and delete GitHub's defaults.

    Args:
        gh: GitHub client.
        apply: Change GitHub; otherwise only print the plan.
    """
    listed = gh.run("label", "list", "--limit", "200", "--json", "name", "-R", gh.repo)
    existing = (
        {str(label["name"]) for label in listed if isinstance(label, dict)}
        if isinstance(listed, list)
        else set()
    )
    for old, new in LABEL_RENAMES.items():
        if old in existing and new not in existing:
            print(f"rename  {old} → {new}")
            if apply:
                gh.run("label", "edit", old, "--name", new, "-R", gh.repo)
            existing = (existing - {old}) | {new}
    for name, (color, description) in LABELS.items():
        verb = "edit" if name in existing else "create"
        print(f"{verb:7} {name}")
        if apply:
            gh.run(
                "label", verb, name, "--color", color, "--description", description, "-R", gh.repo
            )
    for name in LABELS_TO_DELETE:
        if name in existing:
            print(f"delete  {name}")
            if apply:
                gh.run("label", "delete", name, "--yes", "-R", gh.repo)


def milestone_numbers(gh: GitHub) -> dict[str, int]:
    """The repository's milestones, title → number.

    Args:
        gh: GitHub client.

    Returns:
        Milestone numbers by title.
    """
    found = gh.run("api", f"repos/{gh.repo}/milestones?state=all&per_page=100")
    return {str(m["title"]): int(m["number"]) for m in found} if isinstance(found, list) else {}


def setup_milestones(gh: GitHub, *, apply: bool) -> None:
    """Create or update the plan's milestones with their due dates.

    Args:
        gh: GitHub client.
        apply: Change GitHub; otherwise only print the plan.
    """
    existing = milestone_numbers(gh)
    for title, due, description in milestones():
        payload = [
            "-f",
            f"title={title}",
            "-f",
            f"description={description}",
            "-f",
            f"due_on={due.isoformat()}T23:59:59Z",
        ]
        print(f"{'update' if title in existing else 'create':7} {title}")
        if apply and title in existing:
            gh.run("api", "-X", "PATCH", f"repos/{gh.repo}/milestones/{existing[title]}", *payload)
        elif apply:
            gh.run("api", "-X", "POST", f"repos/{gh.repo}/milestones", *payload)


def create_issues(gh: GitHub, *, apply: bool) -> None:
    """Create the issues of every non-light day that has none yet.

    Args:
        gh: GitHub client.
        apply: Change GitHub; otherwise only print the plan.
    """
    existing = existing_issues(gh)
    issue_of = {day: int(issue["number"]) for day, issue in existing.items()}
    milestones = milestone_numbers(gh) if apply else {}
    for number, day in enumerate(plan.DAYS, start=1):
        if day.kind == plan.LIGHT or number in existing:
            continue
        title = issue_title(number, day)
        print(f"create  {title}")
        if not apply:
            continue
        args = [
            "api",
            "-X",
            "POST",
            f"repos/{gh.repo}/issues",
            "-f",
            f"title={title}",
            "-f",
            f"body={render_body(number, day, issue_of)}",
            "-F",
            f"milestone={milestones[milestone_for(number, day)]}",
        ]
        for label in labels_for(number, day):
            args += ["-f", f"labels[]={label}"]
        created = gh.run(*args)
        if isinstance(created, dict):
            issue_of[number] = int(created["number"])
        time.sleep(1.5)  # stay well under GitHub's content-creation rate limits


def sync_issues(gh: GitHub, days: list[int] | None = None, *, apply: bool) -> list[int]:
    """Rewrite titles and bodies that drifted from the plan, skipping issues with ticked steps.

    Args:
        gh: GitHub client.
        days: Plan days to check; all of them when omitted.
        apply: Change GitHub; otherwise only print the plan.

    Returns:
        The plan days whose issue is (or would be) updated.
    """
    existing = existing_issues(gh)
    issue_of = {day: int(issue["number"]) for day, issue in existing.items()}
    changed = []
    for number in days or sorted(existing):
        if number not in existing:
            continue
        issue, day = existing[number], plan.DAYS[number - 1]
        title, body = issue_title(number, day), render_body(number, day, issue_of)
        if issue["title"] == title and str(issue["body"]).strip() == body.strip():
            continue
        if TICKED.search(str(issue["body"])):
            print(f"skip    #{issue['number']} {title} (has ticked steps; update it by hand)")
            continue
        print(f"update  #{issue['number']} {title}")
        changed.append(number)
        if apply:
            gh.run(
                "issue",
                "edit",
                str(issue["number"]),
                "-R",
                gh.repo,
                "--title",
                title,
                "--body",
                body,
            )
            time.sleep(1)
    return changed
