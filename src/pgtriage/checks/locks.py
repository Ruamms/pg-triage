"""Sessions currently blocked waiting on a lock held by another session."""

from __future__ import annotations

from typing import Any

from .base import Check, CheckResult, Severity, fetch_all

SQL = """
SELECT blocked.pid AS blocked_pid,
       date_trunc('second', now() - blocked.query_start)::text AS waiting_for,
       left(regexp_replace(blocked.query, '\\s+', ' ', 'g'), 60) AS blocked_query,
       blocking.pid AS blocking_pid,
       blocking.state AS blocking_state,
       left(regexp_replace(COALESCE(blocking.query, ''), '\\s+', ' ', 'g'), 60)
           AS blocking_query
FROM pg_stat_activity blocked
JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS b(pid) ON true
JOIN pg_stat_activity blocking ON blocking.pid = b.pid
ORDER BY now() - blocked.query_start DESC
LIMIT %s
"""

ADVICE = (
    "Look at the BLOCKING side: an 'idle in transaction' blocker is an "
    "application forgetting to commit. pg_terminate_backend(pid) is the "
    "emergency exit — fixing the transaction boundaries is the cure."
)


class LocksCheck(Check):
    slug = "locks"
    title = "Blocked sessions (locks)"

    def run(self, conn: Any, limit: int) -> CheckResult:
        found = fetch_all(conn, SQL, (limit,))
        if not found:
            return self._result(Severity.OK, "No session is blocked on a lock right now.")
        return self._result(
            Severity.CRITICAL,
            f"{len(found)} session(s) blocked waiting on locks.",
            headers=("Blocked PID", "Waiting", "Blocked query",
                     "Blocking PID", "Blocker state", "Blocking query"),
            rows=found,
            advice=ADVICE,
        )
