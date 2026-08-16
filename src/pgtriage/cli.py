"""Command-line interface for pg-triage."""

from __future__ import annotations

import argparse
import getpass
import sys
from datetime import datetime, timezone
from typing import List, Optional

import psycopg
from psycopg.conninfo import make_conninfo
from rich.console import Console

from . import __version__
from . import db
from .checks import ALL_CHECKS, get_checks
from .checks.base import CheckResult, Severity
from .report import overall_severity, render_console, render_json, render_markdown

EXIT_OK = 0
EXIT_WARNING = 1
EXIT_CRITICAL = 2
EXIT_ERROR = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pgtriage",
        description=(
            "Read-only PostgreSQL health checks: unused indexes, slow queries, "
            "table bloat, locks and more."
        ),
        epilog=(
            "Authentication follows libpq conventions: PGPASSWORD, ~/.pgpass and "
            "PG* environment variables all work. Never pass passwords on the "
            "command line; use -W to be prompted."
        ),
    )
    parser.add_argument(
        "dsn",
        nargs="?",
        default="",
        help="libpq connection string or URI, e.g. postgresql://user@host:5432/db",
    )
    parser.add_argument("--host", help="database host")
    parser.add_argument("-p", "--port", type=int, help="database port")
    parser.add_argument("-U", "--user", help="database user")
    parser.add_argument("-d", "--dbname", help="database name")
    parser.add_argument(
        "-W", "--prompt-password", action="store_true",
        help="prompt for the password instead of reading it from the environment",
    )
    parser.add_argument(
        "--checks", metavar="SLUGS",
        help="comma-separated subset of checks to run (see --list-checks)",
    )
    parser.add_argument(
        "--list-checks", action="store_true", help="list available checks and exit"
    )
    parser.add_argument(
        "--format", choices=("table", "markdown", "json"), default="table",
        help="output format (default: table)",
    )
    parser.add_argument(
        "-o", "--output", metavar="FILE",
        help="write the report to FILE (with --format table, .svg/.html exports "
             "a styled snapshot)",
    )
    parser.add_argument(
        "--limit", type=int, default=10, metavar="N",
        help="max rows per check (default: 10)",
    )
    parser.add_argument(
        "--timeout", type=int, default=30, metavar="SECONDS",
        help="statement timeout applied to every check (default: 30)",
    )
    parser.add_argument("--no-color", action="store_true", help="disable colored output")
    parser.add_argument(
        "--exit-zero", action="store_true",
        help="always exit 0 on findings (useful in CI/cron); connection errors still exit 3",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    return parser


def build_conninfo(args: argparse.Namespace) -> str:
    overrides = {}
    if args.host:
        overrides["host"] = args.host
    if args.port:
        overrides["port"] = args.port
    if args.user:
        overrides["user"] = args.user
    if args.dbname:
        overrides["dbname"] = args.dbname
    if args.prompt_password:
        overrides["password"] = getpass.getpass("Password: ")
    return make_conninfo(args.dsn, **overrides)


def run_checks(conn: psycopg.Connection, checks: List, limit: int) -> List[CheckResult]:
    results: List[CheckResult] = []
    for check in checks:
        try:
            results.append(check.run(conn, limit))
        except Exception as exc:  # a broken check must not kill the report
            results.append(
                CheckResult(
                    slug=check.slug,
                    title=check.title,
                    severity=Severity.INFO,
                    summary=f"Check failed and was skipped: {exc}",
                    skipped=True,
                )
            )
    return results


def exit_code_for(severity: Severity) -> int:
    if severity >= Severity.CRITICAL:
        return EXIT_CRITICAL
    if severity >= Severity.WARNING:
        return EXIT_WARNING
    return EXIT_OK


def main(argv: Optional[List[str]] = None) -> int:
    # Legacy Windows consoles (cp1252) cannot encode the report's unicode;
    # degrade to '?' instead of crashing. Files are always written as UTF-8.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_checks:
        for check in ALL_CHECKS:
            print(f"{check.slug:20} {check.title}")
        return EXIT_OK

    try:
        checks = get_checks(args.checks)
    except ValueError as exc:
        parser.error(str(exc))

    try:
        conn = db.connect(build_conninfo(args), statement_timeout_s=args.timeout)
    except psycopg.Error as exc:
        print(f"pgtriage: could not connect: {exc}", file=sys.stderr)
        return EXIT_ERROR

    with conn:
        meta = {
            "version": __version__,
            "target": db.describe_target(conn),
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "server_version": conn.info.server_version,
        }
        results = run_checks(conn, checks, args.limit)

    if args.format == "json":
        text = render_json(results, meta)
        _write_or_print(text, args.output)
    elif args.format == "markdown":
        text = render_markdown(results, meta)
        _write_or_print(text, args.output)
    else:
        console = Console(no_color=args.no_color, record=bool(args.output))
        render_console(results, meta, console)
        if args.output:
            if args.output.endswith(".svg"):
                console.save_svg(args.output, title="pg-triage")
            elif args.output.endswith(".html"):
                console.save_html(args.output)
            else:
                console.save_text(args.output)

    if args.exit_zero:
        return EXIT_OK
    return exit_code_for(overall_severity(results))


def _write_or_print(text: str, output: Optional[str]) -> None:
    if output:
        with open(output, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        print(text)


if __name__ == "__main__":
    sys.exit(main())
