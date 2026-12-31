"""Render the plan as the planning workbook (``docs/planning/AD-Cyber-Range_Daily-Plan.xlsx``).

Sheets: Dashboard, Schedule, Spec coverage, RAM budget, Downloads and How to use. Every number a
reader may change (status, hours, measured RAM) is a yellow input cell; everything else is a formula
over those inputs, so the workbook stays consistent when edited by hand.

openpyxl writes formulas without cached results. ``fullCalcOnLoad`` makes Excel and LibreOffice
compute them on open; ``tools/README.md`` explains how to cache the values for other readers.
"""

import math
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from tools.planning import coverage, plan

DATE_FMT = "yyyy-mm-dd"
FONT = "Arial"
INK = "0B0B0B"
INK2 = "52514E"
HEADER_FILL = PatternFill("solid", fgColor="184F95")
EDIT_FILL = PatternFill("solid", fgColor="FFF4C2")
TRAINING_FILL = PatternFill("solid", fgColor="CDE2FB")
ROUTINE_FILL = PatternFill("solid", fgColor="F0EFEC")
GOOD, WARN, CRIT, NEUTRAL = "0CA30C", "FAB219", "D03B3B", "D9D8D3"
THIN = Side(style="thin", color="D9D8D3")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
TOP = Alignment(vertical="top", wrap_text=True)
CENTER_TOP = Alignment(vertical="top", horizontal="center", wrap_text=True)

STATUSES = ["To do", "In progress", "Done", "Blocked", "Deferred"]
# Plan day → (status, actual hours), mirrored from the project board (project.fetch_progress).
Progress = dict[int, tuple[str, float | None]]
# Status → (fill, text color); the status text is always in the cell, color only reinforces it.
STATUS_STYLES = [
    ("Done", GOOD, INK),
    ("In progress", WARN, INK),
    ("Blocked", CRIT, "FFFFFF"),
    ("Deferred", NEUTRAL, INK),
]

FIRST_DAY_ROW = 5  # Schedule: header on row 4, one row per task from row 5
SCHEDULE_HEAD = [
    "No.",
    "Date",
    "Wkd",
    "Phase",
    "Milestone",
    "Type",
    "Task",
    "Detailed steps",
    "Done when (deliverable)",
    "Est. hours",
    "Depends on",
    "Risks / tips",
    "Status",
    "Actual hours",
    "Notes",
]
SCHEDULE_WIDTHS = [6, 12, 6, 26, 11, 11, 36, 96, 38, 9, 11, 40, 15, 10, 32]
TASK_COLUMN = 7  # Schedule column G, shown in bold
AVAILABLE_ROW = 11  # RAM budget row with "Available for the scenario", shown in bold
FIRST_RESULT_COLUMN = 8  # RAM budget: computed columns start at H
FITS_COLUMN = 12  # RAM budget column L ("Fits?"), shown in bold
RAM_COLUMN = 4  # RAM budget column D (RAM per role), one decimal


def font(*, bold: bool = False, size: float = 10, color: str = INK, italic: bool = False) -> Font:
    """The workbook's single typeface at a given weight, size and color.

    Args:
        bold: Bold weight.
        size: Point size.
        color: RGB hex color.
        italic: Italic style.

    Returns:
        An openpyxl font.
    """
    return Font(name=FONT, bold=bold, size=size, color=color, italic=italic)


def header_row(ws: Worksheet, row: int, labels: list[str], widths: list[int] | None = None) -> None:
    """Write a blue header row and, optionally, the column widths.

    Args:
        ws: Target sheet.
        row: Row number of the header.
        labels: Header labels, from column A.
        widths: Column widths, from column A.
    """
    for i, label in enumerate(labels, start=1):
        cell = ws.cell(row=row, column=i, value=label)
        cell.font = font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)
        cell.border = BORDER
    for i, width in enumerate(widths or [], start=1):
        ws.column_dimensions[get_column_letter(i)].width = width


def _status_rule(ref: str, label: str, fill: str, color: str) -> FormulaRule:
    return FormulaRule(
        formula=[f'${ref}="{label}"'],
        fill=PatternFill("solid", fgColor=fill),
        font=Font(name=FONT, bold=True, color=color),
    )


def _text_lines(text: str, width: int) -> int:
    """Estimate wrapped lines; Arial 10 fits about 1.25 characters per column-width unit."""
    return sum(max(1, math.ceil(len(part) / width)) for part in text.split("\n"))


