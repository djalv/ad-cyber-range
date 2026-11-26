# tools — generators for the plan, the GitHub structure and the specification

These programs produce documents and GitHub structure from versioned sources. They are not part
of the `adlab` package and never run on lab machines.

| Generator | Source of truth | Produces |
|---|---|---|
| `python -m tools.planning workbook` (`make plan`) | `tools/planning/plan.py` | `docs/planning/AD-Cyber-Range_Daily-Plan.xlsx` |
| `python -m tools.planning labels\|milestones\|issues` | `tools/planning/issues.py` + `plan.py` | Labels, milestones and one issue per non-light day |
| `python -m tools.planning sync [DAY ...]` (`make plan-sync`) | `plan.py` | Rewrites issue titles and bodies that drifted from the plan |
| `python -m tools.planning project` | `tools/planning/project.py` + `plan.py` | The "AD Cyber Range" GitHub Project: fields, views, items |
| `python -m tools.spec.build` (`make spec`) | `tools/spec/part1.py` … `part5.py` | `docs/spec/AD-Cyber-Range_Technical-Specification_v1.2.pdf` |
| — | `.github/rulesets/protect-main.json` | The "Protect main" ruleset (applied with `gh api`, below) |

Install the dependencies with `make setup` (the `tools` extra pins openpyxl and reportlab). Run
everything from the repository root.

## Changing the plan

1. Edit the day in `tools/planning/plan.py`. It is data: one `Day` per plan day.
2. `make plan` regenerates the workbook; commit it with the change.
3. `make plan-sync` lists the issues that now differ from the plan; `make plan-sync APPLY=1`
   updates them. Issues with ticked steps are never overwritten: the ticks are your progress
   record, so update those by hand.
4. If the estimate of a day changed, `python -m tools.planning project --apply` rewrites the
   plan's fields on the board. It never touches Status, Week or Actual (h), which are yours.

Every command that changes GitHub is a dry run unless it gets `--apply`. All of them are
idempotent.

## The workbook's formulas

openpyxl writes formulas without their results, and the workbook asks Excel and LibreOffice to
compute everything when it opens (`fullCalcOnLoad`). Programs that read cached values instead
(pandas, previews) see empty formula cells until the file has been opened and saved once.

## The specification

`make spec` typesets the PDF with the Liberation fonts. It looks in the usual system paths; set
`ADLAB_SPEC_FONT_DIR` to point elsewhere. On Debian/Ubuntu, install `fonts-liberation`.

## The main-branch ruleset

```bash
gh api -X PUT repos/djalv/ad-cyber-range/rulesets/28107763 \
  --input .github/rulesets/protect-main.json
```

Change the JSON in a pull request first, so the protection's history is reviewable like code.

## Quality rules here

The generators follow the repository's ruff rule set, formatting and Google docstrings, and
have tests in `tests/tools/`. The exceptions, all declared in `pyproject.toml`, are deliberate:

- `print` (T201): they are command-line programs that report progress.
- Typographic characters (RUF001): the documents they write use real dashes, quotes and signs.
- Long lines (E501) in `plan.py` and the specification chapters: one plan step or paragraph per
  line reads and diffs better than wrapped prose; the chapters also exceed the statement limit
  (PLR0915) because each is a single story of flowables.
- `tools/planning/github.py` may start a process (TID251): it is the only module that calls the
  GitHub CLI, the same rule the `adlab` adapters follow.
- `mypy --strict` covers only the `adlab` package. The generators are annotated but their
  openpyxl, reportlab and GitHub JSON code is not held to strict typing; they produce
  documentation and are verified by their tests and by comparing their output.
