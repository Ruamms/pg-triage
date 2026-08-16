"""Connection handling.

Every session opened by pg-triage is forced read-only
(``default_transaction_read_only = on``) and capped by a statement
timeout, so the tool can be pointed at production safely.
"""

from __future__ import annotations

import psycopg


def connect(
    conninfo: str,
    statement_timeout_s: int = 30,
    connect_timeout_s: int = 10,
) -> psycopg.Connection:
    """Open a read-only, autocommit connection suitable for diagnostics.

    Autocommit means each check runs in its own implicit transaction, so
    one failed check never poisons the rest of the report.
    """
    conn = psycopg.connect(
        conninfo,
        connect_timeout=connect_timeout_s,
        application_name="pgtriage",
        autocommit=True,
    )
    with conn.cursor() as cur:
        cur.execute("SELECT set_config('default_transaction_read_only', 'on', false)")
        cur.execute(
            "SELECT set_config('statement_timeout', %s, false)",
            (f"{int(statement_timeout_s)}s",),
        )
    return conn


def describe_target(conn: psycopg.Connection) -> str:
    """Human-readable ``user@host:port/dbname`` for report headers."""
    info = conn.info
    host = info.host or "localhost"
    return f"{info.user}@{host}:{info.port}/{info.dbname}"
