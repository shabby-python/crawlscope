import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Depends

from app.services.query_filters import LogEventFilters


def common_log_filters(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    crawler_name: str | None = None,
    crawler_family: str | None = None,
    crawler_category: str | None = None,
    bot_verification_status: str | None = None,
    status_code: int | None = None,
    status_group: str | None = None,
    directory: str | None = None,
    url_search: str | None = None,
    url_regex: str | None = None,
    http_method: str | None = None,
    crawler_device: str | None = None,
    response_time_min_ms: float | None = None,
    response_time_max_ms: float | None = None,
    file_extension: str | None = None,
    has_query_parameters: bool | None = None,
    upload_id: uuid.UUID | None = None,
    client_ip: str | None = None,
    user_agent_search: str | None = None,
    claimed_bot: bool | None = None,
) -> dict:
    """Returns kwargs (minus project_id) for LogEventFilters — project_id is
    filled in per-route after the tenant-access check runs.
    """
    return {
        "date_from": date_from, "date_to": date_to, "crawler_name": crawler_name,
        "crawler_family": crawler_family, "crawler_category": crawler_category,
        "bot_verification_status": bot_verification_status, "status_code": status_code,
        "status_group": status_group, "directory": directory, "url_search": url_search,
        "url_regex": url_regex, "http_method": http_method, "crawler_device": crawler_device,
        "response_time_min_ms": response_time_min_ms, "response_time_max_ms": response_time_max_ms,
        "file_extension": file_extension, "has_query_parameters": has_query_parameters,
        "upload_id": upload_id, "client_ip": client_ip, "user_agent_search": user_agent_search,
        "claimed_bot": claimed_bot,
    }


CommonFilters = Annotated[dict, Depends(common_log_filters)]


def build_filters(project_id: uuid.UUID, raw: dict) -> LogEventFilters:
    return LogEventFilters(project_id=project_id, **raw)
