"""The GitHub Project (v2) that tracks the plan: fields, views, items and their values.

Idempotent: re-running reuses the project, fields, items and views it finds by name. Fields the
plan owns (Day, Planned date, Phase, Kind, Estimate) are rewritten from ``plan.py``; fields the
maintainer owns (Status, Week, Actual) are only set on items that have no value yet, so a re-run
never undoes progress or a rescheduled week.

The API cannot set a view's grouping, sorting or roadmap dates, nor the project workflows; the
project README lists those clicks.
"""

import bisect
import datetime as dt
import itertools
import re

from tools.planning import plan
from tools.planning.github import JSON, GitHub
from tools.planning.issues import existing_issues, milestones

TITLE = "AD Cyber Range"
END = plan.END
SHORT_DESCRIPTION = (
    f"Build and training plan for the whole specification: {len(plan.TASKS)} tasks from "
    f"{plan.START} to {END}, in {len(milestones())} milestones."
)

# (name, color, description, GitHub default it replaces). Keeping the default option ids keeps
# the built-in "item closed" and "pull request merged" workflows landing on Done.
STATUS_OPTIONS = [
    ("Backlog", "GRAY", "Planned, not started yet", "Todo"),
    ("Today", "BLUE", "The one task you are working on now", "In Progress"),
    ("In review", "PURPLE", "PR open, waiting for green CI and your own review", None),
    ("Blocked", "RED", "Waiting on something; see the latest issue comment", None),
    ("Done", "GREEN", "Merged and closed", "Done"),
]
PHASE_COLORS = dict(
    zip(
        plan.PHASES,
        itertools.chain(
            ["GRAY"],
            itertools.cycle(["BLUE", "GREEN", "YELLOW", "ORANGE", "RED", "PINK", "PURPLE"]),
        ),
        strict=False,
    )
) | {plan.ROUTINE: "GRAY"}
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

One issue per task, from {start} to {end}, generated from the same source as
`docs/planning/AD-Cyber-Range_Daily-Plan.xlsx`. The issue says *what* to do (steps, done-when,
dependencies, risks); this project says *when* and *where it stands*.

**D01 to D{last} are names, not dates.** A task keeps its number when the pace changes; its Planned
date and Week are what move. The numbers without an issue are holidays, and reviews that a faster
pace made unnecessary. A task that joined the plan later has a number after the last one: the CRTE
track starts at D{crte} and is done after the Advanced level.

The plan covers the whole specification: the workbook's **Spec coverage** sheet lists every
section, gate, criterion, command and family with the days that deliver it.

**The Plan view is in the order of the work.** A family is always the same: its **study text** and
public design, then its **lab**, then your **blind engagement**.

## Daily routine (up to {tasks} tasks, {trainings} of them trainings)

1. Open **This week** and move the next issue to **Today**. Only one issue is in Today at a time.
2. Create the branch named in the issue footer (`feat/dNN-…`) and tick the steps as you go.
3. Run `make lint validate test`, then open a PR whose description says `Closes #N`.
   Move the item to **In review** while CI runs and you reread the diff.
4. Merge. The issue closes and the item moves to **Done** by itself. Fill in **Actual (h)**.
   Then take the next issue.
5. The host holds one run: test a lab before a training starts or after its report, never beside it.
6. Stuck? Set **Blocked**, add the `blocked` label and leave a comment saying what you are
   waiting for.

## Sundays

The review issue closes the week: catch up on anything left in Today or Blocked, take backups,
update **Actual (h)**, and post a project status update (On track / At risk / Off track).

## Falling behind, or ahead

Do not rewrite **Planned date**: it is the baseline, and only a change of the plan itself moves it.
Move the item to another **Week** instead, so the Roadmap shows the difference honestly. When a
whole week is off, change `PACE` in `tools/planning/plan.py`: every open date follows.

## Decisions that wait for you

- **Second node ({node})**: when the laptop arrives. Without it, AD-08 uses plan B.
- **Third node ({third})**: when your new PC frees the i7-4790. Without it, families above about
  15 GB wait.
