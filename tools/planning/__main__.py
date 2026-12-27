"""Command line for the planning generators: ``python -m tools.planning <command>``.

Commands that change GitHub are dry runs unless ``--apply`` is given.
"""

import argparse
from pathlib import Path

from tools.planning import issues, project, workbook
from tools.planning.github import GitHub

DEFAULT_REPO = "djalv/ad-cyber-range"
DEFAULT_WORKBOOK = Path("docs/planning/AD-Cyber-Range_Daily-Plan.xlsx")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m tools.planning", description=__doc__)
    parser.add_argument("--repo", default=DEFAULT_REPO, help="owner/name (default: %(default)s)")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("workbook", help="regenerate the planning workbook")
    build.add_argument("--out", type=Path, default=DEFAULT_WORKBOOK)
    build.add_argument(
        "--progress", action="store_true", help="copy Status and Actual (h) from the project"
    )
    for name, text in [
        ("labels", "create, update, rename and delete labels"),
        ("milestones", "create or update the milestones"),
        ("issues", "create the issues of days that have none"),
        ("project", "bring the GitHub Project in line with the plan"),
    ]:
        command = commands.add_parser(name, help=text)
        command.add_argument("--apply", action="store_true", help="change GitHub")
        if name == "project":
            command.add_argument(
                "--replan",
                action="store_true",
                help="also move the Week of what is still in the Backlog, after a change of pace",
            )
    sync = commands.add_parser("sync", help="rewrite issue titles and bodies that drifted")
    sync.add_argument("days", nargs="*", type=int, help="plan days (default: all)")
    sync.add_argument("--apply", action="store_true", help="change GitHub")
    return parser


def main(argv: list[str] | None = None) -> None:
    """Parse the command line and run one command.

    Args:
        argv: Arguments without the program name; ``sys.argv[1:]`` when omitted.
    """
    args = _parser().parse_args(argv)
    if args.command == "workbook":
        progress = project.fetch_progress(GitHub(args.repo)) if args.progress else None
        print(f"saved    {workbook.save_workbook(args.out, progress)}")
        return
    gh = GitHub(args.repo)
    if not args.apply:
        print("dry run: nothing changes on GitHub without --apply")
    if args.command == "labels":
        issues.setup_labels(gh, apply=args.apply)
    elif args.command == "milestones":
        issues.setup_milestones(gh, apply=args.apply)
    elif args.command == "issues":
        issues.create_issues(gh, apply=args.apply)
    elif args.command == "sync":
        issues.sync_issues(gh, args.days or None, apply=args.apply)
    elif args.command == "project":
        project.sync_project(gh, apply=args.apply, replan=args.replan)


if __name__ == "__main__":
    main()
