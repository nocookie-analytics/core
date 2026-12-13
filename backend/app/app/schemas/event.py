from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal
from uuid import uuid4

import pydantic
from fastapi import Query
from fastapi.exceptions import HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from pydantic.types import UUID4
from starlette.requests import Request

from app.models.event import EventType, MetricType
from app.utils.geolocation import get_ip_from_request


# Shared properties
class EventBase(BaseModel):
    event_type: EventType


class EventCreated(BaseModel):
    success: bool = True
    error: str | None = None
    page_view_id: UUID4 | None = None


class EventCreate(EventBase):
    @classmethod
    def depends(
        cls,
        request: Request,
        et: EventType = Query(None, description="Event type"),
        w: int | None = None,
        h: int | None = None,
        tz: str | None = Query(None, description="Timezone"),
        url: str | None = Query(None, description="Current page URL"),
        ref: str | None = Query(None, description="Referrer"),
    ) -> PageViewEventCreate:
        try:
            event_type = EventType(et)
        except ValueError:
            raise HTTPException(status_code=400, detail="Bad event type")
        if event_type == EventType.page_view:
            page_view_id = UUID4(uuid4().hex)
        else:
            raise HTTPException(
                status_code=400, detail="This route is only for page view events"
            )

        try:
            return PageViewEventCreate(
                event_type=event_type,
                referrer=ref or None,
                user_timezone=tz or None,
                ua_string=request.headers.get("user-agent"),
                url=url,
                width=w,
                height=h,
                page_view_id=page_view_id,
                ip=get_ip_from_request(request),
            )
        except pydantic.ValidationError as e:
            # TODO: Return error fields from exception
            raise HTTPException(
                status_code=400,
                detail=e.errors(include_url=False, include_context=False),
            )


class PageViewEventCreate(EventBase):
    event_type: Literal[EventType.page_view] = EventType.page_view
    page_view_id: UUID4
    ua_string: str
    width: int | None = None
    height: int | None = None
    url: str | None = None
    referrer: str | None = None
    user_timezone: str | None = None
    ip: str | None = None

    @classmethod
    def depends(
        cls,
        request: Request,
        url: str = Query(..., description="Current page URL"),
        w: int | None = Query(None, description="Screen width (pixels)"),
        h: int | None = Query(None, description="Screen height (pixels)"),
        tz: str | None = Query(None, description="Timezone"),
        ref: str | None = Query(None, description="Referrer"),
    ):
        page_view_id = UUID4(uuid4().hex)
        try:
            return cls(
                event_type=EventType.page_view,
                referrer=ref or None,
                user_timezone=tz or None,
                ua_string=request.headers.get("user-agent"),
                url=url,
                width=w,
                height=h,
                page_view_id=page_view_id,
                ip=get_ip_from_request(request),
            )
        except pydantic.ValidationError as e:
            # TODO: Return error fields from exception
            raise HTTPException(
                status_code=400,
                detail=e.errors(include_url=False, include_context=False),
            )


class CustomEventCreate(EventBase):
    event_type: Literal[EventType.custom] = EventType.custom
    page_view_id: UUID4
    event_name: Annotated[str, StringConstraints(min_length=2, max_length=50)]
    event_value: Decimal = Decimal(1)

    @classmethod
    def depends(
        cls,
        url: str = Query(..., description="Current page URL"),
        page_view_id: UUID4 = Query(
            ..., description="Page view ID (from a page view event)"
        ),
        event_name: str = Query(..., description="Event name"),
        event_value: Decimal | None = Query(
            Decimal(1), description="Event value (numeric)"
        ),
    ):
        try:
            return cls(
                page_view_id=page_view_id,
                event_name=event_name,
                event_value=event_value,
            )
        except pydantic.ValidationError as e:
            raise HTTPException(
                status_code=400,
                detail=e.errors(include_url=False, include_context=False),
            )


class MetricEventCreate(EventBase):
    event_type: Literal[EventType.metric] = EventType.metric
    page_view_id: UUID4
    metric_name: MetricType
    metric_value: Decimal

    @classmethod
    def depends(
        cls,
        url: str = Query(None, description="Current page URL"),
        page_view_id: UUID4 = Query(
            None, description="Page view ID (from a page view event)"
        ),
        metric_name: str = Query(None, description="Metric name"),
        metric_value: Decimal | None = Query(
            Decimal(1), description="Metric value (numeric)"
        ),
    ):
        try:
            return cls(
                page_view_id=page_view_id,
                metric_name=metric_name,
                metric_value=metric_value,
            )
        except pydantic.ValidationError as e:
            raise HTTPException(
                status_code=400,
                detail=e.errors(include_url=False, include_context=False),
            )


class EventUpdate(EventBase):
    pass


# Properties shared by models stored in DB
class EventInDBBase(EventBase):
    id: int
    domain_name: str
    owner_id: int
    model_config = ConfigDict(from_attributes=True)
