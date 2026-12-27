"""The GitHub Project (v2) that tracks the plan: fields, views, items and their values.

Idempotent: re-running reuses the project, fields, items and views it finds by name. Fields the
plan owns (Day, Planned date, Phase, Kind, Estimate) are rewritten from ``plan.py``; fields the
maintainer owns (Status, Week, Actual) are only set on items that have no value yet, so a re-run
never undoes progress or a rescheduled week.

The API cannot set a view's grouping, sorting or roadmap dates, nor the project workflows; the
project README lists those clicks.
"""

import datetime as dt
import itertools
import re

from tools.planning import plan
from tools.planning.github import JSON, GitHub
from tools.planning.issues import TITLE_PATTERN

TITLE = "AD Cyber Range"
SHORT_DESCRIPTION = (
    "Daily build and training plan: 77 tasks from 2026-12-03 to 2027-02-21 across five milestones."
)
END = dt.date(2027, 2, 21)

# (name, color, description, GitHub default it replaces). Keeping the default option ids keeps
# the built-in "item closed" and "pull request merged" workflows landing on Done.
STATUS_OPTIONS = [
    ("Backlog", "GRAY", "Planned, not started yet", "Todo"),
    ("Today", "BLUE", "The one task you are working on now", "In Progress"),
    ("In review", "PURPLE", "PR open, waiting for green CI and your own review", None),
    ("Blocked", "RED", "Waiting on something; see the latest issue comment", None),
    ("Done", "GREEN", "Merged and closed", "Done"),
]
PHASE_COLORS = [
    "GRAY",
    "BLUE",
    "GREEN",
    "YELLOW",
    "ORANGE",
    "RED",
    "PINK",
    "PURPLE",
    "BLUE",
    "GREEN",
    "ORANGE",
    "YELLOW",
    "GRAY",
]
KIND_OPTIONS = [
    ("Build", "BLUE", "Platform construction"),
    ("Training", "GREEN", "Training session or engagement: you as the student"),
    ("Review", "GRAY", "Sunday review: close the week, catch up, back up"),
]
NUMBER_FIELDS = ["Day", "Estimate (h)", "Actual (h)"]
DATE_FIELDS = ["Planned date"]

# (name, layout, filter, visible fields). Roadmaps take no visible fields.
VIEWS = [
    (
        "Plan",
        "TABLE_LAYOUT",
        "",
        [
            "Title",
            "Status",
            "Day",
            "Planned date",
            "Week",
            "Phase",
            "Kind",
            "Estimate (h)",
            "Actual (h)",
            "Milestone",
            "Labels",
            "Linked pull requests",
        ],
    ),
    (
        "Board",
        "BOARD_LAYOUT",
        "",
        [
            "Title",
            "Day",
            "Planned date",
            "Kind",
            "Estimate (h)",
            "Labels",
            "Milestone",
            "Linked pull requests",
        ],
    ),
    (
        "This week",
        "TABLE_LAYOUT",
        "week:@current",
        [
            "Title",
            "Status",
            "Day",
            "Planned date",
            "Kind",
            "Estimate (h)",
            "Actual (h)",
            "Linked pull requests",
        ],
    ),
    ("Roadmap", "ROADMAP_LAYOUT", "", []),
    (
        "Training",
        "TABLE_LAYOUT",
        "kind:Training",
        ["Title", "Status", "Day", "Planned date", "Milestone", "Actual (h)"],
    ),
    (
        "Security review",
        "TABLE_LAYOUT",
        "label:security-review",
        ["Title", "Status", "Day", "Phase", "Milestone", "Linked pull requests"],
    ),
]