# ───────────────────────── Schedule ─────────────────────────
def _schedule_row(ws: Worksheet, r: int, number: int, progress: Progress) -> None:
    day = plan.DAYS[number - 1]
    status, actual = progress.get(number, ("To do", None))
    steps = "\n".join(f"{k}) {s}" for k, s in enumerate(day.steps, start=1))
    values = [
        number,
        f"=Dashboard!$C$4+{(plan.DATES[number] - plan.START).days}",
        f'=CHOOSE(WEEKDAY(B{r}),"Sun","Mon","Tue","Wed","Thu","Fri","Sat")',
        day.phase,
        day.milestone,
        day.kind,
        day.task,
        steps,
        day.done,
        day.hours,
        day.dep,
        day.risks,
        status,
        actual,
        None,
    ]
    for col, value in enumerate(values, start=1):
        cell = ws.cell(row=r, column=col, value=value)
        cell.font = font(bold=(col == TASK_COLUMN))
        cell.alignment = CENTER_TOP if col in (1, 2, 3, 5, 6, 10, 11, 13, 14) else TOP
        cell.border = BORDER
        if col in (13, 14, 15):
            cell.fill = EDIT_FILL
    ws.cell(row=r, column=2).number_format = DATE_FMT
    ws.cell(row=r, column=10).number_format = "0.0"
    ws.cell(row=r, column=14).number_format = "0.0"
    lines = max(
        _text_lines(steps, 116),
        _text_lines(day.done, 46),
        _text_lines(day.risks, 48),
        _text_lines(day.task, 42),
    )
    ws.row_dimensions[r].height = min(409, lines * 12.75 + 12)  # one line is about 12.75 pt


def _schedule_rules(ws: Worksheet, first: int, last: int) -> None:
    status = DataValidation(
        type="list",
        formula1='"' + ",".join(STATUSES) + '"',
        allow_blank=True,
        showErrorMessage=True,
        errorTitle="Invalid status",
        error="Pick a status from the list.",
    )
    ws.add_data_validation(status)
    status.add(f"M{first}:M{last}")
    hours = DataValidation(
        type="decimal",
        operator="between",
        formula1="0",
        formula2="16",
        allow_blank=True,
        showErrorMessage=True,
        error="Hours between 0 and 16.",
    )
    ws.add_data_validation(hours)
    hours.add(f"N{first}:N{last}")
    today_border = Border(
        top=Side(style="medium", color="184F95"), bottom=Side(style="medium", color="184F95")
    )
    ws.conditional_formatting.add(
        f"A{first}:O{last}",
        FormulaRule(
            formula=[f"$B{first}=TODAY()"],
            font=Font(name=FONT, bold=True, color=INK),
            border=today_border,
            stopIfTrue=False,
        ),
    )
    ws.conditional_formatting.add(
        f"A{first}:L{last}", FormulaRule(formula=[f'$F{first}="Training"'], fill=TRAINING_FILL)
    )
    ws.conditional_formatting.add(
        f"A{first}:L{last}",
        FormulaRule(formula=[f'$F{first}="Review"'], fill=ROUTINE_FILL),
    )
    for label, fill, color in STATUS_STYLES:
        ws.conditional_formatting.add(
            f"M{first}:M{last}", _status_rule(f"M{first}", label, fill, color)
        )


def fill_schedule(ws: Worksheet, progress: Progress | None = None) -> int:
    """Write one row per task, by date, with validation and conditional formatting.

    Args:
        ws: The Schedule sheet.
        progress: Status and actual hours per task; every task is "To do" without it.

    Returns:
        The last day row.
    """
    ws["A1"] = "AD Cyber Range · Day-by-day plan"
    ws["A1"].font = font(bold=True, size=14)
    ws["A2"] = (
        f"By date, up to {plan.PACE.tasks} tasks a day; the number names the task and does not "
        "change with its date. Status and Actual hours mirror the GitHub Project "
        "(make plan PROGRESS=1); edits typed here are lost when the file is regenerated. "
        "Dates come from Dashboard › Start date."
    )
    ws["A2"].font = font(italic=True, color=INK2)
    header_row(ws, 4, SCHEDULE_HEAD, SCHEDULE_WIDTHS)
    ws.row_dimensions[4].height = 30
    for r, number in enumerate(plan.TASKS, start=FIRST_DAY_ROW):
        _schedule_row(ws, r, number, progress or {})
    last = FIRST_DAY_ROW + len(plan.TASKS) - 1
    ws.freeze_panes = "D5"
    ws.auto_filter.ref = f"A4:O{last}"
    _schedule_rules(ws, FIRST_DAY_ROW, last)
    return last


