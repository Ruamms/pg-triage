"""Server / database overview — always informational."""

from __future__ import annotations

from typing import Any

from .base import Check, CheckResult, Severity, fetch_one

SQL = """
SELECT current_setting('server_version'),
       current_database(),
       pg_size_pretty(pg_database_size(current_database())),
       (SELECT count(*) FROM pg_stat_activity),
       current_setting('max_connections'),
       date_trunc('second', now() - pg_postmaster_start_time())::text,
       COALESCE((SELECT date_trunc('second', stats_reset)::text
                   FROM pg_stat_database
                  WHERE datname = current_database()), 'never')
"""


class OverviewCheck(Check):
    slug = "overview"
    title = "Server overview"

    def run(self, conn: Any, limit: int) -> CheckResult:
        version, db, size, conns, max_conns, uptime, stats_reset = fetch_one(conn, SQL)
        rows = [
            ("PostgreSQL version", version),
            ("Database", db),
            ("Database size", size),
            ("Connections", f"{conns} / {max_conns}"),
            ("Uptime", uptime),
            ("Statistics since", stats_reset),
        ]
        return self._result(
            Severity.INFO,
            f"PostgreSQL {version}, database '{db}' ({size})",
            headers=("Metric", "Value"),
            rows=rows,
        )
