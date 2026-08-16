from __future__ import annotations

import pytest

from pgtriage.checks import ALL_CHECKS, get_checks
from pgtriage.checks.base import Severity
from pgtriage.checks.cache_hit import CacheHitCheck
from pgtriage.checks.locks import LocksCheck
from pgtriage.checks.slow_queries import SlowQueriesCheck
from pgtriage.checks.unused_indexes import UnusedIndexesCheck

from conftest import FakeConn


def test_unused_indexes_warns_on_large_total():
    rows = [
        ("public.orders", "ix_orders_status", 80 * 1024 * 1024, "80 MB"),
        ("public.items", "ix_items_sku", 5 * 1024 * 1024, "5 MB"),
    ]
    result = UnusedIndexesCheck().run(FakeConn([rows]), limit=10)
    assert result.severity == Severity.WARNING
    assert "2 index(es)" in result.summary
    assert result.rows[0] == ("public.orders", "ix_orders_status", "80 MB")


def test_unused_indexes_ok_when_empty():
    result = UnusedIndexesCheck().run(FakeConn([[]]), limit=10)
    assert result.severity == Severity.OK
    assert result.rows == []


def test_slow_queries_skips_without_extension():
    result = SlowQueriesCheck().run(FakeConn([[]]), limit=10)
    assert result.skipped
    assert result.severity == Severity.INFO


def test_slow_queries_uses_new_columns_on_pg13_plus():
    conn = FakeConn([[(1,)], []], server_version=160002)
    SlowQueriesCheck().run(conn, limit=10)
    main_sql = conn.executed[-1][0]
    assert "total_exec_time" in main_sql


def test_slow_queries_uses_old_columns_before_pg13():
    conn = FakeConn([[(1,)], []], server_version=110013)
    SlowQueriesCheck().run(conn, limit=10)
    main_sql = conn.executed[-1][0]
    assert "total_time" in main_sql
    assert "total_exec_time" not in main_sql


def test_slow_queries_skips_when_extension_not_preloaded():
    conn = FakeConn([[(1,)]])  # extension exists in pg_extension...

    class BoomCursor:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def execute(self, sql, params=None):  # ...but querying the view fails
            raise RuntimeError(
                "pg_stat_statements must be loaded via shared_preload_libraries"
            )

    original_cursor = conn.cursor
    conn.cursor = lambda: original_cursor() if conn._result_sets else BoomCursor()
    result = SlowQueriesCheck().run(conn, limit=10)
    assert result.skipped
    assert "not preloaded" in result.summary


def test_locks_critical_when_blocked_sessions_exist():
    rows = [(101, "0:02:10", "UPDATE t SET x=1", 99, "idle in transaction", "BEGIN")]
    result = LocksCheck().run(FakeConn([rows]), limit=10)
    assert result.severity == Severity.CRITICAL


def test_cache_hit_ignores_low_traffic():
    rows = [("tables", 100, 50), ("indexes", 10, 5)]
    result = CacheHitCheck().run(FakeConn([rows]), limit=10)
    assert result.severity == Severity.INFO


def test_cache_hit_warns_below_threshold():
    rows = [("tables", 90_000, 10_000), ("indexes", 99_000, 1_000)]
    result = CacheHitCheck().run(FakeConn([rows]), limit=10)
    assert result.severity == Severity.WARNING


def test_get_checks_selects_subset_in_registry_order():
    checks = get_checks("locks,unused-indexes")
    assert [c.slug for c in checks] == ["locks", "unused-indexes"]


def test_get_checks_rejects_unknown_slug():
    with pytest.raises(ValueError, match="unknown check 'nope'"):
        get_checks("nope")


def test_all_checks_have_unique_slugs():
    slugs = [c.slug for c in ALL_CHECKS]
    assert len(slugs) == len(set(slugs))
