"""Read-only aggregation queries backing the report API endpoints and CSV
exports (both consume the same functions here, so a report's JSON view and
its CSV export can never drift apart).
"""

import statistics
import uuid
from datetime import datetime

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.events import LogEvent
from app.models.sitemap_robots import SitemapUrl
from app.services.query_filters import LogEventFilters


def _status_group_case():
    return case(
        (LogEvent.status_code < 300, "2xx"),
        (LogEvent.status_code < 400, "3xx"),
        (LogEvent.status_code < 500, "4xx"),
        else_="5xx",
    )


def url_report(db: Session, project_id: uuid.UUID, filters: LogEventFilters, limit: int = 100, offset: int = 0, order_by: str = "total_requests", ascending: bool = False) -> list[dict]:
    clauses = [*filters.to_clauses(), LogEvent.claimed_bot.is_(True)]

    base = (
        select(
            LogEvent.normalized_url,
            func.count().label("total_requests"),
            func.min(LogEvent.timestamp_utc).label("first_crawled"),
            func.max(LogEvent.timestamp_utc).label("last_crawled"),
            func.count(func.distinct(LogEvent.crawler_family)).label("unique_crawler_families"),
            func.avg(LogEvent.response_time_ms).label("avg_response_time_ms"),
            func.percentile_cont(0.5).within_group(LogEvent.response_time_ms).label("median_response_time_ms"),
            func.bool_or(LogEvent.has_query_parameters).label("has_query_parameters"),
        )
        .where(*clauses)
        .group_by(LogEvent.normalized_url)
    )
    order_col = {
        "total_requests": base.selected_columns.total_requests,
        "last_crawled": base.selected_columns.last_crawled,
        "first_crawled": base.selected_columns.first_crawled,
    }.get(order_by, base.selected_columns.total_requests)
    base = base.order_by(order_col.asc() if ascending else order_col.desc()).limit(limit).offset(offset)

    rows = db.execute(base).all()
    urls = [r.normalized_url for r in rows]
    if not urls:
        return []

    # status distribution per URL
    status_rows = db.execute(
        select(LogEvent.normalized_url, _status_group_case().label("grp"), func.count())
        .where(*clauses, LogEvent.normalized_url.in_(urls), LogEvent.status_code.is_not(None))
        .group_by(LogEvent.normalized_url, "grp")
    ).all()
    status_by_url: dict[str, dict[str, int]] = {}
    for url, grp, count in status_rows:
        status_by_url.setdefault(url, {}).setdefault(grp, count)

    # most frequent crawler per URL
    crawler_rows = db.execute(
        select(LogEvent.normalized_url, LogEvent.crawler_name, func.count().label("n"))
        .where(*clauses, LogEvent.normalized_url.in_(urls))
        .group_by(LogEvent.normalized_url, LogEvent.crawler_name)
    ).all()
    top_crawler: dict[str, tuple[str, int]] = {}
    for url, crawler, n in crawler_rows:
        if url not in top_crawler or n > top_crawler[url][1]:
            top_crawler[url] = (crawler, n)

    # crawl-gap stats: fetch all timestamps for these URLs (bounded by pagination, not full table)
    ts_rows = db.execute(
        select(LogEvent.normalized_url, LogEvent.timestamp_utc)
        .where(*clauses, LogEvent.normalized_url.in_(urls), LogEvent.timestamp_utc.is_not(None))
        .order_by(LogEvent.normalized_url, LogEvent.timestamp_utc)
    ).all()
    timestamps_by_url: dict[str, list[datetime]] = {}
    for url, ts in ts_rows:
        timestamps_by_url.setdefault(url, []).append(ts)

    sitemap_urls = set(
        db.execute(select(SitemapUrl.normalized_url).where(SitemapUrl.project_id == project_id)).scalars()
    )

    results = []
    for r in rows:
        gaps_days: list[float] = []
        ts_list = timestamps_by_url.get(r.normalized_url, [])
        for a, b in zip(ts_list, ts_list[1:], strict=False):
            gaps_days.append((b - a).total_seconds() / 86400)

        results.append({
            "normalized_url": r.normalized_url,
            "total_requests": r.total_requests,
            "first_crawled": r.first_crawled.isoformat() if r.first_crawled else None,
            "last_crawled": r.last_crawled.isoformat() if r.last_crawled else None,
            "unique_crawler_families": r.unique_crawler_families,
            "most_frequent_crawler": top_crawler.get(r.normalized_url, (None, 0))[0],
            "avg_response_time_ms": round(r.avg_response_time_ms, 1) if r.avg_response_time_ms else None,
            "median_response_time_ms": round(r.median_response_time_ms, 1) if r.median_response_time_ms else None,
            "status_code_distribution": status_by_url.get(r.normalized_url, {}),
            "avg_days_between_crawls": round(statistics.mean(gaps_days), 2) if gaps_days else None,
            "median_days_between_crawls": round(statistics.median(gaps_days), 2) if gaps_days else None,
            "max_crawl_gap_days": round(max(gaps_days), 2) if gaps_days else None,
            "has_query_parameters": r.has_query_parameters,
            "in_sitemap": r.normalized_url in sitemap_urls,
        })
    return results


