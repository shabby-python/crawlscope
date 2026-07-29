"""Builds the shared WHERE-clause filter set used by the dashboard, every
report endpoint, and the log explorer — one place so "global filters" behave
identically everywhere they appear, per the product spec.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, and_

from app.models.events import LogEvent


@dataclass
class LogEventFilters:
    project_id: uuid.UUID
    date_from: datetime | None = None
    date_to: datetime | None = None
    crawler_name: str | None = None
    crawler_family: str | None = None
    crawler_category: str | None = None
    bot_verification_status: str | None = None
    status_code: int | None = None
    status_group: str | None = None  # "2xx" | "3xx" | "4xx" | "5xx"
    directory: str | None = None
    url_search: str | None = None  # substring match on normalized_url
    url_regex: str | None = None  # POSIX regex match on normalized_url
    http_method: str | None = None
    crawler_device: str | None = None
    response_time_min_ms: float | None = None
    response_time_max_ms: float | None = None
    file_extension: str | None = None
    has_query_parameters: bool | None = None
    upload_id: uuid.UUID | None = None
    client_ip: str | None = None
    user_agent_search: str | None = None
    claimed_bot: bool | None = None

    def to_clauses(self) -> list[ColumnElement]:
        clauses: list[ColumnElement] = [LogEvent.project_id == self.project_id]
        if self.date_from:
            clauses.append(LogEvent.timestamp_utc >= self.date_from)
        if self.date_to:
            clauses.append(LogEvent.timestamp_utc <= self.date_to)
        if self.crawler_name:
            clauses.append(LogEvent.crawler_name == self.crawler_name)
        if self.crawler_family:
            clauses.append(LogEvent.crawler_family == self.crawler_family)
        if self.crawler_category:
            clauses.append(LogEvent.crawler_category == self.crawler_category)
        if self.bot_verification_status:
            clauses.append(LogEvent.bot_verification_status == self.bot_verification_status)
        if self.status_code:
            clauses.append(LogEvent.status_code == self.status_code)
        if self.status_group:
            low = int(self.status_group[0]) * 100
            clauses.append(and_(LogEvent.status_code >= low, LogEvent.status_code < low + 100))
        if self.directory:
            clauses.append(LogEvent.directory == self.directory)
        if self.url_search:
            clauses.append(LogEvent.normalized_url.ilike(f"%{self.url_search}%"))
        if self.url_regex:
            clauses.append(LogEvent.normalized_url.op("~")(self.url_regex))
        if self.http_method:
            clauses.append(LogEvent.http_method == self.http_method.upper())
        if self.crawler_device:
            clauses.append(LogEvent.crawler_device == self.crawler_device)
        if self.response_time_min_ms is not None:
            clauses.append(LogEvent.response_time_ms >= self.response_time_min_ms)
        if self.response_time_max_ms is not None:
            clauses.append(LogEvent.response_time_ms <= self.response_time_max_ms)
        if self.file_extension:
            clauses.append(LogEvent.file_extension == self.file_extension)
        if self.has_query_parameters is not None:
            clauses.append(LogEvent.has_query_parameters == self.has_query_parameters)
        if self.upload_id:
            clauses.append(LogEvent.upload_id == self.upload_id)
        if self.client_ip:
            clauses.append(LogEvent.client_ip == self.client_ip)
        if self.user_agent_search:
            clauses.append(LogEvent.user_agent.ilike(f"%{self.user_agent_search}%"))
        if self.claimed_bot is not None:
            clauses.append(LogEvent.claimed_bot == self.claimed_bot)
        return clauses
