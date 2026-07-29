import uuid
from typing import Any

from fastapi import APIRouter, Query
from sqlalchemy import ColumnElement, case, func, select

from app.api.v1._filter_deps import CommonFilters, build_filters
from app.deps import CurrentUser, DbSession, require_project_access
from app.models.events import LogEvent
from app.models.sitemap_robots import SitemapUrl
from app.services.crawl_waste import estimate_project_waste_percentage

router = APIRouter(prefix="/projects/{project_id}/dashboard", tags=["dashboard"])


@router.get("/summary")
def get_summary(project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters) -> dict:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    clauses = f.to_clauses()

    total = db.execute(select(func.count()).select_from(LogEvent).where(*clauses)).scalar_one()
    bot_total = db.execute(
        select(func.count()).select_from(LogEvent).where(*clauses, LogEvent.claimed_bot.is_(True))
    ).scalar_one()
    verified = db.execute(
        select(func.count()).select_from(LogEvent).where(*clauses, LogEvent.bot_verification_status == "verified")
    ).scalar_one()
    claimed_unverified = db.execute(
        select(func.count()).select_from(LogEvent).where(
            *clauses, LogEvent.claimed_bot.is_(True), LogEvent.bot_verification_status.in_(["failed", "pending", "lookup_error"])
        )
    ).scalar_one()
    unique_urls = db.execute(
        select(func.count(func.distinct(LogEvent.normalized_url))).where(*clauses, LogEvent.claimed_bot.is_(True))
    ).scalar_one()
    unique_ips = db.execute(
        select(func.count(func.distinct(LogEvent.client_ip))).where(*clauses, LogEvent.claimed_bot.is_(True))
    ).scalar_one()

    avg_rt, p50_rt = db.execute(
        select(func.avg(LogEvent.response_time_ms), func.percentile_cont(0.5).within_group(LogEvent.response_time_ms))
        .where(*clauses, LogEvent.response_time_ms.is_not(None))
    ).one()

    status_pcts = {}
    if total:
        rows = db.execute(
            select(
                case(
                    (LogEvent.status_code < 300, "2xx"),
                    (LogEvent.status_code < 400, "3xx"),
                    (LogEvent.status_code < 500, "4xx"),
                    else_="5xx",
                ).label("grp"),
                func.count(),
            ).where(*clauses, LogEvent.status_code.is_not(None)).group_by("grp")
        ).all()
        counted = sum(c for _, c in rows)
        for grp, c in rows:
            status_pcts[grp] = round(100 * c / counted, 1) if counted else 0.0

    for grp in ("2xx", "3xx", "4xx", "5xx"):
        status_pcts.setdefault(grp, 0.0)

    # URLs first discovered within the filtered date range (first-ever crawl date falls in range)
    first_seen_subq = (
        select(LogEvent.normalized_url, func.min(LogEvent.timestamp_utc).label("first_seen"))
        .where(LogEvent.project_id == project_id, LogEvent.claimed_bot.is_(True))
        .group_by(LogEvent.normalized_url)
        .subquery()
    )
    first_seen_conditions: list[ColumnElement[bool]] = [first_seen_subq.c.first_seen.is_not(None)]
    if f.date_from:
        first_seen_conditions.append(first_seen_subq.c.first_seen >= f.date_from)
    if f.date_to:
        first_seen_conditions.append(first_seen_subq.c.first_seen <= f.date_to)
    urls_first_discovered = db.execute(
        select(func.count()).select_from(first_seen_subq).where(*first_seen_conditions)
    ).scalar_one()

    sitemap_never_crawled = db.execute(
        select(func.count()).select_from(SitemapUrl).where(
            SitemapUrl.project_id == project_id, SitemapUrl.last_crawled_at.is_(None)
        )
    ).scalar_one()

    waste_pct = estimate_project_waste_percentage(db, project_id, f)

    return {
        "total_requests": total,
        "total_crawler_requests": bot_total,
        "verified_crawler_requests": verified,
        "claimed_but_unverified_requests": claimed_unverified,
        "unique_crawled_urls": unique_urls,
        "unique_crawler_ips": unique_ips,
        "avg_response_time_ms": round(avg_rt, 1) if avg_rt else None,
        "median_response_time_ms": round(p50_rt, 1) if p50_rt else None,
        "pct_2xx": status_pcts["2xx"],
        "pct_3xx": status_pcts["3xx"],
        "pct_4xx": status_pcts["4xx"],
        "pct_5xx": status_pcts["5xx"],
        "urls_first_discovered": urls_first_discovered,
        "estimated_wasted_crawl_percentage": waste_pct,
        "sitemap_urls_never_crawled": sitemap_never_crawled,
    }