README = """\
# AD Cyber Range — build and training plan

One issue per plan day, **D01 to D81** (Thu 2026-12-03 → Sun 2027-02-21), generated from
`docs/planning/AD-Cyber-Range_Daily-Plan.xlsx`. The issue says *what* to do (steps, done-when,
dependencies, risks); this project says *when* and *where it stands*. The four holiday days
(Dec 24–25, Dec 31–Jan 1) have no issue. Days 70–74, the second node (ADR-0024), come last so
no day is renumbered: do them when the node arrives and move their **Week** to when you do.
Days 75–81, the study texts, come last for the same reason: do each one after its family is built
and before that family's training; their **Week** says when, not their planned date.

## Daily routine (3–4 h)

1. Open **This week** and move today's issue to **Today**. Only one issue is in Today at a time.
2. Create the branch named in the issue footer (`feat/dNN-…`) and tick the steps as you go.
3. Run `make lint validate test`, then open a PR whose description says `Closes #N`.
   Move the item to **In review** while CI runs and you reread the diff.
4. Merge. The issue closes and the item moves to **Done** by itself. Fill in **Actual (h)**.
5. Stuck? Set **Blocked**, add the `blocked` label and leave a comment saying what you are
   waiting for.

## Sundays

The review issue closes the week: catch up on anything left in Today or Blocked, take backups,
update **Actual (h)**, and post a project status update (On track / At risk / Off track).

## Falling behind

Do not rewrite **Planned date**: it is the baseline. Move unfinished items to the next **Week**
instead, so the Roadmap shows the slip honestly. Light days and Sunday reviews are the buffer.

## Fields

| Field | Meaning |
|---|---|
| Status | Backlog → Today → In review → Done, or Blocked |
| Day | Plan day number (1–81); the issue title starts with it |
| Planned date | Baseline date from the plan; never edited |
| Week | Mon–Sun iteration; week 1 is the short Thu–Sun start. Move this when you slip |
| Phase | F0 Preparation … F11 Study texts, plus the review routine |
| Kind | Build, Training or Review |
| Estimate (h) / Actual (h) | Planned vs. real effort, to calibrate later phases |

Milestones: **M0 Foundation** (Dec 18), **M1 MVP** (Jan 18), **M1-C/D Engagement and AI review**
(Jan 25), **M5 Fundamental catalog** (Feb 9), **M2-N Second node** (when it arrives).

## Views

| View | Use it for |
|---|---|
| Plan | Everything, in day order |
| Board | Kanban by Status |
| This week | The current Week iteration only |
| Roadmap | Timeline against milestones |
| Training | Your sessions and engagements as the student |
| Security review | Work that touches containment, secrets or isolation |

The label `security-review` marks issues whose PR must pass the security checklist in
`CONTRIBUTING.md` before merging.
"""

FIELDS_QUERY = """
query($id: ID!) { node(id: $id) { ... on ProjectV2 {
  fields(first: 50) { nodes {
    ... on ProjectV2FieldCommon { id name dataType }
    ... on ProjectV2SingleSelectField { options { id name } }
    ... on ProjectV2IterationField { configuration { iterations { id title startDate } } }
  } }
} } }"""
ITEMS_QUERY = """
query($id: ID!) { node(id: $id) { ... on ProjectV2 { items(first: 100) { nodes { id
  content { ... on Issue { number title } }
  status: fieldValueByName(name: "Status") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
  week: fieldValueByName(name: "Week") { ... on ProjectV2ItemFieldIterationValue { title } }
} } } } }"""
PROGRESS_QUERY = """
query($id: ID!) { node(id: $id) { ... on ProjectV2 { items(first: 100) { nodes {
  day: fieldValueByName(name: "Day") { ... on ProjectV2ItemFieldNumberValue { number } }
  status: fieldValueByName(name: "Status") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
  actual: fieldValueByName(name: "Actual (h)") { ... on ProjectV2ItemFieldNumberValue { number } }
} } } } }"""
FIELD_SELECTION = "projectV2Field { ... on ProjectV2FieldCommon { name } }"
# Board status → the workbook's status list (workbook.STATUSES).
BOARD_TO_WORKBOOK = {
    "Backlog": "To do",
    "Today": "In progress",
    "In review": "In progress",
    "Blocked": "Blocked",
    "Done": "Done",
}


def weeks() -> list[dict[str, JSON]]:
    """The Week iterations: Monday to Sunday (reviews close them); week 1 is the short start.

    Returns:
        Iteration definitions for the API.
    """
    first_monday = plan.START + dt.timedelta(days=(7 - plan.START.weekday()) % 7)
    iterations: list[dict[str, JSON]] = [
        {
            "title": "Week 1",
            "startDate": plan.START.isoformat(),
            "duration": (first_monday - plan.START).days,
        }
    ]
    start, number = first_monday, 2
    while start <= END:
        iterations.append(
            {"title": f"Week {number}", "startDate": start.isoformat(), "duration": 7}
        )
        start += dt.timedelta(days=7)
        number += 1
    return iterations


def phase_ranges() -> dict[str, tuple[int, int]]:
    """First and last non-light day of each phase, with the review routine last.

    Returns:
        Phase → (first day, last day).
    """
    ranges: dict[str, tuple[int, int]] = {}
    for number, day in enumerate(plan.DAYS, start=1):
        if day.kind != plan.LIGHT:
            ranges[day.phase] = (ranges.get(day.phase, (number, number))[0], number)
    routine = ranges.pop(plan.ROUTINE)
    return ranges | {plan.ROUTINE: routine}


