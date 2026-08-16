"""Fake connection/cursor doubles so checks can be tested without a server."""

from __future__ import annotations

from typing import Any, List, Optional, Sequence


class FakeCursor:
    def __init__(self, rows: Sequence[Any], log: List):
        self._rows = list(rows)
        self._log = log

    def execute(self, sql: str, params: Optional[Sequence[Any]] = None) -> None:
        self._log.append((sql, params))

    def fetchall(self) -> list:
        return list(self._rows)

    def fetchone(self) -> Optional[Any]:
        return self._rows[0] if self._rows else None

    def __enter__(self) -> "FakeCursor":
        return self

    def __exit__(self, *exc: Any) -> None:
        pass


class FakeInfo:
    def __init__(self, server_version: int):
        self.server_version = server_version


class FakeConn:
    """Each ``cursor()`` call consumes the next canned result set."""

    def __init__(self, result_sets: List[Sequence[Any]], server_version: int = 160002):
        self._result_sets = list(result_sets)
        self.executed: List = []
        self.info = FakeInfo(server_version)

    def cursor(self) -> FakeCursor:
        rows = self._result_sets.pop(0) if self._result_sets else []
        return FakeCursor(rows, self.executed)