DIMENSION_COLUMNS = {
    "crawler_family": LogEvent.crawler_family,
    "crawler_category": LogEvent.crawler_category,
    "crawler_device": LogEvent.crawler_device,
    "bot_verification_status": LogEvent.bot_verification_status,
    "directory": LogEvent.directory,
    "crawler_name": LogEvent.crawler_name,
}


@router.get("/breakdown")
def get_breakdown(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    filters: CommonFilters,
    dimension: str = Query(..., description="crawler_family|crawler_category|crawler_device|bot_verification_status|directory|crawler_name|hour_of_day|day_of_week|has_query_parameters"),
    limit: int = 20,
) -> dict:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    clauses = f.to_clauses()

    col: Any  # InstrumentedAttribute or a func.extract() expression, depending on dimension
    if dimension == "hour_of_day":
        col = func.extract("hour", LogEvent.timestamp_utc)
    elif dimension == "day_of_week":
        col = func.extract("dow", LogEvent.timestamp_utc)  # 0=Sunday
    elif dimension == "has_query_parameters":
        col = LogEvent.has_query_parameters
    elif dimension in DIMENSION_COLUMNS:
        col = DIMENSION_COLUMNS[dimension]
    else:
        return {"error": f"Unknown dimension: {dimension}"}

    rows = db.execute(
        select(col.label("key"), func.count().label("count"))
        .where(*clauses, col.is_not(None))
        .group_by("key")
        .order_by(func.count().desc())
        .limit(limit)
    ).all()
    return {"dimension": dimension, "data": [{"key": str(r.key), "count": r.count} for r in rows]}


@router.get("/timeseries")
def get_timeseries(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    filters: CommonFilters,
    metric: str = Query("requests", description="requests|status_codes|response_time_p95"),
    split: str = Query("none", description="none|bot_vs_human|status_group"),
) -> dict:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    clauses = f.to_clauses()

    day = func.date_trunc("day", LogEvent.timestamp_utc).label("day")

    if metric == "response_time_p95":
        rows = db.execute(
            select(day, func.percentile_cont(0.95).within_group(LogEvent.response_time_ms))
            .where(*clauses, LogEvent.response_time_ms.is_not(None))
            .group_by(day)
            .order_by(day)
        ).all()
        return {"metric": metric, "data": [{"date": str(d.date()), "value": round(v, 1) if v else 0} for d, v in rows]}

    if split == "bot_vs_human":
        rows = db.execute(
            select(day, LogEvent.claimed_bot, func.count())
            .where(*clauses)
            .group_by(day, LogEvent.claimed_bot)
            .order_by(day)
        ).all()
        series: dict[str, dict[str, int]] = {}
        for d, is_bot, c in rows:
            key = "bot" if is_bot else "human"
            series.setdefault(str(d.date()), {"bot": 0, "human": 0})[key] = c
        return {"metric": metric, "split": split, "data": [{"date": d, **v} for d, v in sorted(series.items())]}

    if split == "status_group":
        grp = case(
            (LogEvent.status_code < 300, "2xx"),
            (LogEvent.status_code < 400, "3xx"),
            (LogEvent.status_code < 500, "4xx"),
            else_="5xx",
        )
        rows = db.execute(
            select(day, grp.label("grp"), func.count())
            .where(*clauses, LogEvent.status_code.is_not(None))
            .group_by(day, "grp")
            .order_by(day)
        ).all()
        series = {}
        for d, g, c in rows:
            series.setdefault(str(d.date()), {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0})[g] = c
        return {"metric": metric, "split": split, "data": [{"date": d, **v} for d, v in sorted(series.items())]}

    rows = db.execute(select(day, func.count()).where(*clauses).group_by(day).order_by(day)).all()
    return {"metric": metric, "data": [{"date": str(d.date()), "value": c} for d, c in rows]}
