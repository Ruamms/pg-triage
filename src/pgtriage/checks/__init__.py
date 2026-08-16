"""Check registry: the report runs these in order."""

from __future__ import annotations

from typing import List, Optional

from .base import Check, CheckResult, Severity  # noqa: F401 (re-exported)
from .overview import OverviewCheck
from .unused_indexes import UnusedIndexesCheck
from .duplicate_indexes import DuplicateIndexesCheck
from .slow_queries import SlowQueriesCheck
from .bloat import BloatCheck
from .vacuum_health import VacuumHealthCheck
from .locks import LocksCheck
from .long_transactions import LongTransactionsCheck
from .cache_hit import CacheHitCheck

ALL_CHECKS: List[Check] = [
    OverviewCheck(),
    UnusedIndexesCheck(),
    DuplicateIndexesCheck(),
    SlowQueriesCheck(),
    BloatCheck(),
    VacuumHealthCheck(),
    LocksCheck(),
    LongTransactionsCheck(),
    CacheHitCheck(),
]


def get_checks(spec: Optional[str]) -> List[Check]:
    """Resolve a comma-separated list of slugs; ``None`` means all checks."""
    if not spec:
        return list(ALL_CHECKS)
    by_slug = {c.slug: c for c in ALL_CHECKS}
    selected = []
    for slug in (s.strip() for s in spec.split(",")):
        if not slug:
            continue
        if slug not in by_slug:
            known = ", ".join(c.slug for c in ALL_CHECKS)
            raise ValueError(f"unknown check '{slug}' (available: {known})")
        selected.append(by_slug[slug])
    return selected
