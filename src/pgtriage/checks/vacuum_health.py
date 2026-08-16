"""Tables accumulating dead tuples faster than autovacuum cleans them."""

from __future__ import annotations

from typing import Any

from .base import Check, CheckResult, Severity, fetch_all

MIN_DEAD_TUPLES = 1_000
MIN_DEAD_PCT = 10.0
WARN_DEAD_TUPLES = 100_000
WARN_DEAD_PCT = 20.0

SQL = """
SELECT schemaname || '.' || relname AS table_name,
       n_live_tup,
       n_dead_tup,
       ROUND(100.0 * n_dead_tup / NULLIF(n_live_tup + n_dead_tup, 0), 1) AS dead_pct,
       COALESCE(date_trunc('second', GREATEST(last_vacuum, last_autovacuum))::text,
                'never') AS last_vacuum
FROM pg_stat_user_tables
WHERE n_dead_tup > %s
  AND 100.0 * n_dead_tup / NULLIF(n_live_tup + n_dead_tup, 0) > %s
ORDER BY n_dead_tup DESC
LIMIT %s
"""

ADVICE = (
    "High dead-tuple ratios mean autovacuum is not keeping up. For hot tables, "
    "lower autovacuum_vacuum_scale_factor per table (ALTER TABLE ... SET) "
    "instead of changing it globally. 'never' under last vacuum on an active "
    "table deserves immediate attention."
)


class VacuumHealthCheck(Check):
    slug = "vacuum-health"
    title = "Vacuum health (dead tuples)"

    def run(self, conn: Any, limit: int) -> CheckResult:
        found = fetch_all(conn, SQL, (MIN_DEAD_TUPLES, MIN_DEAD_PCT, limit))
        if not found:
            return self._result(Severity.OK, "Dead-tuple ratios look healthy.")
        bad = [
            r for r in found
            if r[2] >= WARN_DEAD_TUPLES and (r[3] or 0) >= WARN_DEAD_PCT
        ]
        severity = Severity.WARNING if bad else Severity.INFO
        return self._result(
            severity,
            f"{len(found)} table(s) above {MIN_DEAD_PCT:.0f}% dead tuples.",
            headers=("Table", "Live", "Dead", "Dead %", "Last vacuum"),
            rows=found,
            advice=ADVICE,
        )
