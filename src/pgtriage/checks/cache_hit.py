"""Buffer cache hit ratio for tables and indexes."""

from __future__ import annotations

from typing import Any

from .base import Check, CheckResult, Severity, fetch_all

MIN_BLOCKS = 10_000  # below this, ratios are statistical noise
WARN_RATIO = 0.95

SQL = """
SELECT 'tables' AS scope,
       COALESCE(SUM(heap_blks_hit), 0)::bigint  AS hits,
       COALESCE(SUM(heap_blks_read), 0)::bigint AS reads
FROM pg_statio_user_tables
UNION ALL
SELECT 'indexes',
       COALESCE(SUM(idx_blks_hit), 0)::bigint,
       COALESCE(SUM(idx_blks_read), 0)::bigint
FROM pg_statio_user_indexes
"""

ADVICE = (
    "A sustained hit ratio under 95% usually means the working set does not "
    "fit in shared_buffers: raise it (typically 25% of RAM), add memory, or "
    "reduce the working set with better indexes and partitioning."
)


class CacheHitCheck(Check):
    slug = "cache-hit"
    title = "Buffer cache hit ratio"

    def run(self, conn: Any, limit: int) -> CheckResult:
        found = fetch_all(conn, SQL)
        rows = []
        low = False
        measurable = False
        for scope, hits, reads in found:
            total = hits + reads
            if total < MIN_BLOCKS:
                rows.append((scope, "n/a (too little traffic)", reads, hits))
                continue
            measurable = True
            ratio = hits / total
            if ratio < WARN_RATIO:
                low = True
            rows.append((scope, f"{100 * ratio:.2f}%", reads, hits))
        if not measurable:
            return self._result(
                Severity.INFO,
                "Not enough I/O recorded since the last stats reset to judge.",
                headers=("Scope", "Hit ratio", "Blocks read", "Blocks hit"),
                rows=rows,
            )
        severity = Severity.WARNING if low else Severity.OK
        summary = (
            "Cache hit ratio below 95% — reads are going to disk."
            if low else "Cache hit ratios look healthy (>= 95%)."
        )
        return self._result(
            severity,
            summary,
            headers=("Scope", "Hit ratio", "Blocks read", "Blocks hit"),
            rows=rows,
            advice=ADVICE if low else None,
        )