# ───────────────────────── Dashboard ─────────────────────────
class _Ranges:
    """Absolute references to Schedule columns, for the dashboard formulas."""

    def __init__(self, first: int, last: int) -> None:
        self.first, self.last = first, last
        self.day, self.date = self._column("A"), self._column("B")
        self.phase, self.kind = self._column("D"), self._column("F")
        self.hours, self.status = self._column("J"), self._column("M")
        self.actual = self._column("N")

    def _column(self, col: str) -> str:
        return f"Schedule!${col}${self.first}:${col}${self.last}"


def _dashboard_header(ws: Worksheet, rng: _Ranges) -> None:
    ws.column_dimensions["A"].width = 2
    for col, width in zip("BCDEFGHI", [48, 16, 14, 14, 14, 14, 14, 14], strict=True):
        ws.column_dimensions[col].width = width
    ws["B1"] = "AD Cyber Range · Plan dashboard"
    ws["B1"].font = font(bold=True, size=16)
    ws["B2"] = (
        f'="Basic profile (16 GB host) · up to {plan.PACE.tasks} tasks a day, '
        f'{plan.PACE.trainings} of them trainings · "&COUNTA({rng.day})&" tasks"'
    )
    ws["B2"].font = font(italic=True, color=INK2)
    first, last = rng.first, rng.last
    params = [
        ("Start date", None),
        ("Today", "=TODAY()"),
        ("Tasks planned by today", f'=COUNTIF({rng.date},"<="&TODAY())'),
        ("End date", f"=MAX(Schedule!B{first}:B{last})"),
        (
            "Next task",
            f"=IFERROR(INDEX(Schedule!G{first}:G{last},"
            f'MATCH("To do",Schedule!M{first}:M{last},0)),"—")',
        ),
    ]
    for k, (label, formula) in enumerate(params):
        ws.cell(row=4 + k, column=2, value=label).font = font(bold=True)
        cell = ws.cell(row=4 + k, column=3, value=formula)
        cell.font = font()
        cell.alignment = Alignment(horizontal="left", vertical="center")
    ws["C4"] = plan.START
    ws["C4"].font = font(bold=True, color="0000FF")
    ws["C4"].fill = EDIT_FILL
    ws["C4"].comment = Comment(
        "Edit this to shift the whole plan. Review Sundays and holidays "
        "are positioned for a 2026-12-03 start.",
        "plan",
    )
    for r in (4, 5, 7):
        ws.cell(row=r, column=3).number_format = DATE_FMT
    ws.merge_cells("C8:I8")
    ws["C8"].alignment = Alignment(wrap_text=True, vertical="center")
    ws["C8"].font = font(bold=True)
    ws["B8"].alignment = Alignment(vertical="center")
    ws.row_dimensions[8].height = 30
    ws.row_dimensions[10].height = 26


def _dashboard_kpis(ws: Worksheet, rng: _Ranges) -> None:
    ws["B10"] = "Indicators"
    ws["B10"].font = font(bold=True, size=12)
    s, j, n = rng.status, rng.hours, rng.actual
    kpis = [
        ("Tasks in plan", f"=COUNTA({rng.day})", "0"),
        ("Done", f'=COUNTIF({s},"Done")', "0"),
        ("% done", "=IF(C12=0,0,D12/C12)", "0%"),
        ("Estimated hours", f"=SUM({j})", "0.0"),
        ("Actual hours", f"=SUM({n})", "0.0"),
        ("Variance (done)", f'=SUMIF({s},"Done",{n})-SUMIF({s},"Done",{j})', "+0.0;-0.0;0.0"),
    ]
    for k, (label, formula, fmt) in enumerate(kpis):
        head = ws.cell(row=11, column=3 + k, value=label)
        head.font = font(bold=True, color=INK2, size=9)
        head.alignment = Alignment(horizontal="center", wrap_text=True)
        value = ws.cell(row=12, column=3 + k, value=formula)
        value.font = font(bold=True, size=16)
        value.alignment = Alignment(horizontal="center")
        value.number_format = fmt
        value.border = BORDER
    ws.row_dimensions[11].height = 26
    ws.row_dimensions[12].height = 28
    ws["B12"] = "Overview"
    ws["B12"].font = font(color=INK2)
    ws["C13"] = (
        "Variance = actual minus estimated hours on finished days "
        "(positive = took longer than planned)."
    )
    ws["C13"].font = font(italic=True, size=8, color=INK2)


