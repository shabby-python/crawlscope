import uuid

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.v1._filter_deps import CommonFilters, build_filters
from app.deps import CurrentUser, DbSession, require_project_access
from app.exceptions import NotFoundError
from app.models.events import LogEvent

router = APIRouter(tags=["log-events"])

SORTABLE_COLUMNS = {
    "timestamp_utc": LogEvent.timestamp_utc,
    "status_code": LogEvent.status_code,
    "response_time_ms": LogEvent.response_time_ms,
    "response_bytes": LogEvent.response_bytes,
    "normalized_url": LogEvent.normalized_url,
    "crawler_name": LogEvent.crawler_name,
}


@router.get("/projects/{project_id}/log-events")
def search_log_events(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    filters: CommonFilters,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    sort_by: str = Query("timestamp_utc"),
    sort_desc: bool = True,
) -> dict:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    clauses = f.to_clauses()

    total = db.execute(select(func.count()).select_from(LogEvent).where(*clauses)).scalar_one()

    sort_col = SORTABLE_COLUMNS.get(sort_by, LogEvent.timestamp_utc)
    stmt = (
        select(LogEvent)
        .where(*clauses)
        .order_by(sort_col.desc() if sort_desc else sort_col.asc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    rows = db.execute(stmt).scalars().all()

    data = [
        {
            "id": str(r.id),
            "timestamp_utc": r.timestamp_utc.isoformat() if r.timestamp_utc else None,
            "client_ip": r.client_ip,
            "crawler_name": r.crawler_name,
            "crawler_category": r.crawler_category,
            "bot_verification_status": r.bot_verification_status,
            "http_method": r.http_method,
            "normalized_url": r.normalized_url,
            "status_code": r.status_code,
            "response_bytes": r.response_bytes,
            "response_time_ms": r.response_time_ms,
            "referrer": r.referrer,
            "user_agent": r.user_agent,
            "upload_id": str(r.upload_id),
        }
        for r in rows
    ]
    return {"data": data, "meta": {"page": page, "page_size": page_size, "total": total}}


@router.get("/log-events/{event_id}")
def get_log_event(event_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    event = db.get(LogEvent, event_id)
    if event is None:
        raise NotFoundError("LogEvent")
    require_project_access(db, user, event.project_id)
    return {
        "id": str(event.id),
        "timestamp_utc": event.timestamp_utc.isoformat() if event.timestamp_utc else None,
        "timestamp_original": event.timestamp_original,
        "client_ip": event.client_ip,
        "http_method": event.http_method,
        "host": event.host,
        "protocol": event.protocol,
        "raw_request": event.raw_request,
        "raw_path": event.raw_path,
        "normalized_path": event.normalized_path,
        "query_string": event.query_string,
        "normalized_url": event.normalized_url,
        "status_code": event.status_code,
        "response_bytes": event.response_bytes,
        "response_time_ms": event.response_time_ms,
        "referrer": event.referrer,
        "user_agent": event.user_agent,
        "crawler_name": event.crawler_name,
        "crawler_family": event.crawler_family,
        "crawler_category": event.crawler_category,
        "crawler_device": event.crawler_device,
        "claimed_bot": event.claimed_bot,
        "bot_verification_status": event.bot_verification_status,
        "directory": event.directory,
        "file_extension": event.file_extension,
        "query_parameter_names": event.query_parameter_names,
        "raw_log_line": event.raw_log_line,  # safely returned as JSON string data — never rendered as HTML
    }