def directory_report(db: Session, project_id: uuid.UUID, filters: LogEventFilters, limit: int = 100) -> list[dict]:
    clauses = [*filters.to_clauses(), LogEvent.claimed_bot.is_(True)]
    rows = db.execute(
        select(
            LogEvent.directory,
            func.count().label("total_requests"),
            func.count(func.distinct(LogEvent.normalized_url)).label("unique_urls"),
            func.avg(LogEvent.response_time_ms).label("avg_response_time_ms"),
            func.avg(case((LogEvent.has_query_parameters, 1.0), else_=0.0)).label("query_param_pct"),
            func.max(LogEvent.timestamp_utc).label("last_crawled"),
        )
        .where(*clauses, LogEvent.directory.is_not(None))
        .group_by(LogEvent.directory)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()

    directories = [r.directory for r in rows]
    status_rows = db.execute(
        select(LogEvent.directory, _status_group_case().label("grp"), func.count())
        .where(*clauses, LogEvent.directory.in_(directories), LogEvent.status_code.is_not(None))
        .group_by(LogEvent.directory, "grp")
    ).all()
    status_by_dir: dict[str, dict[str, int]] = {}
    for d, grp, count in status_rows:
        status_by_dir.setdefault(d, {})[grp] = count

    crawler_rows = db.execute(
        select(LogEvent.directory, LogEvent.crawler_name, func.count().label("n"))
        .where(*clauses, LogEvent.directory.in_(directories))
        .group_by(LogEvent.directory, LogEvent.crawler_name)
    ).all()
    top_crawler: dict[str, tuple[str, int]] = {}
    for d, crawler, n in crawler_rows:
        if d not in top_crawler or n > top_crawler[d][1]:
            top_crawler[d] = (crawler, n)

    return [
        {
            "directory": r.directory,
            "total_requests": r.total_requests,
            "unique_urls": r.unique_urls,
            "most_common_crawler": top_crawler.get(r.directory, (None, 0))[0],
            "status_code_distribution": status_by_dir.get(r.directory, {}),
            "avg_response_time_ms": round(r.avg_response_time_ms, 1) if r.avg_response_time_ms else None,
            "query_parameter_percentage": round(100 * r.query_param_pct, 1) if r.query_param_pct else 0.0,
            "last_crawled": r.last_crawled.isoformat() if r.last_crawled else None,
        }
        for r in rows
    ]


def crawler_report(db: Session, project_id: uuid.UUID, filters: LogEventFilters) -> list[dict]:
    clauses = [*filters.to_clauses(), LogEvent.claimed_bot.is_(True)]
    rows = db.execute(
        select(
            LogEvent.crawler_name,
            LogEvent.crawler_family,
            LogEvent.crawler_category,
            func.count().label("total_requests"),
            func.count(func.distinct(LogEvent.normalized_url)).label("unique_urls"),
            func.avg(LogEvent.response_time_ms).label("avg_response_time_ms"),
            func.count().filter(LogEvent.bot_verification_status == "verified").label("verified_count"),
            func.count().filter(LogEvent.status_code >= 400).label("error_count"),
            func.max(LogEvent.timestamp_utc).label("last_seen"),
        )
        .where(*clauses, LogEvent.crawler_name.is_not(None))
        .group_by(LogEvent.crawler_name, LogEvent.crawler_family, LogEvent.crawler_category)
        .order_by(func.count().desc())
    ).all()
    return [
        {
            "crawler_name": r.crawler_name,
            "crawler_family": r.crawler_family,
            "crawler_category": r.crawler_category,
            "total_requests": r.total_requests,
            "unique_urls": r.unique_urls,
            "avg_response_time_ms": round(r.avg_response_time_ms, 1) if r.avg_response_time_ms else None,
            "verified_count": r.verified_count,
            "verified_percentage": round(100 * r.verified_count / r.total_requests, 1) if r.total_requests else 0.0,
            "error_count": r.error_count,
            "error_rate_percentage": round(100 * r.error_count / r.total_requests, 1) if r.total_requests else 0.0,
            "last_seen": r.last_seen.isoformat() if r.last_seen else None,
        }
        for r in rows
    ]


def status_code_report(db: Session, project_id: uuid.UUID, filters: LogEventFilters, status_group: str | None = None) -> list[dict]:
    clauses = [*filters.to_clauses(), LogEvent.claimed_bot.is_(True), LogEvent.status_code.is_not(None)]
    if status_group:
        low = int(status_group[0]) * 100
        clauses.append(LogEvent.status_code >= low)
        clauses.append(LogEvent.status_code < low + 100)

    rows = db.execute(
        select(
            LogEvent.normalized_url,
            LogEvent.status_code,
            func.count().label("request_count"),
            func.min(LogEvent.timestamp_utc).label("first_occurrence"),
            func.max(LogEvent.timestamp_utc).label("last_occurrence"),
            func.array_agg(func.distinct(LogEvent.crawler_family)).label("crawler_families"),
        )
        .where(*clauses)
        .group_by(LogEvent.normalized_url, LogEvent.status_code)
        .order_by(func.count().desc())
        .limit(500)
    ).all()
    return [
        {
            "normalized_url": r.normalized_url,
            "status_code": r.status_code,
            "request_count": r.request_count,
            "first_occurrence": r.first_occurrence.isoformat() if r.first_occurrence else None,
            "last_occurrence": r.last_occurrence.isoformat() if r.last_occurrence else None,
            "affected_crawler_families": [c for c in (r.crawler_families or []) if c],
        }
        for r in rows
    ]


def response_time_report(db: Session, project_id: uuid.UUID, filters: LogEventFilters, limit: int = 100) -> dict:
    clauses = [*filters.to_clauses(), LogEvent.response_time_ms.is_not(None)]

    percentiles = db.execute(
        select(
            func.percentile_cont(0.5).within_group(LogEvent.response_time_ms),
            func.percentile_cont(0.75).within_group(LogEvent.response_time_ms),
            func.percentile_cont(0.90).within_group(LogEvent.response_time_ms),
            func.percentile_cont(0.95).within_group(LogEvent.response_time_ms),
            func.percentile_cont(0.99).within_group(LogEvent.response_time_ms),
            func.avg(LogEvent.response_time_ms),
        ).where(*clauses)
    ).one()

    slowest_urls = db.execute(
        select(LogEvent.normalized_url, func.avg(LogEvent.response_time_ms).label("avg_ms"), func.count().label("n"))
        .where(*clauses)
        .group_by(LogEvent.normalized_url)
        .order_by(func.avg(LogEvent.response_time_ms).desc())
        .limit(limit)
    ).all()

    slowest_directories = db.execute(
        select(LogEvent.directory, func.avg(LogEvent.response_time_ms).label("avg_ms"), func.count().label("n"))
        .where(*clauses, LogEvent.directory.is_not(None))
        .group_by(LogEvent.directory)
        .order_by(func.avg(LogEvent.response_time_ms).desc())
        .limit(limit)
    ).all()

    by_crawler = db.execute(
        select(LogEvent.crawler_name, func.avg(LogEvent.response_time_ms).label("avg_ms"))
        .where(*clauses, LogEvent.crawler_name.is_not(None))
        .group_by(LogEvent.crawler_name)
        .order_by(func.avg(LogEvent.response_time_ms).desc())
    ).all()

    return {
        "p50": round(percentiles[0], 1) if percentiles[0] else None,
        "p75": round(percentiles[1], 1) if percentiles[1] else None,
        "p90": round(percentiles[2], 1) if percentiles[2] else None,
        "p95": round(percentiles[3], 1) if percentiles[3] else None,
        "p99": round(percentiles[4], 1) if percentiles[4] else None,
        "average": round(percentiles[5], 1) if percentiles[5] else None,
        "slowest_urls": [{"normalized_url": u, "avg_response_time_ms": round(a, 1), "requests": n} for u, a, n in slowest_urls],
        "slowest_directories": [{"directory": d, "avg_response_time_ms": round(a, 1), "requests": n} for d, a, n in slowest_directories],
        "by_crawler": [{"crawler_name": c, "avg_response_time_ms": round(a, 1)} for c, a in by_crawler],
    }


def query_parameter_report(db: Session, project_id: uuid.UUID, filters: LogEventFilters) -> list[dict]:
    clauses = [*filters.to_clauses(), LogEvent.has_query_parameters.is_(True)]
    rows = db.execute(
        select(LogEvent.query_parameter_names, LogEvent.normalized_path, LogEvent.status_code, LogEvent.timestamp_utc, LogEvent.crawler_family)
        .where(*clauses)
        .limit(200_000)  # bounded scan; see docs/scaling-recommendations.md for the precomputed-table upgrade path
    ).all()

    stats: dict[str, dict] = {}
    for names, path, status, ts, family in rows:
        for name in names or []:
            s = stats.setdefault(name, {"count": 0, "urls": set(), "families": set(), "statuses": {}, "first": ts, "last": ts})
            s["count"] += 1
            s["urls"].add(path)
            if family:
                s["families"].add(family)
            if status:
                grp = f"{status // 100}xx"
                s["statuses"][grp] = s["statuses"].get(grp, 0) + 1
            if ts and ts < s["first"]:
                s["first"] = ts
            if ts and ts > s["last"]:
                s["last"] = ts

    total = sum(s["count"] for s in stats.values()) or 1
    return sorted(
        [
            {
                "parameter_name": name,
                "total_requests": s["count"],
                "unique_urls": len(s["urls"]),
                "crawler_families": sorted(s["families"]),
                "status_code_distribution": s["statuses"],
                "first_seen": s["first"].isoformat() if s["first"] else None,
                "last_seen": s["last"].isoformat() if s["last"] else None,
                "percentage_of_total_requests": round(100 * s["count"] / total, 1),
            }
            for name, s in stats.items()
        ],
        key=lambda r: -r["total_requests"],
    )
