"""Top queries by cumulative execution time, from pg_stat_statements.

Degrades gracefully when the extension is not installed. Handles the
column rename in PostgreSQL 13 (total_time -> total_exec_time).
"""

from __future__ import annotations

from typing import Any

from .base import Check, CheckResult, Severity, fetch_all, fetch_one

WARN_MEAN_MS = 500
WARN_MIN_CALLS = 10

HAS_EXTENSION_SQL = "SELECT 1 FROM pg_extension WHERE extname = 'pg_stat_statements'"

SQL_TEMPLATE = """
SELECT left(regexp_replace(query, '\\s+', ' ', 'g'), 90) AS query,
       calls,
       round(({total} / 1000)::numeric, 1) AS total_s,
       round({mean}::numeric, 2)           AS mean_ms,
       rows
FROM pg_stat_statements
WHERE query NOT ILIKE '%%pg_stat_statements%%'
ORDER BY {total} DESC
LIMIT %s
"""

MISSING_ADVICE = (
    "Enable it with: shared_preload_libraries = 'pg_stat_statements' in "
    "postgresql.conf (requires restart), then CREATE EXTENSION pg_stat_statements;"
)

ADVICE = (
    "Start with the highest total time — a 5 ms query called a million times "
    "hurts more than a 2 s query called once. EXPLAIN (ANALYZE, BUFFERS) is "
    "the next step for each candidate."
)


class SlowQueriesCheck(Check):
    slug = "slow-queries"
    title = "Slow queries (pg_stat_statements)"

    def run(self, conn: Any, limit: int) -> CheckResult:
        if fetch_one(conn, HAS_EXTENSION_SQL) is None:
            return self._result(
                Severity.INFO,
                "pg_stat_statements is not installed in this database — check skipped.",
                advice=MISSING_ADVICE,
                skipped=True,
            )
        if conn.info.server_version >= 130000:
            sql = SQL_TEMPLATE.format(total="total_exec_time", mean="mean_exec_time")
        else:
            sql = SQL_TEMPLATE.format(total="total_time", mean="mean_time")
        try:
            found = fetch_all(conn, sql, (limit,))
        except Exception as exc:
            # Extension created but not preloaded: the view exists, querying it fails.
            if "shared_preload_libraries" in str(exc):
                return self._result(
                    Severity.INFO,
                    "pg_stat_statements is installed but not preloaded — check skipped.",
                    advice=MISSING_ADVICE,
                    skipped=True,
                )
            raise
        if not found:
            return self._result(Severity.OK, "No statement statistics recorded yet.")
        heavy = [r for r in found if r[3] >= WARN_MEAN_MS and r[1] >= WARN_MIN_CALLS]
        severity = Severity.WARNING if heavy else Severity.INFO
        summary = f"Top {len(found)} queries by total execution time."
        if heavy:
            summary += f" {len(heavy)} average over {WARN_MEAN_MS} ms per call."
        return self._result(
            severity,
            summary,
            headers=("Query", "Calls", "Total (s)", "Mean (ms)", "Rows"),
            rows=found,
            advice=ADVICE,
        )