def _fields(gh: GitHub, project_id: str) -> dict[str, dict[str, JSON]]:
    nodes = gh.graphql(FIELDS_QUERY, id=project_id)["node"]["fields"]["nodes"]
    return {str(node["name"]): node for node in nodes if node}


def find_or_create_project(gh: GitHub) -> dict[str, JSON]:
    """Return the project (creating it if needed), linked to the repository.

    Args:
        gh: GitHub client.

    Returns:
        The project's ``id``, ``number``, ``title`` and ``url``.
    """
    data = gh.graphql(
        """query($login: String!, $repo: String!) {
      user(login: $login) { id projectsV2(first: 50) { nodes { id number title url } } }
      repository(owner: $login, name: $repo) { id } }""",
        login=gh.owner,
        repo=gh.name,
    )
    repo_id = data["repository"]["id"]
    project = next((p for p in data["user"]["projectsV2"]["nodes"] if p["title"] == TITLE), None)
    if project is None:
        created = gh.graphql(
            """mutation($owner: ID!, $title: String!) {
          createProjectV2(input: {ownerId: $owner, title: $title}) {
            projectV2 { id number title url } } }""",
            owner=data["user"]["id"],
            title=TITLE,
        )
        project = created["createProjectV2"]["projectV2"]
        print(f"created  project #{project['number']} {project['url']}")
    linked = gh.graphql(
        """query($id: ID!) { node(id: $id) { ... on ProjectV2 {
      repositories(first: 10) { nodes { id } } } } }""",
        id=project["id"],
    )
    if all(repo["id"] != repo_id for repo in linked["node"]["repositories"]["nodes"]):
        gh.graphql(
            """mutation($project: ID!, $repo: ID!) {
          linkProjectV2ToRepository(input: {projectId: $project, repositoryId: $repo}) {
            repository { id } } }""",
            project=project["id"],
            repo=repo_id,
        )
        print("linked   repository")
    return project


def _status_options(current: dict[str, str]) -> list[dict[str, JSON]]:
    options: list[dict[str, JSON]] = []
    for name, color, description, replaces in STATUS_OPTIONS:
        option: dict[str, JSON] = {"name": name, "color": color, "description": description}
        option_id = current.get(name) or current.get(replaces or "")
        if option_id:
            option["id"] = option_id
        options.append(option)
    return options


def _wanted_fields() -> list[dict[str, JSON]]:
    phases = [
        {
            "name": phase,
            "color": PHASE_COLORS[index],
            "description": "Sunday reviews, every 7 days from day 4"
            if phase == plan.ROUTINE
            else f"Plan days {low}–{high}",
        }
        for index, (phase, (low, high)) in enumerate(phase_ranges().items())
    ]
    kinds = [
        {"name": name, "color": color, "description": description}
        for name, color, description in KIND_OPTIONS
    ]
    iterations = weeks()
    return [
        *({"name": name, "dataType": "NUMBER"} for name in NUMBER_FIELDS),
        *({"name": name, "dataType": "DATE"} for name in DATE_FIELDS),
        {"name": "Phase", "dataType": "SINGLE_SELECT", "singleSelectOptions": phases},
        {"name": "Kind", "dataType": "SINGLE_SELECT", "singleSelectOptions": kinds},
        {
            "name": "Week",
            "dataType": "ITERATION",
            "iterationConfiguration": {
                "startDate": iterations[0]["startDate"],
                "duration": 7,
                "iterations": iterations,
            },
        },
    ]


def setup_fields(gh: GitHub, project_id: str) -> dict[str, dict[str, JSON]]:
    """Customize Status, create the plan's missing fields and add options the plan gained.

    Args:
        gh: GitHub client.
        project_id: Project node id.

    Returns:
        Every field by name, after the changes.
    """
    fields = _fields(gh, project_id)
    status = fields["Status"]
    current = {str(o["name"]): str(o["id"]) for o in status["options"]}
    gh.mutate_many(
        "updateProjectV2Field",
        [{"fieldId": status["id"], "singleSelectOptions": _status_options(current)}],
        selection=FIELD_SELECTION,
    )
    for field in _wanted_fields():
        name = str(field["name"])
        if name not in fields:
            gh.mutate_many(
                "createProjectV2Field",
                [{"projectId": project_id, **field}],
                selection=FIELD_SELECTION,
            )
            print(f"created  field {name}")
        elif options := _options_with_new(field, fields[name]):
            gh.mutate_many(
                "updateProjectV2Field",
                [{"fieldId": fields[name]["id"], "singleSelectOptions": options}],
                selection=FIELD_SELECTION,
            )
            print(f"updated  field {name}: new options")
    return _fields(gh, project_id)


