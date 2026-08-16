"""Render check results as a rich console report, Markdown or JSON."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Sequence

from rich import box
from rich.console import Console
from rich.table import Table

from .checks.base import CheckResult, Severity

LABEL = {
    Severity.OK: " OK ",
    Severity.INFO: "INFO",
    Severity.WARNING: "WARN",
    Severity.CRITICAL: "CRIT",
}

STYLE = {
    Severity.OK: "bold green",
    Severity.INFO: "bold cyan",
    Severity.WARNING: "bold yellow",
    Severity.CRITICAL: "bold red",
}

EMOJI = {
    Severity.OK: "✅",        # white heavy check mark
    Severity.INFO: "ℹ️",  # information source
    Severity.WARNING: "⚠️",  # warning sign
    Severity.CRITICAL: "\U0001f534",  # red circle
}


def overall_severity(results: Sequence[CheckResult]) -> Severity:
    return max((r.severity for r in results), default=Severity.OK)


def render_console(results: Sequence[CheckResult], meta: Dict[str, Any], console: Console) -> None:
    console.print()
    console.print(
        f"[bold]pg-triage[/bold] v{meta['version']}  |  {meta['target']}  |  {meta['generated_at']}"
    )
    for r in results:
        console.print()
        console.print(f"[{STYLE[r.severity]}][{LABEL[r.severity]}][/] [bold]{r.title}[/bold]")
        console.print(f"  {r.summary}")
        if r.rows:
            table = Table(box=box.SIMPLE, header_style="bold", pad_edge=False, show_edge=False)
            for h in r.headers:
                table.add_column(h)
            for row in r.rows:
                table.add_row(*(str(c) for c in row))
            console.print(table)
        if r.advice:
            console.print(f"  [dim]tip: {r.advice}[/dim]")
    counts = _counts(results)
    overall = overall_severity(results)
    console.print()
    console.print(
        f"Overall: [{STYLE[overall]}]{overall.name}[/] "
        f"({counts[Severity.CRITICAL]} critical, {counts[Severity.WARNING]} warning)"
    )


def render_markdown(results: Sequence[CheckResult], meta: Dict[str, Any]) -> str:
    overall = overall_severity(results)
    counts = _counts(results)
    lines = [
        "# PostgreSQL triage report",
        "",
        f"- **Target:** `{meta['target']}`",
        f"- **Generated:** {meta['generated_at']} by pg-triage v{meta['version']}",
        f"- **Overall status:** {EMOJI[overall]} **{overall.name}** "
        f"({counts[Severity.CRITICAL]} critical, {counts[Severity.WARNING]} warning)",
    ]
    for r in results:
        lines += ["", f"## {EMOJI[r.severity]} {r.title}", "", r.summary]
        if r.rows:
            lines.append("")
            lines.append("| " + " | ".join(_md_cell(h) for h in r.headers) + " |")
            lines.append("|" + "---|" * len(r.headers))
            for row in r.rows:
                lines.append("| " + " | ".join(_md_cell(c) for c in row) + " |")
        if r.advice:
            lines += ["", f"> **Tip:** {r.advice}"]
    lines.append("")
    return "\n".join(lines)


def render_json(results: Sequence[CheckResult], meta: Dict[str, Any]) -> str:
    payload = {
        "meta": meta,
        "overall": overall_severity(results).name,
        "checks": [
            {
                "slug": r.slug,
                "title": r.title,
                "severity": r.severity.name,
                "summary": r.summary,
                "skipped": r.skipped,
                "headers": list(r.headers),
                "rows": [list(row) for row in r.rows],
                "advice": r.advice,
            }
            for r in results
        ],
    }
    return json.dumps(payload, indent=2, default=str)


def _counts(results: Sequence[CheckResult]) -> Dict[Severity, int]:
    counts = {s: 0 for s in Severity}
    for r in results:
        counts[r.severity] += 1
    return counts


def _md_cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")
