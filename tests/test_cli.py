from __future__ import annotations

from pgtriage.checks.base import Severity
from pgtriage.cli import build_conninfo, build_parser, exit_code_for


def test_exit_codes():
    assert exit_code_for(Severity.OK) == 0
    assert exit_code_for(Severity.INFO) == 0
    assert exit_code_for(Severity.WARNING) == 1
    assert exit_code_for(Severity.CRITICAL) == 2


def test_build_conninfo_merges_flags_over_dsn():
    args = build_parser().parse_args(
        ["postgresql://alice@db.example.com/app", "--host", "replica.example.com", "-p", "5433"]
    )
    conninfo = build_conninfo(args)
    assert "host=replica.example.com" in conninfo
    assert "port=5433" in conninfo
    assert "user=alice" in conninfo


def test_build_conninfo_from_flags_only():
    args = build_parser().parse_args(["-U", "bob", "-d", "appdb"])
    conninfo = build_conninfo(args)
    assert "user=bob" in conninfo
    assert "dbname=appdb" in conninfo


def test_parser_defaults():
    args = build_parser().parse_args([])
    assert args.format == "table"
    assert args.limit == 10
    assert args.timeout == 30
