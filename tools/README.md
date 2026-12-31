# tools — generators for the plan, the GitHub structure, the specification and the study texts

These programs produce documents and GitHub structure from versioned sources. They are not part
of the `adlab` package and never run on lab machines.

| Generator | Source of truth | Produces |
|---|---|---|
| `python -m tools.planning workbook` (`make plan`) | `tools/planning/plan.py`, with `backlog.py`, `families.py` and `coverage.py` | `docs/planning/AD-Cyber-Range_Daily-Plan.xlsx` |
| `python -m tools.planning labels\|milestones\|issues` | `tools/planning/issues.py` + `plan.py` | Labels, milestones and one issue per non-light day |
| `python -m tools.planning sync [DAY ...]` (`make plan-sync`) | `plan.py` | Rewrites issue titles and bodies that drifted from the plan |
| `python -m tools.planning project` | `tools/planning/project.py` + `plan.py` | The "AD Cyber Range" GitHub Project: fields, views, items |
| `python -m tools.spec.build` (`make spec`) | `tools/spec/part1.py` … `part6.py` | `docs/spec/AD-Cyber-Range_Technical-Specification_v1.3.pdf` |
| `python -m tools.textbook.build` (`make textbook`) | every `docs/learn/ad-*/` with a `book.yaml` | the PDF its `book.yaml` names, in `docs/learn/` |
| `python -m tools.builds` (`make builds`) | `packer/builds/*.yaml`, one record per released image | `packer/BUILDS.md` |
| — | `.github/rulesets/protect-main.json` | The "Protect main" ruleset (applied with `gh api`, below) |

Install the dependencies with `make setup` (the `tools` extra pins openpyxl, reportlab, markdown
and pypdf). Run
everything from the repository root.

## Changing the plan

Days 1 to 33 are done and written out in `tools/planning/plan.py`. The rest is `SEQUENCE`, a list
of tasks in the order they are done: the platform's are in `backlog.py`, and the families' are
generated from their data in `families.py` (study text, then lab, then training). Tasks have keys
instead of numbers; `model.py` numbers them, turns what each one needs into numbers, and gives them
dates at the plan's pace, with a review on every Sunday. `coverage.py` ties the specification to the
tasks, and the tests fail when a section, criterion, command or open task is missing from it.

1. Edit the task, or add one where it belongs in the list, and point `coverage.py` to it. Put the key
   of a new task at the end of `ADDED`: it gets a number after the last one, so no issue is renamed,
   and its place in the list still gives its date (ADR-0038). Moving a task that is not in `ADDED`
   does renumber: rename the issues first, since they are matched by the number in their title.
2. `make plan` regenerates the workbook; commit it with the change.
3. `make plan-sync` lists the issues that now differ from the plan; `make plan-sync APPLY=1`
   updates them. Issues with ticked steps are never overwritten: the ticks are your progress
   record, so update those by hand.
4. If the estimate of a day changed, `python -m tools.planning project --apply` rewrites the
   plan's fields on the board. It never touches Status, Week or Actual (h), which are yours.

Every command that changes GitHub is a dry run unless it gets `--apply`. All of them are
idempotent.

## Changing the pace

`PACE` in `tools/planning/plan.py` says when the work at this pace starts, how many tasks fit in a
day, and how many of those may be trainings. The numbers do not depend on it, so nothing is renamed:

1. Change the limits, or move `start` by the days the work is off. Every task from D34 on gets a new
   date, the done ones included.
2. `make plan` and the tests; commit.
3. `python -m tools.planning milestones --apply`, then `issues --apply` and `project --apply --replan`,
   which also moves the Week of what is still in the Backlog. Run them one at a time: two writers
   together reach GitHub's secondary rate limit.
4. A faster pace holds fewer reviews: close the issues of the dropped ones as not planned.

## The workbook's formulas

openpyxl writes formulas without their results, and the workbook asks Excel and LibreOffice to
compute everything when it opens (`fullCalcOnLoad`). Programs that read cached values instead
(pandas, previews) see empty formula cells until the file has been opened and saved once.

## The specification

`make spec` typesets the PDF with the Liberation fonts. It looks in the usual system paths; set
`ADLAB_SPEC_FONT_DIR` to point elsewhere. On Debian/Ubuntu, install `fonts-liberation`.

## The study texts

`make textbook` prints every study text with headless Chromium, which must be on `PATH`.
`tools/textbook/document.py` turns the Markdown chapters into one HTML document (pure text
transformations, tested without a browser); `tools/textbook/build.py` prints it twice, so the
contents carry real page numbers, and adds the PDF outline with pypdf. How to write a text, and
what it must never contain, is in [`docs/learn/README.md`](../docs/learn/README.md).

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
- Long lines (E501) in the plan's content modules and the specification chapters: one plan step or paragraph per
  line reads and diffs better than wrapped prose; the chapters also exceed the statement limit
  (PLR0915) because each is a single story of flowables.
- `tools/planning/github.py` may start a process (TID251): it is the only module that calls the
  GitHub CLI, the same rule the `adlab` adapters follow.
- `tools/textbook/build.py` may start a process (TID251): it is the only module that runs
  Chromium.
- `mypy --strict` covers only the `adlab` package. The generators are annotated but their
  openpyxl, reportlab and GitHub JSON code is not held to strict typing; they produce
  documentation and are verified by their tests and by comparing their output.
