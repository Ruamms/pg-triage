"""Indexes never used by any query since the last statistics reset.

Primary keys, unique indexes and indexes backing constraints are
excluded: they exist for integrity, not for reads.
"""

from __future__ import annotations

from typing import Any

from .base import Check, CheckResult, Severity, fetch_all, human_bytes

WARN_TOTAL_BYTES = 50 * 1024 * 1024  # 50 MB of dead weight is worth acting on

SQL = """
SELECT s.schemaname || '.' || s.relname AS table_name,
       s.indexrelname                   AS index_name,
       pg_relation_size(s.indexrelid)   AS size_bytes,
       pg_size_pretty(pg_relation_size(s.indexrelid)) AS size
FROM pg_stat_user_indexes s
JOIN pg_index i ON i.indexrelid = s.indexrelid
WHERE s.idx_scan = 0
  AND NOT i.indisunique
  AND NOT i.indisprimary
  AND NOT EXISTS (SELECT 1 FROM pg_constraint c WHERE c.conindid = s.indexrelid)
ORDER BY pg_relation_size(s.indexrelid) DESC
LIMIT %s
"""

ADVICE = (
    "Usage counters only cover the period since the last stats reset, and "
    "replicas keep their own counters — confirm the index is unused everywhere "
    "before removing it. Drop with DROP INDEX CONCURRENTLY to avoid locking."
)


class UnusedIndexesCheck(Check):
    slug = "unused-indexes"
    title = "Unused indexes"

    def run(self, conn: Any, limit: int) -> CheckResult:
        found = fetch_all(conn, SQL, (limit,))
        if not found:
            return self._result(Severity.OK, "No unused indexes found.")
        total = sum(r[2] for r in found)
        severity = Severity.WARNING if total >= WARN_TOTAL_BYTES else Severity.INFO
        return self._result(
            severity,
            f"{len(found)} index(es) with zero scans, {human_bytes(total)} total.",
            headers=("Table", "Index", "Size"),
            rows=[(r[0], r[1], r[3]) for r in found],
            advice=ADVICE,
        )
