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

# (title, due date, description)
MILESTONES = [
    (
        "M0 — Foundation",
        dt.date(2026, 12, 18),
        "Host, containment (OPNsense + WireGuard), the Kali station and the image templates. "
        "Plan days 1–16.",
    ),
    (
        "M1 — MVP",
        dt.date(2027, 1, 18),
        "Terraform + Ansible, AD-01 and AD-03, the engine (plan/deploy/destroy/reset), gates, "
        "preflight, acceptance tests and release v0.1.0. Plan days 17–47 and 75; first training "
        "on day 28 (2026-12-30).",
    ),
    (
        "M1-C/D — Engagement and AI review",
        dt.date(2027, 1, 25),
        "Engagement mode (contract, finish, verified report, retest, background activity) and the "
        "post-engagement AI reviewer with calibration. Plan days 48–54; ADR-0021 and ADR-0022.",
    ),
    (
        "M5 — Fundamental catalog",
        dt.date(2027, 2, 9),
        "AD-02 and AD-04…AD-08 built, taught by a study text and piloted as engagements; release "
        "v0.2.0. Plan days 55–69 and 76–81.",
    ),
    (
        "M2-N — Second node",
        dt.date(2027, 2, 14),
        "A second Proxmox node for capacity (ADR-0024): a hardened pve02, a cluster where pve01 "
        "keeps quorum, the lab trunk on a direct cable with G2 on both nodes, per-node templates "
        "and placement, and a per-node budget. Plan days 70–74, done when the node arrives, "
        "outside the baseline order.",
    ),
]
MILESTONE_BY_CODE = {
    "M0": "M0 — Foundation",
    "M1": "M1 — MVP",
    "M1-C": "M1-C/D — Engagement and AI review",
    "M1-D": "M1-C/D — Engagement and AI review",
    "M1-C/D": "M1-C/D — Engagement and AI review",
    "M5 (Fund.)": "M5 — Fundamental catalog",
    "M5": "M5 — Fundamental catalog",
    "M2-N": "M2-N — Second node",
}
# Review days have no milestone in the plan; they close the week of the milestone around them.
REVIEW_MILESTONE = {
    4: "M0",
    11: "M0",
    18: "M1",
    25: "M1",
    32: "M1",
    39: "M1",
    46: "M1",
    53: "M1-C/D",
    60: "M5",
    67: "M5",
}
KIND_LABEL = {plan.BUILD: "build", plan.TRAINING: "training", plan.REVIEW: "review"}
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
    34: ["engine", "security-review"],
    35: ["engine", "security-review"],
    36: ["gates", "engine"],
    37: ["gates", "network", "security-review"],
    38: ["network", "engine", "security-review"],
    40: ["gates", "scenario"],
    41: ["ansible", "scenario"],
    42: ["scenario"],
    43: ["scenario"],
    44: ["engine"],
    45: ["gates", "security-review"],
    47: ["devops"],
    48: ["engine", "security-review"],
    49: ["engine"],
    50: ["engine", "gates", "security-review"],
    51: ["ansible"],
    52: ["ai", "security-review"],
    54: ["ai"],
    69: ["devops", "docs"],
    70: ["infra", "security-review"],
    71: ["infra", "security-review"],
    72: ["network", "gates", "security-review"],
    73: ["terraform", "packer"],
    74: ["infra", "docs"],
    **{number: ["docs", "scenario"] for number in range(75, 82)},
}
TITLE_PATTERN = re.compile(r"D(\d\d) ·")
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
    labels = [KIND_LABEL[day.kind]]
    if number in AREAS_BY_DAY:
        labels += AREAS_BY_DAY[number]
    elif day.phase == plan.F9 and day.kind in (plan.BUILD, plan.TRAINING):
        labels += ["scenario", "ansible"] if day.kind == plan.BUILD else ["scenario"]
    return labels


def milestone_for(number: int, day: Day) -> str:
    """The GitHub milestone title a plan day belongs to.

    Args:
        number: Plan day number.
        day: The day.

    Returns:
        The milestone title.
    """
    return MILESTONE_BY_CODE[REVIEW_MILESTONE.get(number, day.milestone)]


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
        Plan day → ``{"number", "title", "body"}``.
    """
    found = gh.run(
        "issue",
        "list",
        "-R",
        gh.repo,
        "--state",
        "all",
        "--limit",
        "300",
        "--json",
        "number,title,body",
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
    for title, due, description in MILESTONES:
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
