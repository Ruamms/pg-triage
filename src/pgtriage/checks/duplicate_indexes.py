"""Indexes that are exact structural duplicates of each other.

Two indexes are duplicates when they cover the same table, columns,
operator classes, expressions and predicate — one of them is pure
write amplification.
"""

from __future__ import annotations

from typing import Any

from .base import Check, CheckResult, Severity, fetch_all, human_bytes

WARN_TOTAL_BYTES = 10 * 1024 * 1024

SQL = """
SELECT array_to_string(array_agg(idx::regclass::text ORDER BY idx), ', ') AS indexes,
       SUM(pg_relation_size(idx))::bigint AS wasted_bytes,
       pg_size_pretty(SUM(pg_relation_size(idx))::bigint) AS wasted
FROM (
    SELECT indexrelid AS idx,
           indrelid::text || ':' || indclass::text || ':' || indkey::text || ':' ||
           COALESCE(pg_get_expr(indexprs, indrelid), '') || ':' ||
           COALESCE(pg_get_expr(indpred, indrelid), '') AS grouping_key
    FROM pg_index
) sub
GROUP BY grouping_key
HAVING COUNT(*) > 1
ORDER BY SUM(pg_relation_size(idx)) DESC
LIMIT %s
"""

ADVICE = (
    "Keep one index per group and drop the rest — but check first whether any "
    "of them backs a constraint (primary key, unique). Duplicates slow down "
    "every INSERT/UPDATE for zero benefit."
)


class DuplicateIndexesCheck(Check):
    slug = "duplicate-indexes"
    title = "Duplicate indexes"

    def run(self, conn: Any, limit: int) -> CheckResult:
        found = fetch_all(conn, SQL, (limit,))
        if not found:
            return self._result(Severity.OK, "No duplicate indexes found.")
        total = sum(r[1] for r in found)
        severity = Severity.WARNING if total >= WARN_TOTAL_BYTES else Severity.INFO
        return self._result(
            severity,
            f"{len(found)} group(s) of identical indexes, {human_bytes(total)} total.",
            headers=("Identical indexes", "Total size"),
            rows=[(r[0], r[2]) for r in found],
            advice=ADVICE,
        )
