from __future__ import annotations

import datetime
from enum import Enum
from typing import Annotated

import arrow
from pydantic import (
    BaseModel,
    ConfigDict,
    PlainSerializer,
    PlainValidator,
    WithJsonSchema,
)
from sqlalchemy import cast, column, func
from sqlalchemy.dialects.postgresql import INTERVAL, distinct_on
from sqlalchemy.orm import Query
from sqlalchemy.orm.session import Session
from sqlalchemy.sql import desc
from sqlalchemy.sql.expression import text
from sqlalchemy.sql.schema import Column

from app.core.config import settings
from app.models.event import Event, MetricType
from app.schemas.types import IsoDatetime


class AnalyticsType(Enum):
    PAGES = "pages"
    LIVE_VISITORS = "live_visitors"
    SUMMARY = "summary"
    SUMMARY_PREVIOUS_INTERVAL = "summary_previous_interval"
    PAGEVIEWS_PER_DAY = "pageviews_per_day"
    COUNTRIES = "countries"
    BROWSERS = "browser_families"
    OS = "os_families"
    DEVICE_BRANDS = "device_brands"
    SCREEN_SIZES = "screen_sizes"
    DEVICE_TYPES = "device_types"
    REFERRER_MEDIUMS = "referrer_mediums"
    REFERRER_NAMES = "referrer_names"
    UTM_SOURCES = "utm_sources"
    UTM_MEDIUMS = "utm_mediums"
    UTM_CAMPAIGNS = "utm_campaigns"
    UTM_TERMS = "utm_terms"
    UTM_CONTENTS = "utm_contents"
    LCP_PER_DAY = "lcp_per_day"
    FID_PER_DAY = "fid_per_day"
    FP_PER_DAY = "fp_per_day"
    CLS_PER_DAY = "cls_per_day"
    CUSTOM_EVENTS = "custom_events"


class IntervalType(Enum):
    DAY = "day"
    HOUR = "hour"


# Arrow timestamps, serialised with isoformat() (e.g. 2026-12-13T00:00:00+00:00)
PydanticArrow = Annotated[
    arrow.Arrow,
    PlainValidator(lambda v: arrow.get(v)),
    PlainSerializer(lambda a: a.isoformat(), return_type=str),
    WithJsonSchema({"type": "string", "format": "date-time"}),
]


class AggregateStat(BaseModel):
    total_visits: int
    visitors: int
    value: str | Enum

    @staticmethod
    def from_base_query(
        base_query: Query,
        group_by_column: Column,
        group_limit: int,
        *,
        filter_none: bool = False,
    ) -> list[AggregateStat]:
        query = (
            base_query.group_by(group_by_column)
            .with_entities(
                group_by_column,
                func.count().label("total_visits"),
                func.count(func.distinct(Event.visitor_fingerprint)).label("visitors"),
            )
            .order_by(desc("visitors"))
        )
        if filter_none is True:
            query = query.filter(group_by_column.isnot(None))
        query = query.limit(group_limit)
        return [
            AggregateStat(
                value=row[0] or "Unknown", total_visits=row[1], visitors=row[2]
            )
            for row in query
        ]


class CustomEventStat(BaseModel):
    event_name: str
    total: int

    @staticmethod
    def from_base_query(
        base_query: Query,
    ) -> list[CustomEventStat]:
        # TODO: This might be better written as a self inner join
        query = (
            base_query.with_entities(Event.event_name, func.sum(Event.event_value))
            .group_by(Event.event_name)
            .order_by(desc(func.sum(Event.event_value)))
        )
        print(query)
        return [CustomEventStat(event_name=row[0], total=row[1]) for row in query]


class PageViewsPerDayStat(BaseModel):
    total_visits: int
    visitors: int
    date: IsoDatetime

    @staticmethod
    def from_base_query(
        base_query: Query,
        start: datetime.datetime,
        end: datetime.datetime,
        interval: IntervalType,
    ) -> list[PageViewsPerDayStat]:
        from app.utils.db import time_bucket_gapfill

        if settings.USE_TIMESCALEDB:
            interval_text = "1 day" if interval == IntervalType.DAY else "1 hour"
            date_column = func.time_bucket_gapfill(
                # Pass full timestamps, not dates: finish is exclusive, so end.date()
                # (midnight) would drop the current day/hours when they have no data
                # psycopg 3 binds parameters server-side: cast so Postgres knows the type
                cast(interval_text, INTERVAL),
                Event.timestamp,
                start,
                end,
            )
        else:
            # Without timescale db, we can't use the time_bucket_gapfill function
            # so we have to do it manually in Python
            date_column = func.date_trunc(interval.value, Event.timestamp)

        rows = (
            base_query.group_by(column("interval"))
            .with_entities(
                date_column.label("interval"),
                func.coalesce(func.count(), 0),
                func.coalesce(func.count(func.distinct(Event.visitor_fingerprint)), 0),
            )
            .order_by("interval")
        )
        data = [
            PageViewsPerDayStat(
                date=row[0],
                total_visits=row[1],
                visitors=row[2],
            )
            for row in rows
        ]
        if settings.USE_TIMESCALEDB is False:
            data = time_bucket_gapfill(
                data,
                start,
                end,
                interval,
                creator=lambda date: PageViewsPerDayStat(
                    date=date, total_visits=0, visitors=0
                ),
            )
        return data


