"""Crawl-waste estimation.

Formula (documented per project in docs/crawl-waste-formula.md, and always
surfaced as an *estimate* — never a proven fact, since a log alone cannot
prove intent):

    estimated_wasted_requests =
          w_tracking          * requests on tracking-parameter URLs
        + w_faceted            * requests on faceted-navigation-parameter URLs
        + w_pagination         * requests on pagination-parameter URLs
        + w_internal_search    * requests on internal-search URLs
        + w_session            * requests on session-identifier URLs
        + w_repeated_redirect  * bot requests hitting a URL that 3xx'd more than once
        + w_repeated_error     * bot requests hitting a URL that 4xx/5xx'd more than once
        + w_duplicate_variant  * requests whose raw path needed normalization (case/slash/encoding)
        + w_robots_blocked     * bot requests on a robots.txt-disallowed path

Each `w_*` is a project-configurable weight (`ProjectSettings.crawl_waste_rules`,
default 1.0 = "count fully", 0 = "ignore this category"). A request can match
more than one category; the categories are not mutually exclusive, so the
weighted sum can exceed the raw bot-request count for badly-affected sites —
this is intentional (it reflects overlapping problems on the same requests),
but `estimate_project_waste_percentage` caps the reported percentage at 100.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.core import ProjectSettings
from app.models.events import LogEvent
from app.models.sitemap_robots import RobotsImport
from app.services.query_filters import LogEventFilters
from app.services.robots_service import path_is_disallowed

FACETED_PARAMS = {"color", "size", "brand", "filter", "facet", "attr"}
SORT_PARAMS = {"sort", "order", "orderby", "sort_by"}
PAGINATION_PARAMS = {"page", "p", "offset", "start"}
SEARCH_PARAMS = {"q", "query", "search", "s"}
SESSION_PARAMS = {"sessionid", "session_id", "sid", "phpsessid", "jsessionid"}


@dataclass
class WasteBreakdown:
    tracking: int
    faceted_navigation: int
    pagination: int
    internal_search: int
    session_id: int
    repeated_redirect: int
    repeated_error: int
    duplicate_variant: int
    robots_blocked: int
    total_bot_requests: int
    weighted_total: float
    estimated_waste_percentage: float


def _param_match_count(db: Session, clauses: list, params: set[str]) -> int:
    if not params:
        return 0
    rows = db.execute(
        select(LogEvent.query_parameter_names).where(*clauses, LogEvent.has_query_parameters.is_(True))
    ).scalars()
    count = 0
    for names in rows:
        if names and params.intersection(names):
            count += 1
    return count


def compute_waste_breakdown(db: Session, project_id: uuid.UUID, filters: LogEventFilters) -> WasteBreakdown:
    settings = db.execute(select(ProjectSettings).where(ProjectSettings.project_id == project_id)).scalar_one()
    weights = settings.crawl_waste_rules or {}

    bot_clauses = [*filters.to_clauses(), LogEvent.claimed_bot.is_(True)]

    total_bot = db.execute(select(func.count()).select_from(LogEvent).where(*bot_clauses)).scalar_one()

    tracking = _param_match_count(db, bot_clauses, set(settings.tracking_parameters or []))
    faceted = _param_match_count(db, bot_clauses, FACETED_PARAMS | SORT_PARAMS)
    pagination = _param_match_count(db, bot_clauses, PAGINATION_PARAMS)
    internal_search = _param_match_count(db, bot_clauses, SEARCH_PARAMS)
    session = _param_match_count(db, bot_clauses, SESSION_PARAMS)

    # repeated redirect / error: group by (normalized_url, status) with count > 1, sum group sizes
    def repeated_status_count(low: int, high: int) -> int:
        grouped = (
            select(LogEvent.normalized_url, LogEvent.status_code, func.count().label("n"))
            .where(*bot_clauses, LogEvent.status_code >= low, LogEvent.status_code < high)
            .group_by(LogEvent.normalized_url, LogEvent.status_code)
            .having(func.count() > 1)
            .subquery()
        )
        # PostgreSQL SUM() over an integer count column comes back as a
        # Decimal via psycopg, not an int — cast explicitly or the later
        # `weight * count` arithmetic (float * Decimal) raises a TypeError.
        return int(db.execute(select(func.coalesce(func.sum(grouped.c.n), 0))).scalar_one())

    repeated_redirect = repeated_status_count(300, 400)
    repeated_error = repeated_status_count(400, 600)

    duplicate_variant = db.execute(
        select(func.count()).select_from(LogEvent).where(*bot_clauses, LogEvent.raw_path != LogEvent.normalized_path)
    ).scalar_one()

    robots_blocked = 0
    robots_import = db.execute(
        select(RobotsImport).where(RobotsImport.project_id == project_id).order_by(RobotsImport.created_at.desc())
    ).scalars().first()
    if robots_import and robots_import.parsed_rules:
        rows = db.execute(select(LogEvent.normalized_path, LogEvent.crawler_name).where(*bot_clauses)).all()
        for path, crawler_name in rows:
            if path_is_disallowed(robots_import.parsed_rules, path, crawler_name or "*"):
                robots_blocked += 1

    weighted_total = (
        weights.get("tracking_parameter", 1.0) * tracking
        + weights.get("faceted_navigation", 1.0) * faceted
        + weights.get("pagination", 0.5) * pagination
        + weights.get("internal_search", 1.0) * internal_search
        + weights.get("session_id", 1.0) * session
        + weights.get("repeated_redirect", 1.0) * repeated_redirect
        + weights.get("repeated_error", 1.0) * repeated_error
        + weights.get("duplicate_variant", 1.0) * duplicate_variant
        + weights.get("robots_blocked", 1.0) * robots_blocked
    )
    pct = min(100.0, round(100 * weighted_total / total_bot, 1)) if total_bot else 0.0

    return WasteBreakdown(
        tracking=tracking, faceted_navigation=faceted, pagination=pagination,
        internal_search=internal_search, session_id=session, repeated_redirect=repeated_redirect,
        repeated_error=repeated_error, duplicate_variant=duplicate_variant, robots_blocked=robots_blocked,
        total_bot_requests=total_bot, weighted_total=round(weighted_total, 1), estimated_waste_percentage=pct,
    )


def estimate_project_waste_percentage(db: Session, project_id: uuid.UUID, filters: LogEventFilters) -> float:
    return compute_waste_breakdown(db, project_id, filters).estimated_waste_percentage