def _dashboard_phases(ws: Worksheet, rng: _Ranges) -> int:
    ws["B15"] = "Progress by phase"
    ws["B15"].font = font(bold=True, size=12)
    labels = ["Phase", "Tasks", "Done", "% done", "Est. hours", "Actual hours", "Start", "End"]
    for k, label in enumerate(labels):
        cell = ws.cell(row=16, column=2 + k, value=label)
        cell.font = font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")
    d, s, j, n, b = rng.phase, rng.status, rng.hours, rng.actual, rng.date
    for k, phase in enumerate(plan.PHASES):
        r = 17 + k
        row = [
            phase,
            f"=COUNTIF({d},B{r})",
            f'=COUNTIFS({d},B{r},{s},"Done")',
            f"=IF(C{r}=0,0,D{r}/C{r})",
            f"=SUMIF({d},B{r},{j})",
            f"=SUMIF({d},B{r},{n})",
            f"=_xlfn.MINIFS({b},{d},B{r})",
            f"=_xlfn.MAXIFS({b},{d},B{r})",
        ]
        for col, value in enumerate(row):
            cell = ws.cell(row=r, column=2 + col, value=value)
            cell.font = font()
            cell.border = BORDER
            cell.alignment = Alignment(horizontal="left" if col == 0 else "center")
        for col, fmt in ((5, "0%"), (6, "0.0"), (7, "0.0"), (8, DATE_FMT), (9, DATE_FMT)):
            ws.cell(row=r, column=col).number_format = fmt
    last = 17 + len(plan.PHASES) - 1
    total = last + 1
    ws.cell(row=total, column=2, value="Total").font = font(bold=True)
    for col, formula in [
        (3, f"=SUM(C17:C{last})"),
        (4, f"=SUM(D17:D{last})"),
        (5, f"=IF(C{total}=0,0,D{total}/C{total})"),
        (6, f"=SUM(F17:F{last})"),
        (7, f"=SUM(G17:G{last})"),
    ]:
        cell = ws.cell(row=total, column=col, value=formula)
        cell.font = font(bold=True)
        cell.alignment = Alignment(horizontal="center")
        cell.border = BORDER
    for col, fmt in ((5, "0%"), (6, "0.0"), (7, "0.0")):
        ws.cell(row=total, column=col).number_format = fmt
    ws.conditional_formatting.add(
        f"E17:E{last}",
        DataBarRule(
            start_type="num",
            start_value=0,
            end_type="num",
            end_value=1,
            color="2A78D6",
            showValue=True,
        ),
    )
    return total


def _dashboard_milestones(ws: Worksheet, rng: _Ranges, top: int) -> int:
    ws.cell(row=top, column=2, value="Milestones").font = font(bold=True, size=12)
    for k, label in enumerate(["Milestone", "Task", "Date", "Status"]):
        cell = ws.cell(row=top + 1, column=2 + k, value=label)
        cell.font = font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")
    for k, (label, day) in enumerate(plan.MILESTONE_MARKERS):
        r = top + 2 + k
        if day == plan.FIRST_TRAINING:
            ws["B9"] = "Days until the first training"
            ws["B9"].font = font(bold=True)
            ws["C9"] = f'=IF(D{r}<TODAY(),"already happened",D{r}-TODAY())'
            ws["C9"].font = font(bold=True, color="184F95")
            ws["C9"].alignment = Alignment(horizontal="left")
        values = [
            label,
            day,
            f"=INDEX({rng.date},MATCH(C{r},{rng.day},0))",
            f"=INDEX({rng.status},MATCH(C{r},{rng.day},0))",
        ]
        for col, value in enumerate(values):
            cell = ws.cell(row=r, column=2 + col, value=value)
            cell.font = font(bold=(col == 0 and "🎯" in label))
            cell.border = BORDER
            cell.alignment = Alignment(horizontal="left" if col == 0 else "center")
        ws.cell(row=r, column=4).number_format = DATE_FMT
    last = top + 1 + len(plan.MILESTONE_MARKERS)
    for label, fill, color in STATUS_STYLES:
        ws.conditional_formatting.add(
            f"E{top + 2}:E{last}", _status_rule(f"E{top + 2}", label, fill, color)
        )
    return last


