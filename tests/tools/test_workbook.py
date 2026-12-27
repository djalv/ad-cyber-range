"""The planning workbook: sheets, one row per day, formulas and the RAM budget arithmetic."""

import pytest

pytest.importorskip("openpyxl")

from tools.planning import coverage, plan  # after the optional-dependency check
from tools.planning.workbook import FIRST_DAY_ROW, build_workbook


@pytest.fixture(scope="module")
def wb():
    return build_workbook()


def test_sheets_in_order(wb):
    assert wb.sheetnames == [
        "Dashboard",
        "Schedule",
        "Spec coverage",
        "RAM budget",
        "Downloads",
        "How to use",
    ]


def test_one_schedule_row_per_day(wb):
    ws = wb["Schedule"]
    last = FIRST_DAY_ROW + len(plan.DAYS) - 1

    assert ws.cell(FIRST_DAY_ROW, 1).value == 1
    assert ws.cell(last, 1).value == len(plan.DAYS)
    assert ws.cell(last + 1, 1).value is None
    assert ws.cell(FIRST_DAY_ROW, 7).value == plan.DAYS[0].task


def test_one_coverage_row_per_requirement(wb):
    ws = wb["Spec coverage"]
    by_ref = {row[0].value: row for row in ws.iter_rows(min_row=5) if row[0].value}

    assert list(by_ref) == [requirement.ref for requirement in coverage.REQUIREMENTS]
    assert str(plan.day_number("access")) in str(by_ref["N-02"][2].value)


def test_a_requirement_is_delivered_on_its_last_day(wb):
    ws = wb["Spec coverage"]
    row = next(row for row in ws.iter_rows(min_row=5) if row[0].value == "N-02")

    assert row[3].value == plan.day_number("m1-acceptance")


def test_formula_count_is_stable(wb):
    formulas = sum(
        isinstance(cell.value, str) and cell.value.startswith("=")
        for ws in wb.worksheets
        for row in ws.iter_rows()
        for cell in row
    )

    assert formulas == 1266


def test_formulas_are_computed_when_opened(wb):
    assert wb.calculation.fullCalcOnLoad is True


def test_ram_budget_subtracts_every_reservation(wb):
    ws = wb["RAM budget"]

    assert ws["B5"].value == 15.5
    assert ws["B11"].value == "=B5-B6-B7-B8-B10"
    assert ws["A11"].value == "Available for the scenario"


def test_progress_from_the_board_fills_status_and_hours():
    ws = build_workbook(progress={1: ("Done", 3.5), 4: ("In progress", None)})["Schedule"]

    assert (ws.cell(FIRST_DAY_ROW, 13).value, ws.cell(FIRST_DAY_ROW, 14).value) == ("Done", 3.5)
    assert ws.cell(FIRST_DAY_ROW + 3, 13).value == "In progress"
    assert ws.cell(FIRST_DAY_ROW + 1, 13).value == "To do"  # a day the board does not mention
