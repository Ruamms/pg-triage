"""Base types shared by all checks."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, List, Optional, Sequence


class Severity(IntEnum):
    """Ordered so that ``max()`` over results yields the overall status."""

    OK = 0
    INFO = 1
    WARNING = 2
    CRITICAL = 3


@dataclass
class CheckResult:
    slug: str
    title: str
    severity: Severity
    summary: str
    headers: Sequence[str] = ()
    rows: List[Sequence[Any]] = field(default_factory=list)
    advice: Optional[str] = None
    skipped: bool = False


class Check:
    """A single diagnostic. Subclasses set ``slug``/``title`` and implement ``run``."""

    slug: str = ""
    title: str = ""

    def run(self, conn: Any, limit: int) -> CheckResult:
        raise NotImplementedError

    def _result(self, severity: Severity, summary: str, **kwargs: Any) -> CheckResult:
        return CheckResult(
            slug=self.slug, title=self.title, severity=severity, summary=summary, **kwargs
        )


def fetch_all(conn: Any, sql: str, params: Sequence[Any] = ()) -> list:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def fetch_one(conn: Any, sql: str, params: Sequence[Any] = ()):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def human_bytes(n: float) -> str:
    for unit in ("B", "kB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"