def _dashboard_day_types(ws: Worksheet, rng: _Ranges, top: int) -> None:
    ws.cell(row=top, column=2, value="Task types").font = font(bold=True, size=12)
    kinds = [
        ("Build", "Builds the platform"),
        ("Training", "You as the student"),
        ("Review", "Sundays: close the week"),
    ]
    for k, (label, hint) in enumerate(kinds):
        r = top + 1 + k
        ws.cell(row=r, column=2, value=label).font = font()
        cell = ws.cell(row=r, column=3, value=f"=COUNTIF({rng.kind},B{r})")
        cell.font = font(bold=True)
        cell.alignment = Alignment(horizontal="center")
        ws.cell(row=r, column=4, value=hint).font = font(color=INK2, size=9)
        if label == "Training":
            ws.cell(row=r, column=2).fill = TRAINING_FILL
        if label == "Review":
            ws.cell(row=r, column=2).fill = ROUTINE_FILL
    legend_note = "Instructions and color legend: see the “How to use” sheet."
    ws.cell(row=top + len(kinds) + 2, column=2, value=legend_note).font = font(
        italic=True, color=INK2
    )


def fill_dashboard(ws: Worksheet, first: int, last: int) -> None:
    """Write the start date, indicators, phase progress, milestones and day types.

    Args:
        ws: The Dashboard sheet.
        first: First day row on the Schedule sheet.
        last: Last day row on the Schedule sheet.
    """
    rng = _Ranges(first, last)
    _dashboard_header(ws, rng)
    _dashboard_kpis(ws, rng)
    total = _dashboard_phases(ws, rng)
    milestones_last = _dashboard_milestones(ws, rng, total + 2)
    _dashboard_day_types(ws, rng, milestones_last + 2)


# ───────────────────────── Spec coverage ─────────────────────────
COVERAGE_GROUPS = [
    ("Sections of the specification", coverage.SECTIONS),
    ("Requirements, gates and acceptance criteria", coverage.CRITERIA),
    ("Commands", coverage.COMMANDS),
    ("Scenario families", coverage.FAMILIES),
    ("CRTE learning objectives", coverage.CRTE),
]


def _coverage_row(ws: Worksheet, r: int, requirement: coverage.Requirement, rng: _Ranges) -> None:
    numbers = requirement.numbers()
    # Tasks done ahead of the pace can have later dates than the open ones.
    last = max(numbers, key=lambda n: (n in plan.OPEN, plan.ORDER.index(n)), default=None)
    values = [
        requirement.ref,
        requirement.text,
        ", ".join(str(number) for number in numbers) or "—",
        last,
        f"=INDEX({rng.date},MATCH(D{r},{rng.day},0))" if numbers else None,
        f"=INDEX({rng.status},MATCH(D{r},{rng.day},0))" if numbers else "Not planned",
        requirement.note,
    ]
    for col, value in enumerate(values, start=1):
        cell = ws.cell(row=r, column=col, value=value)
        cell.font = font(bold=(col == 1))
        cell.alignment = CENTER_TOP if col in (4, 5, 6) else TOP
        cell.border = BORDER
    ws.cell(row=r, column=5).number_format = DATE_FMT
    lines = max(
        _text_lines(requirement.text, 62),
        _text_lines(str(values[2]), 38),
        _text_lines(requirement.note, 50),
    )
    ws.row_dimensions[r].height = lines * 12.75 + 6


def fill_coverage(ws: Worksheet, first: int, last: int) -> None:
    """Write one row per requirement of the specification, with the days that deliver it.

    Args:
        ws: The Spec coverage sheet.
        first: First day row on the Schedule sheet.
        last: Last day row on the Schedule sheet.
    """
    rng = _Ranges(first, last)
    ws["A1"] = "Where the plan covers the specification (v1.3)"
    ws["A1"].font = font(bold=True, size=14)
    ws["A2"] = (
        "Each row is something the specification asks for. It is delivered when its last task is "
        "done. “Not planned” rows say why."
    )
    ws["A2"].font = font(italic=True, color=INK2)
    head = ["Reference", "What it asks for", "Tasks", "Last one", "Date", "Status", "Note"]
    header_row(ws, 4, head, [16, 62, 38, 10, 12, 14, 50])
    r = 5
    for group, requirements in COVERAGE_GROUPS:
        ws.cell(row=r, column=2, value=group).font = font(bold=True)
        for col in range(1, len(head) + 1):
            ws.cell(row=r, column=col).fill = ROUTINE_FILL
        r += 1
        for requirement in requirements:
            _coverage_row(ws, r, requirement, rng)
            r += 1
    ws.freeze_panes = "C5"
    ws.auto_filter.ref = f"A4:G{r - 1}"
    for label, fill, color in STATUS_STYLES:
        ws.conditional_formatting.add(f"F5:F{r - 1}", _status_rule("F5", label, fill, color))


