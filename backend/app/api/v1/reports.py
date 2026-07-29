import uuid

from fastapi import APIRouter, Query

from app.api.v1._filter_deps import CommonFilters, build_filters
from app.deps import CurrentUser, DbSession, require_project_access
from app.services import reports as reports_service
from app.services.crawl_waste import compute_waste_breakdown

router = APIRouter(prefix="/projects/{project_id}/reports", tags=["reports"])


@router.get("/urls")
def get_url_report(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters,
    limit: int = Query(100, le=1000), offset: int = 0,
    order_by: str = Query("total_requests", pattern="^(total_requests|last_crawled|first_crawled)$"),
    ascending: bool = False,
) -> list[dict]:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    return reports_service.url_report(db, project_id, f, limit, offset, order_by, ascending)


@router.get("/urls/least-crawled")
def get_least_crawled_urls(project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters, limit: int = 100) -> list[dict]:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    return reports_service.url_report(db, project_id, f, limit, 0, "total_requests", ascending=True)


@router.get("/urls/recently-discovered")
def get_recently_discovered_urls(project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters, limit: int = 100) -> list[dict]:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    return reports_service.url_report(db, project_id, f, limit, 0, "first_crawled", ascending=False)


@router.get("/directories")
def get_directory_report(project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters, limit: int = Query(100, le=1000)) -> list[dict]:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    return reports_service.directory_report(db, project_id, f, limit)


@router.get("/crawlers")
def get_crawler_report(project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters) -> list[dict]:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    return reports_service.crawler_report(db, project_id, f)


@router.get("/status-codes")
def get_status_code_report(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters,
    status_group: str | None = Query(None, pattern="^[2-5]xx$"),
) -> list[dict]:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    return reports_service.status_code_report(db, project_id, f, status_group)


@router.get("/response-times")
def get_response_time_report(project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters, limit: int = Query(50, le=500)) -> dict:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    return reports_service.response_time_report(db, project_id, f, limit)


@router.get("/query-parameters")
def get_query_parameter_report(project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters) -> list[dict]:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    return reports_service.query_parameter_report(db, project_id, f)


@router.get("/crawl-waste")
def get_crawl_waste_report(project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters) -> dict:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    breakdown = compute_waste_breakdown(db, project_id, f)
    return {
        "total_bot_requests": breakdown.total_bot_requests,
        "estimated_waste_percentage": breakdown.estimated_waste_percentage,
        "weighted_total": breakdown.weighted_total,
        "categories": {
            "tracking_parameter": breakdown.tracking,
            "faceted_navigation": breakdown.faceted_navigation,
            "pagination": breakdown.pagination,
            "internal_search": breakdown.internal_search,
            "session_id": breakdown.session_id,
            "repeated_redirect": breakdown.repeated_redirect,
            "repeated_error": breakdown.repeated_error,
            "duplicate_variant": breakdown.duplicate_variant,
            "robots_blocked": breakdown.robots_blocked,
        },
        "note": "This is an estimate based on configurable heuristics (see docs/crawl-waste-formula.md), not a proven fact.",
    }