def _options_with_new(wanted: dict[str, JSON], existing: dict[str, JSON]) -> list[JSON]:
    """A single-select field's options when the plan gained one (a new phase), else ``[]``.

    Existing options keep their ids, so items keep their values.
    """
    if wanted["dataType"] != "SINGLE_SELECT":
        return []
    ids = {str(o["name"]): str(o["id"]) for o in existing.get("options") or []}
    options: list[JSON] = []
    for option in wanted["singleSelectOptions"]:
        entry = dict(option)
        if entry["name"] in ids:
            entry["id"] = ids[str(entry["name"])]
        options.append(entry)
    return options if any("id" not in o for o in options) else []


def _plan_issue_ids(gh: GitHub) -> dict[int, str]:
    data = gh.graphql(
        """query($login: String!, $repo: String!) {
      repository(owner: $login, name: $repo) {
        issues(first: 100, orderBy: {field: CREATED_AT, direction: ASC}) {
          nodes { id title } } } }""",
        login=gh.owner,
        repo=gh.name,
    )
    found = {}
    for issue in data["repository"]["issues"]["nodes"]:
        match = TITLE_PATTERN.match(str(issue["title"]))
        if match:
            found[int(match.group(1))] = str(issue["id"])
    return found


def add_items(gh: GitHub, project_id: str) -> dict[int, str]:
    """Add every plan issue to the project, keeping the manual order equal to day order.

    Args:
        gh: GitHub client.
        project_id: Project node id.

    Returns:
        Plan day → project item id.
    """
    issues = _plan_issue_ids(gh)
    ordered = sorted(issues)
    added = gh.mutate_many(
        "addProjectV2ItemById",
        [{"projectId": project_id, "contentId": issues[d]} for d in ordered],
        selection="item { id }",
    )
    item_of = {d: str(r["item"]["id"]) for d, r in zip(ordered, added, strict=True)}
    current = gh.graphql(ITEMS_QUERY, id=project_id)["node"]["items"]["nodes"]
    if [str(item["id"]) for item in current] != [item_of[d] for d in ordered]:
        # Repositioning is slow server-side: one call per request, and only when out of order.
        gh.mutate_many(
            "updateProjectV2ItemPosition",
            [
                {"projectId": project_id, "itemId": item_of[d], "afterId": item_of[p]}
                for p, d in itertools.pairwise(ordered)
            ],
            selection="clientMutationId",
            chunk=1,
        )
    print(f"items    {len(item_of)} in day order")
    return item_of


def _iteration_for(date: dt.date, week_field: dict[str, JSON]) -> str | None:
    chosen = None
    for iteration in sorted(
        week_field["configuration"]["iterations"], key=lambda it: str(it["startDate"])
    ):
        if dt.date.fromisoformat(str(iteration["startDate"])) <= date:
            chosen = str(iteration["id"])
    return chosen


def _maintainer_values(gh: GitHub, project_id: str) -> dict[str, dict[str, JSON]]:
    nodes = gh.graphql(ITEMS_QUERY, id=project_id)["node"]["items"]["nodes"]
    return {str(n["id"]): {"Status": n["status"], "Week": n["week"]} for n in nodes}


def set_values(
    gh: GitHub, project_id: str, fields: dict[str, dict[str, JSON]], item_of: dict[int, str]
) -> None:
    """Write the plan's fields on every item; Status and Week only where they are still empty.

    Args:
        gh: GitHub client.
        project_id: Project node id.
        fields: Fields by name (from ``setup_fields``).
        item_of: Plan day → item id.
    """
    option = {
        name: {str(o["name"]): str(o["id"]) for o in fields[name]["options"]}
        for name in ("Status", "Phase", "Kind")
    }
    owned_by_maintainer = _maintainer_values(gh, project_id)
    updates: list[dict[str, JSON]] = []
    for number, item_id in item_of.items():
        day = plan.DAYS[number - 1]
        date = plan.START + dt.timedelta(days=number - 1)
        values: dict[str, JSON] = {
            "Day": {"number": number},
            "Planned date": {"date": date.isoformat()},
            "Phase": {"singleSelectOptionId": option["Phase"][day.phase]},
            "Kind": {"singleSelectOptionId": option["Kind"][day.kind]},
            "Estimate (h)": {"number": float(day.hours)},
        }
        current = owned_by_maintainer.get(item_id, {})
        if not current.get("Status"):
            values["Status"] = {"singleSelectOptionId": option["Status"]["Backlog"]}
        if not current.get("Week"):
            values["Week"] = {"iterationId": _iteration_for(date, fields["Week"])}
        updates += [
            {
                "projectId": project_id,
                "itemId": item_id,
                "fieldId": fields[name]["id"],
                "value": value,
            }
            for name, value in values.items()
        ]
    gh.mutate_many("updateProjectV2ItemFieldValue", updates, selection="clientMutationId", chunk=15)
    print(f"values   {len(updates)} written")


