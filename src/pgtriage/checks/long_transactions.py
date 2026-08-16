"""Long-running and idle-in-transaction sessions.

An 'idle in transaction' session holds locks and pins the xmin horizon,
preventing VACUUM from cleaning dead tuples in the whole database.
"""

from __future__ import annotations

from typing import Any

from .base import Check, CheckResult, Severity, fetch_all

LONG_TX = "5 minutes"
IDLE_IN_TX = "1 minute"
CRITICAL_IDLE_MIN = 30  # idle in transaction for 30+ min

SQL = """
SELECT pid,
       usename,
       state,
       date_trunc('second', now() - xact_start)::text AS tx_age,
       EXTRACT(EPOCH FROM now() - state_change) AS state_age_s,
       left(regexp_replace(query, '\\s+', ' ', 'g'), 60) AS query
FROM pg_stat_activity
WHERE pid <> pg_backend_pid()
  AND xact_start IS NOT NULL
  AND (now() - xact_start > %s::interval
       OR (state = 'idle in transaction' AND now() - state_change > %s::interval))
ORDER BY xact_start
LIMIT %s
"""

ADVICE = (
    "Idle-in-transaction sessions hold locks and block VACUUM for the entire "
    "database. Consider setting idle_in_transaction_session_timeout and fixing "
    "the application code that leaves transactions open."
)


class LongTransactionsCheck(Check):
    slug = "long-transactions"
    title = "Long / idle transactions"

    def run(self, conn: Any, limit: int) -> CheckResult:
        found = fetch_all(conn, SQL, (LONG_TX, IDLE_IN_TX, limit))
        if not found:
            return self._result(
                Severity.OK,
                f"No transaction older than {LONG_TX} (or idle in transaction "
                f"longer than {IDLE_IN_TX}).",
            )
        critical = [
            r for r in found
            if r[2] == "idle in transaction" and (r[4] or 0) >= CRITICAL_IDLE_MIN * 60
        ]
        severity = Severity.CRITICAL if critical else Severity.WARNING
        return self._result(
            severity,
            f"{len(found)} long-running or idle transaction(s).",
            headers=("PID", "User", "State", "Tx age", "In state (s)", "Last query"),
            rows=[(r[0], r[1], r[2], r[3], f"{int(r[4] or 0)}", r[5]) for r in found],
            advice=ADVICE,
        )