- **Capacity ({capacity})**: what runs at home and what in a cheap cloud, within US$ 20 a month.
  Nothing is bought and no cloud account is opened before it.
- **AWS ({aws})**: you open the account, if the capacity decision still needs it.
- **Entra ID and Azure ({tenant})**: you open the lab's own tenant and subscription, for AD-41 and
  AD-42 only.
- **The controlled egress ({egress})**: you approve the gateway's plan before it is applied.

## Fields

| Field | Meaning |
|---|---|
| Status | Backlog → Today → In review → Done, or Blocked |
| Day | The task's number (1–{last}); the issue title starts with it |
| Planned date | Baseline date from the plan; never edited by hand |
| Week | Mon–Sun iteration; week 1 is the short Thu–Sun start. Move this when you slip |
| Phase | F0 Preparation … F23 Third node, plus the review routine; numbers are names |
| Kind | Build, Training or Review |
| Estimate (h) / Actual (h) | Planned vs. real effort, to calibrate later phases |

## Milestones

{milestones}

## Views

| View | Use it for |
|---|---|
| Plan | Everything, in the order of the work |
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
    ... on ProjectV2IterationField { configuration {
      iterations { id title startDate } completedIterations { id title startDate } } }
  } }
} } }"""
ITEMS_QUERY = """
query($id: ID!, $after: String) { node(id: $id) { ... on ProjectV2 {
  items(first: 100, after: $after) { pageInfo { hasNextPage endCursor } nodes { id
    content { ... on Issue { number title } }
    day: fieldValueByName(name: "Day") { ... on ProjectV2ItemFieldNumberValue { number } }
    planned: fieldValueByName(name: "Planned date") { ... on ProjectV2ItemFieldDateValue { date } }
    phase: fieldValueByName(name: "Phase") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
    kind: fieldValueByName(name: "Kind") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
    estimate: fieldValueByName(name: "Estimate (h)") {
      ... on ProjectV2ItemFieldNumberValue { number } }
    status: fieldValueByName(name: "Status") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
    week: fieldValueByName(name: "Week") { ... on ProjectV2ItemFieldIterationValue { title } }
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


def readme() -> str:
    """The project's README, with the numbers and dates of the current plan.

    Returns:
        Markdown.
    """

    def span(first: str, last: str) -> str:
        start, end = plan.day_number(first), plan.day_number(last)
        return f"D{start}–D{end}, from {plan.DATES[start]}"

    def when(key: str) -> str:
        return f"D{plan.day_number(key)}, {plan.DATES[plan.day_number(key)]}"

    return README.format(
        last=len(plan.DAYS),
        start=plan.START,
        end=END,
        node=span("node-inventory", "node-capacity"),
        third=span("third-node-base", "third-node-capacity"),
        tasks=plan.PACE.tasks,
        trainings=plan.PACE.trainings,
        capacity=when("capacity-decision"),
        aws=span("aws-account", "aws-pilots"),
        tenant=when("entra-tenant"),
        egress=when("cloud-egress"),
        crte=plan.day_number("crte-level"),
        milestones="\n".join(f"- **{title}**: {due}" for title, due, _ in milestones()),
    )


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
    for number in sorted(plan.DATES):
        day = plan.DAYS[number - 1]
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
            "color": PHASE_COLORS[phase],
            "description": "Sunday reviews, every 7 days from day 4"
            if phase == plan.ROUTINE
            else f"Plan days {low}–{high}",
        }
        for phase, (low, high) in phase_ranges().items()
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
        elif name == "Week":
            extend_weeks(gh, project_id, fields[name], weeks())
    return _fields(gh, project_id)


def _iterations(week_field: dict[str, JSON]) -> list[dict[str, JSON]]:
    configuration = week_field["configuration"]
    return [*configuration["completedIterations"], *configuration["iterations"]]


def extend_weeks(
    gh: GitHub, project_id: str, field: dict[str, JSON], wanted: list[dict[str, JSON]]
) -> None:
    """Add the weeks a longer plan needs, keeping the week each item is in.

    The API replaces the whole list of iterations and gives every one a new id, which empties the
    field on every item: the items' weeks are read first and written back by title.

    Args:
        gh: GitHub client.
        project_id: Project node id.
        field: The Week field, as the board has it.
        wanted: The iterations the plan needs.
    """
    if {str(w["title"]) for w in wanted} <= {str(it["title"]) for it in _iterations(field)}:
        return
    week_of = {
        str(item["id"]): str(item["week"]["title"])
        for item in _items(gh, ITEMS_QUERY, project_id)
        if item["week"]
    }
    gh.mutate_many(
        "updateProjectV2Field",
        [
            {
                "fieldId": field["id"],
                "iterationConfiguration": {
                    "startDate": wanted[0]["startDate"],
                    "duration": 7,
                    "iterations": wanted,
                },
            }
        ],
        selection=FIELD_SELECTION,
    )
    renewed = {
        str(it["title"]): str(it["id"]) for it in _iterations(_fields(gh, project_id)["Week"])
    }
    gh.mutate_many(
        "updateProjectV2ItemFieldValue",
        [
            {
                "projectId": project_id,
                "itemId": item_id,
                "fieldId": field["id"],
                "value": {"iterationId": renewed[title]},
            }
            for item_id, title in week_of.items()
        ],
        selection="clientMutationId",
        chunk=15,
    )
    print(f"updated  field Week: {len(wanted)} weeks, {len(week_of)} items kept theirs")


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


def _items(gh: GitHub, query: str, project_id: str) -> list[JSON]:
    """Every item of the board, page by page."""
    nodes: list[JSON] = []
    cursor: dict[str, str] = {}
    while True:
        page = gh.graphql(query, id=project_id, **cursor)["node"]["items"]
        nodes += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return nodes
        cursor = {"after": str(page["pageInfo"]["endCursor"])}


def _moves(current: list[str], wanted: list[str]) -> list[tuple[str, str | None]]:
    """The fewest moves that turn one order into the other, as ``(item, the item before it)``."""
    place = {item: index for index, item in enumerate(wanted)}
    # The longest run already in order stays (longest increasing subsequence); the rest move once.
    ends: list[str] = []
    before: dict[str, str | None] = {}
    for item in current:
        length = bisect.bisect_left(ends, place[item], key=place.__getitem__)
        before[item] = ends[length - 1] if length else None
        ends[length : length + 1] = [item]
    kept, item_kept = set(), ends[-1] if ends else None
    while item_kept is not None:
        kept.add(item_kept)
        item_kept = before[item_kept]
    return [
        (item, wanted[index - 1] if index else None)
        for index, item in enumerate(wanted)
        if item not in kept
    ]


def add_items(gh: GitHub, project_id: str) -> dict[int, dict[str, JSON]]:
    """Add the plan issues the project lacks, and keep the manual order equal to day order.

    Args:
        gh: GitHub client.
        project_id: Project node id.

    Returns:
        Plan day → project item, with its field values.
    """
    issues = existing_issues(gh)
    on_board = {item["content"].get("number") for item in _items(gh, ITEMS_QUERY, project_id)}
    missing = [d for d in sorted(issues) if issues[d]["number"] not in on_board]
    gh.mutate_many(
        "addProjectV2ItemById",
        [{"projectId": project_id, "contentId": issues[d]["id"]} for d in missing],
        selection="item { id }",
    )
    items = _items(gh, ITEMS_QUERY, project_id)
    by_issue = {item["content"].get("number"): item for item in items}
    item_of = {d: by_issue[issues[d]["number"]] for d in plan.ORDER if d in issues}
    wanted = [str(item["id"]) for item in item_of.values()]
    others = [str(item["id"]) for item in items if str(item["id"]) not in set(wanted)]
    moves = _moves([str(item["id"]) for item in items], wanted + others)
    # Repositioning is slow server-side: one call per request, and only for what is out of place.
    gh.mutate_many(
        "updateProjectV2ItemPosition",
        [
            {"projectId": project_id, "itemId": item} | ({"afterId": after} if after else {})
            for item, after in moves
        ],
        selection="clientMutationId",
        chunk=1,
    )
    print(f"items    {len(item_of)} in day order ({len(missing)} added, {len(moves)} moved)")
    return item_of


def _week_of(date: dt.date) -> str:
    return next(
        str(week["title"])
        for week in reversed(weeks())
        if dt.date.fromisoformat(str(week["startDate"])) <= date
    )


def _changed_values(number: int, item: dict[str, JSON], *, replan: bool = False) -> dict[str, JSON]:
    """The plan's values an item lacks; Status and Week only when they are empty.

    A replan also moves the Week of what is still in the Backlog.
    """
    day = plan.DAYS[number - 1]
    date = plan.DATES[number]
    owned = {
        "Day": ("day", "number", number),
        "Planned date": ("planned", "date", date.isoformat()),
        "Phase": ("phase", "name", day.phase),
        "Kind": ("kind", "name", day.kind),
        "Estimate (h)": ("estimate", "number", day.hours),
    }
    changed: dict[str, JSON] = {
        field: value
        for field, (alias, attribute, value) in owned.items()
        if (item.get(alias) or {}).get(attribute) != value
    }
    if not item.get("status"):
        changed["Status"] = "Backlog"
    status = (item.get("status") or {}).get("name")
    current = (item.get("week") or {}).get("title")
    if not current or (replan and status == "Backlog" and current != _week_of(date)):
        changed["Week"] = _week_of(date)
    return changed


def set_values(
    gh: GitHub,
    project_id: str,
    fields: dict[str, dict[str, JSON]],
    item_of: dict[int, dict[str, JSON]],
    *,
    replan: bool = False,
) -> None:
    """Write the plan's fields where they differ; Status and Week only where they are empty.

    Args:
        gh: GitHub client.
        project_id: Project node id.
        fields: Fields by name (from ``setup_fields``).
        item_of: Plan day → item (from ``add_items``).
        replan: Also move the Week of the items still in the Backlog.
    """
    ids = {
        name: {str(o["name"]): str(o["id"]) for o in fields[name]["options"]}
        for name in ("Status", "Phase", "Kind")
    }
    ids["Week"] = {str(it["title"]): str(it["id"]) for it in _iterations(fields["Week"])}
    updates: list[dict[str, JSON]] = []
    for number, item in item_of.items():
        for name, value in _changed_values(number, item, replan=replan).items():
            if name in ("Status", "Phase", "Kind"):
                written: dict[str, JSON] = {"singleSelectOptionId": ids[name][str(value)]}
            elif name == "Week":
                written = {"iterationId": ids[name][str(value)]}
            else:
                written = {"date" if name == "Planned date" else "number": value}
            updates.append(
                {
                    "projectId": project_id,
                    "itemId": item["id"],
                    "fieldId": fields[name]["id"],
                    "value": written,
                }
            )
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
                "readme": readme(),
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
    nodes = _items(gh, ITEMS_QUERY, str(project["id"]))
    progress: dict[int, tuple[str, float | None]] = {}
    for node in nodes:
        if not node.get("day"):
            continue
        board = (node.get("status") or {}).get("name", "Backlog")
        actual = (node.get("actual") or {}).get("number")
        progress[int(node["day"]["number"])] = (BOARD_TO_WORKBOOK.get(board, "To do"), actual)
    return progress


def sync_project(gh: GitHub, *, apply: bool, replan: bool = False) -> None:
    """Bring the project in line with the plan.

    Args:
        gh: GitHub client.
        apply: Change GitHub; otherwise only print the plan.
        replan: Also move the Week of the items still in the Backlog.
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
    set_values(gh, project_id, fields, item_of, replan=replan)
    setup_views(gh, project_id, fields)
    describe(gh, project_id)
    print(f"done     {project['url']}")
