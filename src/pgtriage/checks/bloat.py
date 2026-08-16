"""Estimated table bloat (dead space that VACUUM alone will not return).

Estimation derived from the classic check_postgres.pl bloat query
(Bucardo project). It relies on planner statistics, so results are an
approximation — good enough for triage, not an audit. For exact numbers
use the pgstattuple extension on the flagged tables.
"""

from __future__ import annotations

from typing import Any

from .base import Check, CheckResult, Severity, fetch_all, human_bytes

MIN_WASTED_BYTES = 10 * 1024 * 1024  # ignore anything under 10 MB
WARN_TOTAL_BYTES = 1024 * 1024 * 1024  # 1 GB wasted across the database

SQL = """
SELECT * FROM (
  SELECT schemaname || '.' || tablename AS table_name,
         ROUND(CASE WHEN otta = 0 THEN 0.0
                    ELSE sml.relpages / otta::numeric END, 1) AS bloat_factor,
         CASE WHEN relpages < otta THEN 0
              ELSE (bs * (sml.relpages - otta))::bigint END AS wasted_bytes,
         pg_size_pretty(CASE WHEN relpages < otta THEN 0
              ELSE (bs * (sml.relpages - otta))::bigint END) AS wasted
  FROM (
    SELECT schemaname, tablename, cc.reltuples, cc.relpages, bs,
           CEIL((cc.reltuples * ((datahdr + ma -
               (CASE WHEN datahdr %% ma = 0 THEN ma ELSE datahdr %% ma END)) +
               nullhdr2 + 4)) / (bs - 20::float)) AS otta
    FROM (
      SELECT ma, bs, schemaname, tablename,
             (datawidth + (hdr + ma -
                 (CASE WHEN hdr %% ma = 0 THEN ma ELSE hdr %% ma END)))::numeric AS datahdr,
             (maxfracsum * (nullhdr + ma -
                 (CASE WHEN nullhdr %% ma = 0 THEN ma ELSE nullhdr %% ma END))) AS nullhdr2
      FROM (
        SELECT s.schemaname, s.tablename, hdr, ma, bs,
               SUM((1 - null_frac) * avg_width) AS datawidth,
               MAX(null_frac) AS maxfracsum,
               hdr + (SELECT 1 + count(*) / 8
                      FROM pg_stats s2
                      WHERE null_frac <> 0
                        AND s2.schemaname = s.schemaname
                        AND s2.tablename = s.tablename) AS nullhdr
        FROM pg_stats s
        CROSS JOIN (SELECT current_setting('block_size')::numeric AS bs,
                           23 AS hdr, 8 AS ma) constants
        WHERE s.schemaname NOT IN ('pg_catalog', 'information_schema')
        GROUP BY 1, 2, 3, 4, 5
      ) foo
    ) rs
    JOIN pg_class cc ON cc.relname = rs.tablename
    JOIN pg_namespace nn ON cc.relnamespace = nn.oid
                        AND nn.nspname = rs.schemaname
  ) sml
) t
WHERE wasted_bytes > %s
ORDER BY wasted_bytes DESC
LIMIT %s
"""

ADVICE = (
    "This is an estimate based on planner statistics (run ANALYZE for fresher "
    "numbers). Reclaim space with VACUUM FULL (exclusive lock) or pg_repack "
    "(online). If bloat keeps returning, tune autovacuum for those tables."
)


class BloatCheck(Check):
    slug = "bloat"
    title = "Table bloat (estimated)"

    def run(self, conn: Any, limit: int) -> CheckResult:
        found = fetch_all(conn, SQL, (MIN_WASTED_BYTES, limit))
        if not found:
            return self._result(
                Severity.OK,
                f"No table wasting more than {human_bytes(MIN_WASTED_BYTES)} detected.",
            )
        total = sum(r[2] for r in found)
        severity = Severity.WARNING if total >= WARN_TOTAL_BYTES else Severity.INFO
        return self._result(
            severity,
            f"{len(found)} table(s) with estimated bloat, ~{human_bytes(total)} wasted.",
            headers=("Table", "Bloat factor", "Wasted (est.)"),
            rows=[(r[0], f"{r[1]}x", r[3]) for r in found],
            advice=ADVICE,
        )