class AvgMetricPerDayStat(BaseModel):
    value: float
    date: IsoDatetime

    @staticmethod
    def from_base_query(
        base_query: Query,
        metric_name: MetricType,
        start: datetime.datetime,
        end: datetime.datetime,
    ) -> list[AvgMetricPerDayStat]:
        from app.utils.db import time_bucket_gapfill

        if settings.USE_TIMESCALEDB:
            date_column = func.time_bucket_gapfill(
                cast("1 day", INTERVAL),
                Event.timestamp,
                start,
                end,  # timestamps: see PageViewsPerDayStat
            )
        else:
            # Without timescale db, we can't use the time_bucket_gapfill function
            # so we have to do it manually in Python
            date_column = func.date_trunc("day", Event.timestamp)

        rows = (
            base_query.group_by(column("one_day"))
            .with_entities(
                date_column.label("one_day"),
                func.coalesce(func.avg(Event.metric_value), 0).label("average"),
            )
            .filter(Event.metric_name == metric_name)
            .order_by("one_day")
        )
        data = [AvgMetricPerDayStat(date=row[0], value=row[1]) for row in rows]
        if settings.USE_TIMESCALEDB is False:
            data = time_bucket_gapfill(
                data,
                start,
                end,
                IntervalType.DAY,
                creator=lambda date: AvgMetricPerDayStat(date=date, value=0),
            )
        return data


class LiveVisitorStat:
    @staticmethod
    def from_base_query(base_query: Query) -> int:
        now = arrow.now()

        row = (
            base_query.filter(
                Event.timestamp.between(now.shift(minutes=-5).datetime, now.datetime)
            )
            .with_entities(
                func.coalesce(func.count(func.distinct(Event.visitor_fingerprint)), 0),
            )
            .one()
        )
        recent_visitor_count = row[0]
        return recent_visitor_count


class SummaryStat(BaseModel):
    total_visits: int
    bounce_rate: int | None = None
    average_page_visit_time_seconds: float
    average_session_time_seconds: float
    visitors: int

    @staticmethod
    def _get_average_session_time(db: Session, base_query: Query) -> float:
        session_length = (Event.timestamp - Event.session_start).label("session_length")
        stmt = (
            base_query.ext(distinct_on(Event.visitor_fingerprint, Event.session_start))
            .filter(Event.session_start.isnot(None))
            .with_entities(session_length)
            .order_by(
                Event.visitor_fingerprint, Event.session_start, Event.timestamp.desc()
            )
        ).subquery()
        interval = (
            db.query(stmt)
            .filter(stmt.c.session_length > datetime.timedelta(0))
            .with_entities(func.avg(stmt.c.session_length))
            .one()[0]
        )
        return interval.total_seconds() if interval else 0

    @staticmethod
    def _get_average_page_visit_time(base_query: Query) -> float:
        avg_page_visit_time = (
            base_query.filter(Event.seconds_since_last_visit > text("interval '0'"))
            .with_entities(
                func.coalesce(
                    func.avg(Event.seconds_since_last_visit), text("interval '0'")
                )
            )
            .one()
        )
        return avg_page_visit_time[0].total_seconds()

    @staticmethod
    def _get_single_visit_visitors(base_query: Query) -> int:
        return (
            base_query.with_entities(Event.visitor_fingerprint)
            .group_by(Event.visitor_fingerprint)
            .having(func.count() == 1)
            .count()
        )

    @staticmethod
    def from_base_query(db: Session, base_query: Query):
        row = base_query.with_entities(
            func.coalesce(func.count(), 0),
            func.coalesce(func.count(func.distinct(Event.visitor_fingerprint)), 0),
        ).one()
        total_visits, total_visitors = row

        bounce_rate = None
        if total_visitors > 0:
            single_visit_visitors = SummaryStat._get_single_visit_visitors(base_query)
            multiple_visit_visitors = total_visitors - single_visit_visitors
            # truncated to an int, as Pydantic v1 did
            bounce_rate = int(
                single_visit_visitors
                / (single_visit_visitors + multiple_visit_visitors)
                * 100
            )
        return SummaryStat(
            total_visits=total_visits,
            visitors=total_visitors,
            bounce_rate=bounce_rate,
            average_page_visit_time_seconds=SummaryStat._get_average_page_visit_time(
                base_query
            ),
            average_session_time_seconds=SummaryStat._get_average_session_time(
                db, base_query
            ),
        )


class AnalyticsData(BaseModel):
    start: PydanticArrow
    end: PydanticArrow
    pages: list[AggregateStat] | None = None
    live_visitors: int | None = None
    summary: SummaryStat | None = None
    summary_previous_interval: SummaryStat | None = None

    lcp_per_day: list[AvgMetricPerDayStat] | None = None
    cls_per_day: list[AvgMetricPerDayStat] | None = None
    fp_per_day: list[AvgMetricPerDayStat] | None = None
    fid_per_day: list[AvgMetricPerDayStat] | None = None

    pageviews_per_day: list[PageViewsPerDayStat] | None = None

    browser_families: list[AggregateStat] | None = None
    countries: list[AggregateStat] | None = None
    screen_sizes: list[AggregateStat] | None = None
    os_families: list[AggregateStat] | None = None
    device_brands: list[AggregateStat] | None = None
    device_types: list[AggregateStat] | None = None
    referrer_mediums: list[AggregateStat] | None = None
    referrer_names: list[AggregateStat] | None = None
    utm_sources: list[AggregateStat] | None = None
    utm_mediums: list[AggregateStat] | None = None
    utm_campaigns: list[AggregateStat] | None = None
    utm_terms: list[AggregateStat] | None = None
    utm_contents: list[AggregateStat] | None = None
    custom_events: list[CustomEventStat] | None = None
    model_config = ConfigDict(arbitrary_types_allowed=True)
