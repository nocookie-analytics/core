from collections.abc import Callable
from datetime import UTC, datetime
from typing import TypeVar

import arrow

from app.schemas.analytics import AvgMetricPerDayStat, IntervalType, PageViewsPerDayStat

T = TypeVar("T", bound=PageViewsPerDayStat | AvgMetricPerDayStat)


def time_bucket_gapfill(
    data: list[T],
    start: datetime,
    end: datetime,
    interval: IntervalType,
    creator: Callable,
) -> list[T]:
    """A python implementation of the time_bucket_gapfill provided by TimescaleDB."""
    existing = {row.date.replace(tzinfo=UTC): row for row in data}
    for date in arrow.Arrow.range(
        interval.value,
        arrow.get(start).floor(interval.value),
        arrow.get(end).ceil(interval.value),
    ):
        if date.replace(tzinfo=UTC) not in existing:
            existing[date] = creator(date.datetime)
    return sorted(existing.values(), key=lambda x: x.date)