# ───────────────────────── RAM budget ─────────────────────────
def _ram_parameters(ws: Worksheet) -> None:
    for k, label in enumerate(["Parameter", "Value", "Unit"]):
        cell = ws.cell(row=4, column=1 + k, value=label)
        cell.font = font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
    ws["D4"] = "Source / note"
    ws["D4"].font = font(bold=True, color="FFFFFF")
    ws["D4"].fill = HEADER_FILL
    ws.merge_cells("D4:L4")
    rows = [(*row, True) for row in plan.RAM_INPUTS] + [
        ("Margin in GB", "=B5*B9", "GB", "Calculated.", False),
        (
            "Available for the scenario",
            "=B5-B6-B7-B8-B10",
            "GB",
            "Calculated: the limit `adlab plan` enforces.",
            False,
        ),
    ]
    for k, (label, value, unit, note, editable) in enumerate(rows):
        r = 5 + k
        ws.cell(row=r, column=1, value=label).font = font(bold=(r == AVAILABLE_ROW))
        cell = ws.cell(row=r, column=2, value=value)
        cell.font = font(bold=(r == AVAILABLE_ROW), color="0000FF" if editable else INK)
        if editable:
            cell.fill = EDIT_FILL
        cell.number_format = "0%" if unit == "%" else "0.0"
        cell.border = BORDER
        ws.cell(row=r, column=3, value=unit).font = font(color=INK2)
        ws.cell(row=r, column=4, value=note).font = font(color=INK2, size=9)
        ws.merge_cells(start_row=r, start_column=4, end_row=r, end_column=12)


def _ram_roles(ws: Worksheet) -> None:
    ws["A13"] = "Budget per role (edit after measuring)"
    ws["A13"].font = font(bold=True, size=12)
    for k, label in enumerate(["Role", "Template", "vCPU", "RAM (GB)", "Disk (GB)"]):
        cell = ws.cell(row=14, column=1 + k, value=label)
        cell.font = font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
    ws["F14"] = "Note"
    ws["F14"].font = font(bold=True, color="FFFFFF")
    ws["F14"].fill = HEADER_FILL
    ws.merge_cells("F14:L14")
    for k, (label, template, cpu, mem, disk, note) in enumerate(plan.ROLES):
        r = 15 + k
        ws.cell(row=r, column=1, value=label).font = font()
        ws.cell(row=r, column=2, value=template).font = font(color=INK2, size=9)
        for col, value in [(3, cpu), (4, mem), (5, disk)]:
            cell = ws.cell(row=r, column=col, value=value)
            cell.font = font(color="0000FF")
            cell.fill = EDIT_FILL
            cell.border = BORDER
            cell.number_format = "0.0" if col == RAM_COLUMN else "0"
        ws.cell(row=r, column=6, value=note).font = font(color=INK2, size=9)
        ws.merge_cells(start_row=r, start_column=6, end_row=r, end_column=12)


def _ram_fit_header(ws: Worksheet) -> None:
    ws["A22"] = "Does it fit? (number of VMs per role in each scenario)"
    ws["A22"].font = font(bold=True, size=12)
    ws["A23"] = "RAM per role (GB) →"
    ws["A24"] = "Disk per role (GB) →"
    for r in (23, 24):
        ws.cell(row=r, column=1).font = font(italic=True, color=INK2)
        ws.cell(row=r, column=1).alignment = Alignment(horizontal="right")
    for k, col in enumerate("CDEFG"):
        ws[f"{col}23"] = f"=D{15 + k}"
        ws[f"{col}24"] = f"=E{15 + k}"
        for r in (23, 24):
            ws[f"{col}{r}"].font = font(color=INK2)
            ws[f"{col}{r}"].alignment = Alignment(horizontal="center")
            ws[f"{col}{r}"].number_format = "0.0"
    head = [
        "Scenario",
        "VMs in catalog",
        "DC",
        "Member",
        "App / file",
        "Win11 WS",
        "Alt. WS",
        "VMs",
        "Total RAM (GB)",
        "Provisioned disk (GB)",
        "Headroom (GB)",
        "Fits?",
        "Matches catalog?",
    ]
    for k, label in enumerate(head):
        cell = ws.cell(row=25, column=1 + k, value=label)
        cell.font = font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", wrap_text=True, vertical="center")
    ws.row_dimensions[25].height = 30


