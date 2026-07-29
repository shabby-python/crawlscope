"""AI/SEO insight report: groups crawler activity by bot category and turns
it into a narrative summary (per-bot tables, key AI-bot pages, crawl
anomalies, broken URLs, allow/monitor/block recommendations) instead of raw
counters. Consumed by the /insights API and the frontend Insights page.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.events import LogEvent
from app.services.query_filters import LogEventFilters

CATEGORY_LABELS = {
    "ai_crawler": "AI / LLM bots",
    "search_engine": "Search engine bots",
    "social_preview": "Social preview bots",
    "seo_crawler": "SEO tool crawlers",
    "monitoring_bot": "Monitoring bots",
    "unknown_bot": "Other / unidentified crawlers",
}

# Order categories should render in on the Insights page.
CATEGORY_ORDER = ["ai_crawler", "search_engine", "seo_crawler", "unknown_bot", "monitoring_bot", "social_preview"]

# Minimum request volume before a bot's concentration on a single URL is
# worth flagging — a bot with 3 requests all on one page is not a pattern.
UNUSUAL_PATTERN_MIN_REQUESTS = 20
UNUSUAL_PATTERN_MIN_CONCENTRATION = 50.0

HIGH_VOLUME_SEO_CRAWLER_THRESHOLD = 200
HIGH_VOLUME_UNKNOWN_BOT_THRESHOLD = 100


def _recommend(category: str | None, total_requests: int) -> tuple[str, str]:
    if category == "ai_crawler":
        return "monitor", "AI/LLM crawlers feed answers in ChatGPT, Perplexity, and similar tools — keep allowed and monitor volume."
    if category == "search_engine":
        return "keep_allowed", "Core organic search engine — keep allowed."
    if category == "social_preview":
        return "keep_allowed", "Generates link previews on social platforms — keep allowed."
    if category == "monitoring_bot":
        return "keep_allowed", "Uptime/monitoring bot — keep allowed."
    if category == "seo_crawler":
        if total_requests > HIGH_VOLUME_SEO_CRAWLER_THRESHOLD:
            return "consider_blocking", "High-volume third-party SEO crawler — consider blocking if this isn't your own tooling."
        return "monitor", "Moderate SEO-tool crawler activity — monitor."
    if total_requests > HIGH_VOLUME_UNKNOWN_BOT_THRESHOLD:
        return "block", "High-volume unidentified scraping pattern — strongly consider blocking."
    return "monitor", "Low-volume unidentified bot — monitor."


def bot_activity_report(db: Session, project_id: uuid.UUID, filters: LogEventFilters) -> list[dict]:
    clauses = [*filters.to_clauses(), LogEvent.claimed_bot.is_(True), LogEvent.crawler_name.is_not(None)]

    rows = db.execute(
        select(
            LogEvent.crawler_name,
            LogEvent.crawler_family,
            LogEvent.crawler_category,
            func.count().label("total_requests"),
            func.min(LogEvent.timestamp_utc).label("first_seen"),
            func.max(LogEvent.timestamp_utc).label("last_seen"),
            func.count().filter(LogEvent.bot_verification_status == "verified").label("verified_count"),
        )
        .where(*clauses)
        .group_by(LogEvent.crawler_name, LogEvent.crawler_family, LogEvent.crawler_category)
        .order_by(func.count().desc())
    ).all()
    if not rows:
        return []
    names = [r.crawler_name for r in rows]

    status_rows = db.execute(
        select(LogEvent.crawler_name, LogEvent.status_code, func.count())
        .where(*clauses, LogEvent.crawler_name.in_(names), LogEvent.status_code.is_not(None))
        .group_by(LogEvent.crawler_name, LogEvent.status_code)
    ).all()
    status_by_name: dict[str, list[tuple[int, int]]] = {}
    for name, code, count in status_rows:
        status_by_name.setdefault(name, []).append((code, count))

    path_rows = db.execute(
        select(LogEvent.crawler_name, LogEvent.normalized_url, func.count().label("n"))
        .where(*clauses, LogEvent.crawler_name.in_(names))
        .group_by(LogEvent.crawler_name, LogEvent.normalized_url)
    ).all()
    paths_by_name: dict[str, list[tuple[str, int]]] = {}
    for name, path, n in path_rows:
        paths_by_name.setdefault(name, []).append((path, n))

    results = []
    for r in rows:
        statuses = sorted(status_by_name.get(r.crawler_name, []), key=lambda x: -x[1])
        paths = sorted(paths_by_name.get(r.crawler_name, []), key=lambda x: -x[1])
        top_path_requests = paths[0][1] if paths else 0
        concentration = round(100 * top_path_requests / r.total_requests, 1) if r.total_requests else 0.0
        recommendation, reason = _recommend(r.crawler_category, r.total_requests)

        results.append({
            "name": r.crawler_name,
            "family": r.crawler_family,
            "category": r.crawler_category,
            "total_requests": r.total_requests,
            "first_seen": r.first_seen.isoformat() if r.first_seen else None,
            "last_seen": r.last_seen.isoformat() if r.last_seen else None,
            "verified_count": r.verified_count,
            "verified_percentage": round(100 * r.verified_count / r.total_requests, 1) if r.total_requests else 0.0,
            "status_summary": ", ".join(f"{count}×{code}" for code, count in statuses[:6]),
            "top_paths": [{"path": p, "requests": n} for p, n in paths[:7]],
            "top_path_concentration_percentage": concentration,
            "recommendation": recommendation,
            "recommendation_reason": reason,
        })
    return results


def key_pages_for_category(db: Session, project_id: uuid.UUID, filters: LogEventFilters, category: str, limit: int = 15) -> list[dict]:
    clauses = [*filters.to_clauses(), LogEvent.claimed_bot.is_(True), LogEvent.crawler_category == category]
    rows = db.execute(
        select(LogEvent.normalized_url, func.count().label("n"))
        .where(*clauses)
        .group_by(LogEvent.normalized_url)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()
    if not rows:
        return []
    urls = [r.normalized_url for r in rows]

    status_rows = db.execute(
        select(LogEvent.normalized_url, LogEvent.status_code, func.count())
        .where(*clauses, LogEvent.normalized_url.in_(urls), LogEvent.status_code.is_not(None))
        .group_by(LogEvent.normalized_url, LogEvent.status_code)
    ).all()
    status_by_url: dict[str, list[tuple[int, int]]] = {}
    for url, code, n in status_rows:
        status_by_url.setdefault(url, []).append((code, n))

    return [
        {
            "path": r.normalized_url,
            "requests": r.n,
            "status_summary": ", ".join(
                f"{count}×{code}" for code, count in sorted(status_by_url.get(r.normalized_url, []), key=lambda x: -x[1])[:4]
            ),
        }
        for r in rows
    ]


def broken_urls_hit_by_bots(db: Session, project_id: uuid.UUID, filters: LogEventFilters, category: str | None = None, limit: int = 25) -> list[dict]:
    clauses = [*filters.to_clauses(), LogEvent.claimed_bot.is_(True), LogEvent.status_code == 404]
    if category:
        clauses.append(LogEvent.crawler_category == category)

    rows = db.execute(
        select(
            LogEvent.normalized_url,
            func.count().label("n"),
            func.array_agg(func.distinct(LogEvent.crawler_name)).label("bots"),
        )
        .where(*clauses)
        .group_by(LogEvent.normalized_url)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()
    return [{"path": r.normalized_url, "requests": r.n, "bots": [b for b in (r.bots or []) if b]} for r in rows]


def build_insights(db: Session, project_id: uuid.UUID, filters: LogEventFilters) -> dict:
    bots = bot_activity_report(db, project_id, filters)

    by_category: dict[str, list[dict]] = {}
    for b in bots:
        by_category.setdefault(b["category"] or "unknown_bot", []).append(b)

    categories = {
        cat: {
            "label": CATEGORY_LABELS.get(cat, cat),
            "total_requests": sum(b["total_requests"] for b in items),
            "bots": items,
        }
        for cat, items in by_category.items()
    }
    ordered_categories = {cat: categories[cat] for cat in CATEGORY_ORDER if cat in categories}
    for cat, data in categories.items():
        if cat not in ordered_categories:
            ordered_categories[cat] = data

    unusual_patterns = sorted(
        (
            {
                "bot": b["name"],
                "category": b["category"],
                "total_requests": b["total_requests"],
                "concentration_percentage": b["top_path_concentration_percentage"],
                "top_path": b["top_paths"][0]["path"] if b["top_paths"] else None,
                "message": (
                    f'{b["name"]} made {b["total_requests"]} requests with '
                    f'{b["top_path_concentration_percentage"]}% concentrated on a single URL. '
                    "Could be normal recrawling, but worth checking for crawl loops, "
                    "redirect/canonical conflicts, or a repeated refresh trigger."
                ),
            }
            for b in bots
            if b["total_requests"] >= UNUSUAL_PATTERN_MIN_REQUESTS
            and b["top_path_concentration_percentage"] >= UNUSUAL_PATTERN_MIN_CONCENTRATION
        ),
        key=lambda p: -p["total_requests"],
    )

    ai_active = "ai_crawler" in ordered_categories
    total_bot_requests = sum(c["total_requests"] for c in ordered_categories.values())
    ai_bot_requests = ordered_categories.get("ai_crawler", {}).get("total_requests", 0)

    return {
        "ai_bots_active": ai_active,
        "total_bot_requests": total_bot_requests,
        "ai_bot_requests": ai_bot_requests,
        "categories": ordered_categories,
        "key_pages_by_ai_bots": key_pages_for_category(db, project_id, filters, "ai_crawler") if ai_active else [],
        "unusual_patterns": unusual_patterns,
        "broken_urls_hit_by_ai_bots": broken_urls_hit_by_bots(db, project_id, filters, "ai_crawler") if ai_active else [],
        "broken_urls_hit_by_any_bot": broken_urls_hit_by_bots(db, project_id, filters),
    }
