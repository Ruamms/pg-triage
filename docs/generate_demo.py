"""Regenerate docs/demo.svg from representative sample data.

Run from the repository root:  python docs/generate_demo.py
Kept as a script (instead of a committed screenshot of a real database)
so the demo never leaks anyone's schema.
"""

from __future__ import annotations

from pathlib import Path

from rich.console import Console

from pgtriage.checks.base import CheckResult, Severity
from pgtriage.report import render_console

META = {
    "version": "0.1.0",
    "target": "app@db.internal:5432/appdb",
    "generated_at": "2026-07-17 14:00 UTC",
    "server_version": 160002,
}

RESULTS = [
    CheckResult(
        slug="overview", title="Server overview", severity=Severity.INFO,
        summary="PostgreSQL 16.2, database 'appdb' (48 GB)",
        headers=("Metric", "Value"),
        rows=[
            ("PostgreSQL version", "16.2"),
            ("Database", "appdb"),
            ("Database size", "48 GB"),
            ("Connections", "37 / 200"),
            ("Uptime", "41 days 07:12:55"),
        ],
    ),
    CheckResult(
        slug="unused-indexes", title="Unused indexes", severity=Severity.WARNING,
        summary="3 index(es) with zero scans, 742 MB total.",
        headers=("Table", "Index", "Size"),
        rows=[
            ("public.order_events", "ix_order_events_legacy_status", "512 MB"),
            ("public.invoices", "ix_invoices_created_by", "182 MB"),
            ("public.customers", "ix_customers_region_old", "48 MB"),
        ],
        advice="Usage counters only cover the period since the last stats reset — "
               "confirm on replicas too. Drop with DROP INDEX CONCURRENTLY.",
    ),
    CheckResult(
        slug="slow-queries", title="Slow queries (pg_stat_statements)",
        severity=Severity.WARNING,
        summary="Top 3 queries by total execution time. 1 average over 500 ms per call.",
        headers=("Query", "Calls", "Total (s)", "Mean (ms)", "Rows"),
        rows=[
            ("SELECT * FROM order_events oe JOIN orders o ON o.id = oe.or…", 184223, 4021.7, 21.83, 184223),
            ("UPDATE inventory SET qty = qty - $1 WHERE sku = $2", 96411, 1288.4, 13.36, 96411),
            ("SELECT count(*) FROM invoices WHERE status = $1 AND due_da…", 1202, 981.2, 816.31, 1202),
        ],
        advice="Start with the highest total time — a 5 ms query called a million "
               "times hurts more than a 2 s query called once.",
    ),
    CheckResult(
        slug="bloat", title="Table bloat (estimated)", severity=Severity.INFO,
        summary="2 table(s) with estimated bloat, ~630 MB wasted.",
        headers=("Table", "Bloat factor", "Wasted (est.)"),
        rows=[
            ("public.order_events", "2.4x", "486 MB"),
            ("public.sessions", "3.1x", "144 MB"),
        ],
        advice="Estimate based on planner statistics. Reclaim with pg_repack (online) "
               "or VACUUM FULL (exclusive lock).",
    ),
    CheckResult(
        slug="locks", title="Blocked sessions (locks)", severity=Severity.OK,
        summary="No session is blocked on a lock right now.",
    ),
    CheckResult(
        slug="cache-hit", title="Buffer cache hit ratio", severity=Severity.OK,
        summary="Cache hit ratios look healthy (>= 95%).",
        headers=("Scope", "Hit ratio", "Blocks read", "Blocks hit"),
        rows=[
            ("tables", "99.12%", 1_204_331, 135_812_004),
            ("indexes", "99.87%", 322_118, 248_990_213),
        ],
    ),
]


def main() -> None:
    console = Console(record=True, width=100, force_terminal=True)
    render_console(RESULTS, META, console)
    out = Path(__file__).parent / "demo.svg"
    console.save_svg(str(out), title="pgtriage appdb")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