def _ram_scenario_row(ws: Worksheet, r: int, scenario: tuple[str, int, list[int]]) -> None:
    label, in_catalog, counts = scenario
    ws.cell(row=r, column=1, value=label).font = font(bold=label.startswith("AD-0"))
    ws.cell(row=r, column=2, value=in_catalog).font = font(color="0000FF")
    for j, count in enumerate(counts):
        cell = ws.cell(row=r, column=3 + j, value=count)
        cell.font = font(color="0000FF")
        cell.fill = EDIT_FILL
    ws.cell(row=r, column=8, value=f"=SUM(C{r}:G{r})")
    ws.cell(row=r, column=9, value=f"=SUMPRODUCT($C$23:$G$23,C{r}:G{r})")
    ws.cell(row=r, column=10, value=f"=SUMPRODUCT($C$24:$G$24,C{r}:G{r})")
    ws.cell(row=r, column=11, value=f"=$B$11-I{r}")
    ws.cell(row=r, column=12, value=f'=IF(I{r}<=$B$11,"Fits","Does not fit")')
    ws.cell(row=r, column=13, value=f'=IF(H{r}=B{r},"OK","Mismatch")')
    for col in range(1, 14):
        cell = ws.cell(row=r, column=col)
        cell.border = BORDER
        if col > 1:
            cell.alignment = Alignment(horizontal="center")
        if col >= FIRST_RESULT_COLUMN:
            cell.font = font(bold=(col == FITS_COLUMN))
    for col in (9, 11):
        ws.cell(row=r, column=col).number_format = "0.0;[Red]-0.0"
    ws.cell(row=r, column=10).number_format = "0"


def _ram_scenarios(ws: Worksheet) -> None:
    _ram_fit_header(ws)
    for k, scenario in enumerate(plan.SCENARIOS):
        _ram_scenario_row(ws, 26 + k, scenario)
    last = 26 + len(plan.SCENARIOS) - 1
    ws.conditional_formatting.add(
        f"L26:L{last}",
        FormulaRule(formula=['$L26="Fits"'], fill=PatternFill("solid", fgColor=GOOD)),
    )
    ws.conditional_formatting.add(
        f"L26:L{last}",
        FormulaRule(
            formula=['$L26="Does not fit"'],
            fill=PatternFill("solid", fgColor=CRIT),
            font=Font(name=FONT, bold=True, color="FFFFFF"),
        ),
    )
    ws.conditional_formatting.add(
        f"M26:M{last}",
        FormulaRule(formula=['$M26="Mismatch"'], font=Font(name=FONT, bold=True, color=CRIT)),
    )
    notes = [
        "Notes:",
        "• Each Windows VM is resident for its whole allocation (measured on day 18), so the "
        "totals are the host's real cost.",
        "• KSM (page sharing between identical Windows VMs) freed about 1 GiB with three VMs on "
        "day 18, forced on; it is left out of the math as headroom.",
        "• Provisioned disk is a ceiling: linked clones on LVM-thin use much less. Add the "
        "templates (~3 × 20–30 GB).",
        "• “Reference” rows: the Intermediate level needs a second node; the CRTE labs do not.",
        "• The engine's compiler (day 33) uses the same math to reject plans before provisioning.",
    ]
    for k, text in enumerate(notes):
        ws.cell(row=last + 2 + k, column=1, value=text).font = font(
            bold=(k == 0), color=INK2 if k else INK, size=9
        )


def fill_ram_budget(ws: Worksheet) -> None:
    """Write the measured inputs, the per-role budget and the per-scenario fit check.

    Args:
        ws: The RAM budget sheet.
    """
    ws.column_dimensions["A"].width = 46
    widths = [11, 9, 9, 11, 11, 11, 9, 12, 13, 11, 12, 12]
    for col, width in zip("BCDEFGHIJKLM", widths, strict=True):
        ws.column_dimensions[col].width = width
    ws["A1"] = "RAM budget · Basic profile"
    ws["A1"].font = font(bold=True, size=14)
    ws["A2"] = (
        f"Yellow = edit with measured values (days 1, 18 and {plan.day_number('AD-03-pilot')}). "
        "Everything else is calculated. Ranges come from specification v1.3, §7 and §12.3."
    )
    ws["A2"].font = font(italic=True, color=INK2)
    _ram_parameters(ws)
    _ram_roles(ws)
    _ram_scenarios(ws)


