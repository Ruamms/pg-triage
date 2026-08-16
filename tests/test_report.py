from __future__ import annotations

import json

from rich.console import Console

from pgtriage.checks.base import CheckResult, Severity
from pgtriage.report import overall_severity, render_console, render_json, render_markdown

META = {
    "version": "0.1.0",
    "target": "user@localhost:5432/db",
    "generated_at": "2026-01-01 00:00 UTC",
    "server_version": 160002,
}

RESULTS = [
    CheckResult(
        slug="unused-indexes",
        title="Unused indexes",
        severity=Severity.WARNING,
        summary="1 index(es) with zero scans.",
        headers=("Table", "Index", "Size"),
        rows=[("public.orders", "ix_orders_status", "80 MB")],
        advice="Drop with DROP INDEX CONCURRENTLY.",
    ),
    CheckResult(
        slug="locks",
        title="Blocked sessions (locks)",
        severity=Severity.OK,
        summary="No session is blocked.",
    ),
]


def test_overall_severity_is_worst():
    assert overall_severity(RESULTS) == Severity.WARNING
    assert overall_severity([]) == Severity.OK


def test_markdown_contains_status_table_and_advice():
    text = render_markdown(RESULTS, META)
    assert "**Overall status:**" in text
    assert "WARNING" in text
    assert "| public.orders | ix_orders_status | 80 MB |" in text
    assert "> **Tip:**" in text


def test_markdown_escapes_pipes_in_cells():
    results = [
        CheckResult(
            slug="x", title="X", severity=Severity.INFO, summary="s",
            headers=("Query",), rows=[("SELECT a | b",)],
        )
    ]
    assert "SELECT a \\| b" in render_markdown(results, META)


def test_json_round_trip():
    payload = json.loads(render_json(RESULTS, META))
    assert payload["overall"] == "WARNING"
    assert payload["checks"][0]["slug"] == "unused-indexes"
    assert payload["checks"][0]["rows"] == [["public.orders", "ix_orders_status", "80 MB"]]


def test_console_render_smoke():
    console = Console(record=True, width=100, no_color=True)
    render_console(RESULTS, META, console)
    text = console.export_text()
    assert "Unused indexes" in text
    assert "Overall: WARNING" in text