def setup_views(gh: GitHub, project_id: str, fields: dict[str, dict[str, JSON]]) -> None:
    """Create or update the views; the default "View N" table becomes "Plan".

    Args:
        gh: GitHub client.
        project_id: Project node id.
        fields: Fields by name.
    """
    existing = gh.graphql(
        """query($id: ID!) { node(id: $id) { ... on ProjectV2 {
      views(first: 30) { nodes { id name } } } } }""",
        id=project_id,
    )["node"]["views"]["nodes"]
    by_name = {str(view["name"]): view for view in existing}
    default = next((v for v in existing if re.fullmatch(r"View \d+", str(v["name"]))), None)
    for name, layout, query_filter, visible in VIEWS:
        settings: dict[str, JSON] = {"name": name, "layout": layout}
        if visible:  # roadmaps draw bars, not columns: the API rejects visible fields for them
            settings["configuration"] = {"visibleFieldIds": [fields[f]["id"] for f in visible]}
        view = by_name.get(name) or (default if name == "Plan" else None)
        if view is None:
            created = gh.mutate_many(
                "createProjectV2View",
                [{"projectId": project_id, **settings}],
                selection="projectV2View { id }",
            )
            view = created[0]["projectV2View"]
            print(f"created  view {name}")
        if query_filter:
            settings["filter"] = query_filter
        gh.mutate_many(
            "updateProjectV2View",
            [{"viewId": view["id"], **settings}],
            selection="projectV2View { id }",
        )


def describe(gh: GitHub, project_id: str) -> None:
    """Set the short description and the README, and keep the project private.

    Args:
        gh: GitHub client.
        project_id: Project node id.
    """
    gh.mutate_many(
        "updateProjectV2",
        [
            {
                "projectId": project_id,
                "readme": README,
                "shortDescription": SHORT_DESCRIPTION,
                "public": False,
            }
        ],
        selection="projectV2 { id }",
    )


def fetch_progress(gh: GitHub) -> dict[int, tuple[str, float | None]]:
    """Each plan day's status and actual hours as recorded on the project board.

    Args:
        gh: GitHub client.

    Returns:
        Plan day → (workbook status, actual hours or None); days without an item are absent.
    """
    data = gh.graphql(
        """query($login: String!) { user(login: $login) {
      projectsV2(first: 50) { nodes { id title } } } }""",
        login=gh.owner,
    )
    project = next(p for p in data["user"]["projectsV2"]["nodes"] if p["title"] == TITLE)
    nodes = gh.graphql(PROGRESS_QUERY, id=project["id"])["node"]["items"]["nodes"]
    progress: dict[int, tuple[str, float | None]] = {}
    for node in nodes:
        if not node.get("day"):
            continue
        board = (node.get("status") or {}).get("name", "Backlog")
        actual = (node.get("actual") or {}).get("number")
        progress[int(node["day"]["number"])] = (BOARD_TO_WORKBOOK.get(board, "To do"), actual)
    return progress


def sync_project(gh: GitHub, *, apply: bool) -> None:
    """Bring the project in line with the plan.

    Args:
        gh: GitHub client.
        apply: Change GitHub; otherwise only print the plan.
    """
    if not apply:
        for phase, (low, high) in phase_ranges().items():
            print(f"phase    {phase}: days {low}–{high}")
        for it in weeks():
            print(f"week     {it['title']}: {it['startDate']} +{it['duration']}d")
        for name, layout, query_filter, _ in VIEWS:
            print(f"view     {name} [{layout}] {query_filter}")
        return
    project = find_or_create_project(gh)
    project_id = str(project["id"])
    fields = setup_fields(gh, project_id)
    item_of = add_items(gh, project_id)
    set_values(gh, project_id, fields, item_of)
    setup_views(gh, project_id, fields)
    describe(gh, project_id)
    print(f"done     {project['url']}")