# ───────────────────────── Downloads and How to use ─────────────────────────
def fill_downloads(ws: Worksheet) -> None:
    """Write the media and tools to fetch, with their verification results.

    Args:
        ws: The Downloads sheet.
    """
    header_row(
        ws,
        3,
        [
            "#",
            "Item",
            "Used for (day)",
            "Official source",
            "Suggested version",
            "Approx. size",
            "Checksum OK?",
            "Version downloaded",
            "Notes",
        ],
        [4, 38, 34, 50, 20, 18, 13, 16, 30],
    )
    ws["A1"] = "Downloads and versions (initial version matrix · day 2)"
    ws["A1"].font = font(bold=True, size=14)
    ws["B2"] = (
        "Yellow = fill in. Verify the SHA-256 on the vendor's own page. "
        "The project never redistributes Windows media."
    )
    ws["B2"].font = font(italic=True, color=INK2)
    for k, row in enumerate(plan.DOWNLOADS):
        r = 4 + k
        status = plan.DOWNLOAD_STATUS.get(row[0], (None, None, None))
        for j, value in enumerate([k + 1, *row, *status]):
            cell = ws.cell(row=r, column=1 + j, value=value)
            cell.font = font(bold=(j == 1))
            cell.border = BORDER
            cell.alignment = TOP
            if j in (6, 7, 8):
                cell.fill = EDIT_FILL
        ws.cell(row=r, column=4).hyperlink = row[2]
        ws.cell(row=r, column=4).font = font(color="1C5CAB")
    checked = DataValidation(type="list", formula1='"Yes,No,N/A"', allow_blank=True)
    ws.add_data_validation(checked)
    checked.add(f"G4:G{3 + len(plan.DOWNLOADS)}")
    ws.freeze_panes = "C4"


def fill_howto(ws: Worksheet) -> None:
    """Write the usage notes and the color legend.

    Args:
        ws: The How to use sheet.
    """
    ws.column_dimensions["A"].width = 2
    ws.column_dimensions["B"].width = 28
    ws.column_dimensions["C"].width = 110
    ws["B1"] = "How to use this workbook"
    ws["B1"].font = font(bold=True, size=16)
    for k, (title, text) in enumerate(plan.HOWTO):
        r = 3 + k
        head = ws.cell(row=r, column=2, value=title)
        head.font = font(bold=True)
        head.alignment = TOP
        body = ws.cell(row=r, column=3, value=text)
        body.font = font()
        body.alignment = TOP
        ws.row_dimensions[r].height = max(1, math.ceil(len(text) / 105)) * 13 + 8
    legend_row = 3 + len(plan.HOWTO) + 1
    ws.cell(row=legend_row, column=2, value="Visual legend").font = font(bold=True, size=12)
    legend = [
        ("You fill this in", EDIT_FILL, INK),
        ("Training day", TRAINING_FILL, INK),
        ("Review day", ROUTINE_FILL, INK),
        ("Done", PatternFill("solid", fgColor=GOOD), INK),
        ("In progress", PatternFill("solid", fgColor=WARN), INK),
        ("Blocked", PatternFill("solid", fgColor=CRIT), "FFFFFF"),
        ("Deferred", PatternFill("solid", fgColor=NEUTRAL), INK),
    ]
    for k, (label, fill, color) in enumerate(legend):
        cell = ws.cell(row=legend_row + 1 + k, column=2, value=label)
        cell.fill = fill
        cell.font = font(bold=True, color=color)
        cell.border = BORDER


def _print_setup(wb: Workbook, schedule: Worksheet) -> None:
    for ws in wb.worksheets:
        ws.sheet_view.showGridLines = False
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_options.horizontalCentered = True
    schedule.print_title_rows = "4:4"
    wb["Spec coverage"].print_title_rows = "4:4"
    schedule.sheet_view.zoomScale = 90


def build_workbook(progress: Progress | None = None) -> Workbook:
    """Build the planning workbook in memory.

    Args:
        progress: Status and actual hours per day, from the project board.

    Returns:
        The workbook, ready to save.
    """
    wb = Workbook()
    dashboard = wb.active
    dashboard.title = "Dashboard"
    schedule = wb.create_sheet("Schedule")
    covered = wb.create_sheet("Spec coverage")
    ram = wb.create_sheet("RAM budget")
    downloads = wb.create_sheet("Downloads")
    howto = wb.create_sheet("How to use")
    last = fill_schedule(schedule, progress)
    fill_dashboard(dashboard, FIRST_DAY_ROW, last)
    fill_coverage(covered, FIRST_DAY_ROW, last)
    fill_ram_budget(ram)
    fill_downloads(downloads)
    fill_howto(howto)
    _print_setup(wb, schedule)
    wb.calculation.fullCalcOnLoad = True  # formulas have no cached values until opened
    wb.active = 0
    return wb


def save_workbook(path: Path, progress: Progress | None = None) -> Path:
    """Build the workbook from the plan and save it.

    Args:
        path: Destination ``.xlsx`` file.
        progress: Status and actual hours per day, from the project board.

    Returns:
        The path written.
    """
    build_workbook(progress=progress).save(path)
    return path
