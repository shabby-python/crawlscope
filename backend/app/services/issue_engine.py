"""Rule-based issue detection engine.

Each `rule_*` function is independent, queries the database itself, and
returns zero or more issue dicts shaped like `DetectedIssue` columns. Rules
are intentionally kept out of API/router code (per the "keep issue rules
configurable, separate from UI code" requirement) and out of the background task
that calls them — `run_all_rules` is the only thing that needs to know the
full rule list, so adding a rule means adding one function plus one entry in
`RULES` and touches nothing else.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.events import BotVerification, LogEvent
from app.models.sitemap_robots import SitemapUrl
from app.services.anomaly_detection import detect_anomaly
from app.services.crawl_waste import compute_waste_breakdown
from app.services.query_filters import LogEventFilters

DEFAULT_LOOKBACK_DAYS = 35


def _daily_series(db: Session, project_id: uuid.UUID, extra_clause=None) -> list[tuple]:
    day = func.date_trunc("day", LogEvent.timestamp_utc).label("day")
    clauses = [LogEvent.project_id == project_id, LogEvent.claimed_bot.is_(True)]
    if extra_clause is not None:
        clauses.append(extra_clause)
    rows = db.execute(select(day, func.count()).where(*clauses).group_by(day).order_by(day)).all()
    return [(d.date(), float(c)) for d, c in rows]


def rule_search_crawler_activity_dropped(db: Session, project_id: uuid.UUID) -> list[dict]:
    series = _daily_series(db, project_id, LogEvent.crawler_category == "search_engine")
    anomaly = detect_anomaly("search_crawler_daily_requests", series)
    if not anomaly or anomaly.difference >= 0:
        return []
    return [{
        "issue_type": "search_crawler_activity_dropped",
        "severity": "high",
        "confidence": "medium",
        "title": "Search engine crawler activity dropped sharply",
        "description": (
            f"Search-engine bot requests on {anomaly.date} were {anomaly.observed_value:.0f}, "
            f"versus an expected range of {anomaly.expected_low:.0f}-{anomaly.expected_high:.0f} "
            f"based on the prior {DEFAULT_LOOKBACK_DAYS} days."
        ),
        "why_it_matters": "A sudden drop in search crawler visits often precedes or reflects a drop in indexing/ranking.",
        "recommended_action": "Check for robots.txt changes, server errors, DNS issues, or a manual/algorithmic action.",
        "supporting_evidence": {"formula": anomaly.formula, "date": str(anomaly.date)},
        "affected_url_count": 0,
        "estimated_requests_affected": int(abs(anomaly.difference)),
    }]


def rule_increase_in_5xx(db: Session, project_id: uuid.UUID) -> list[dict]:
    series = _daily_series(db, project_id, LogEvent.status_code >= 500)
    anomaly = detect_anomaly("bot_5xx_daily_requests", series)
    if not anomaly or anomaly.difference <= 0:
        return []
    return [{
        "issue_type": "increase_in_5xx_responses",
        "severity": "critical",
        "confidence": "high",
        "title": "Spike in server errors (5xx) served to crawlers",
        "description": (
            f"Crawlers received {anomaly.observed_value:.0f} 5xx responses on {anomaly.date}, "
            f"above the expected {anomaly.expected_low:.0f}-{anomaly.expected_high:.0f} range."
        ),
        "why_it_matters": "5xx errors served to crawlers waste crawl budget and can cause pages to be de-indexed.",
        "recommended_action": "Check application/server logs and recent deploys around this date.",
        "supporting_evidence": {"formula": anomaly.formula, "date": str(anomaly.date)},
        "affected_url_count": 0,
        "estimated_requests_affected": int(anomaly.difference),
    }]


def rule_response_time_increased(db: Session, project_id: uuid.UUID) -> list[dict]:
    day = func.date_trunc("day", LogEvent.timestamp_utc).label("day")
    rows = db.execute(
        select(day, func.avg(LogEvent.response_time_ms))
        .where(LogEvent.project_id == project_id, LogEvent.claimed_bot.is_(True), LogEvent.response_time_ms.is_not(None))
        .group_by(day).order_by(day)
    ).all()
    series = [(d.date(), float(v)) for d, v in rows if v is not None]
    anomaly = detect_anomaly("avg_response_time_ms", series)
    if not anomaly or anomaly.difference <= 0:
        return []
    return [{
        "issue_type": "response_time_increased",
        "severity": "medium",
        "confidence": "medium",
        "title": "Average response time to crawlers increased",
        "description": (
            f"Average response time on {anomaly.date} was {anomaly.observed_value:.0f}ms, "
            f"above the expected {anomaly.expected_low:.0f}-{anomaly.expected_high:.0f}ms range."
        ),
        "why_it_matters": "Slower responses reduce how many pages a crawler visits within its time budget.",
        "recommended_action": "Investigate server/database performance around this date.",
        "supporting_evidence": {"formula": anomaly.formula, "date": str(anomaly.date)},
        "affected_url_count": 0,
        "estimated_requests_affected": 0,
    }]


def rule_verified_bot_percentage_declined(db: Session, project_id: uuid.UUID) -> list[dict]:
    day = func.date_trunc("day", LogEvent.timestamp_utc).label("day")
    rows = db.execute(
        select(
            day,
            func.count().filter(LogEvent.bot_verification_status == "verified"),
            func.count().filter(LogEvent.claimed_bot.is_(True)),
        ).where(LogEvent.project_id == project_id).group_by(day).order_by(day)
    ).all()
    series = [(d.date(), 100 * verified / total) for d, verified, total in rows if total]
    anomaly = detect_anomaly("verified_bot_percentage", series)
    if not anomaly or anomaly.difference >= 0:
        return []
    return [{
        "issue_type": "verified_bot_percentage_declined",
        "severity": "medium",
        "confidence": "medium",
        "title": "Share of verified bot traffic declined",
        "description": (
            f"Verified-bot share on {anomaly.date} was {anomaly.observed_value:.1f}%, "
            f"down from an expected {anomaly.expected_low:.1f}-{anomaly.expected_high:.1f}%."
        ),
        "why_it_matters": "A falling verified-bot share can mean more spoofed crawler traffic, or that verification itself is failing.",
        "recommended_action": "Review the Bot Verification report for spikes in 'failed' or 'lookup_error' results.",
        "supporting_evidence": {"formula": anomaly.formula, "date": str(anomaly.date)},
        "affected_url_count": 0,
        "estimated_requests_affected": 0,
    }]


def rule_fake_googlebot_traffic(db: Session, project_id: uuid.UUID) -> list[dict]:
    rows = db.execute(
        select(BotVerification.client_ip, func.count())
        .where(
            BotVerification.project_id == project_id,
            BotVerification.claimed_crawler_name.ilike("Googlebot%"),
            BotVerification.status == "failed",
        )
        .group_by(BotVerification.client_ip)
    ).all()
    if not rows:
        return []
    total_requests = sum(c for _, c in rows)
    return [{
        "issue_type": "fake_googlebot_traffic",
        "severity": "high",
        "confidence": "high",
        "title": f"Fake Googlebot traffic detected from {len(rows)} IP address(es)",
        "description": (
            f"{len(rows)} IP address(es) sent requests claiming to be Googlebot but failed "
            f"forward-confirmed reverse DNS verification."
        ),
        "why_it_matters": "Spoofed Googlebot traffic pollutes crawl analytics and may indicate scraping or attack activity.",
        "recommended_action": "Consider rate-limiting or blocking these IPs; they are not Google.",
        "supporting_evidence": {"spoofed_ips": [ip for ip, _ in rows[:20]]},
        "affected_url_count": 0,
        "estimated_requests_affected": total_requests,
    }]


def rule_sitemap_urls_never_crawled(db: Session, project_id: uuid.UUID) -> list[dict]:
    count = db.execute(
        select(func.count()).select_from(SitemapUrl).where(
            SitemapUrl.project_id == project_id, SitemapUrl.last_crawled_at.is_(None)
        )
    ).scalar_one()
    if count == 0:
        return []
    total = db.execute(select(func.count()).select_from(SitemapUrl).where(SitemapUrl.project_id == project_id)).scalar_one()
    return [{
        "issue_type": "sitemap_urls_never_crawled",
        "severity": "medium" if count / max(total, 1) < 0.2 else "high",
        "confidence": "high",
        "title": f"{count} sitemap URL(s) have never been crawled",
        "description": f"{count} of {total} sitemap URLs have no recorded crawler visit in the uploaded logs.",
        "why_it_matters": "URLs search engines never crawl are unlikely to be indexed.",
        "recommended_action": "Check internal linking and sitemap freshness for these URLs.",
        "supporting_evidence": {"never_crawled_count": count, "total_sitemap_urls": total},
        "affected_url_count": count,
        "estimated_requests_affected": 0,
    }]


def rule_sitemap_urls_return_errors(db: Session, project_id: uuid.UUID) -> list[dict]:
    rows = db.execute(
        select(func.count()).select_from(SitemapUrl).where(
            SitemapUrl.project_id == project_id, SitemapUrl.last_status_code >= 400
        )
    ).scalar_one()
    if rows == 0:
        return []
    return [{
        "issue_type": "sitemap_urls_return_errors",
        "severity": "high",
        "confidence": "high",
        "title": f"{rows} sitemap URL(s) last returned an error status",
        "description": f"{rows} URLs listed in the sitemap most recently returned a 4xx/5xx status to a crawler.",
        "why_it_matters": "Submitting broken URLs in a sitemap wastes crawl budget and signals poor site hygiene.",
        "recommended_action": "Fix or remove these URLs from the sitemap.",
        "supporting_evidence": {"error_url_count": rows},
        "affected_url_count": rows,
        "estimated_requests_affected": 0,
    }]


def rule_repeated_redirects_and_errors(db: Session, project_id: uuid.UUID) -> list[dict]:
    breakdown = compute_waste_breakdown(db, project_id, LogEventFilters(project_id=project_id))
    issues = []
    if breakdown.repeated_redirect > 20:
        issues.append({
            "issue_type": "bots_repeatedly_crawl_redirects",
            "severity": "medium",
            "confidence": "high",
            "title": "Bots are repeatedly crawling redirected URLs",
            "description": f"{breakdown.repeated_redirect} bot requests hit URLs that redirect, more than once each.",
            "why_it_matters": "Redirect chains waste crawl budget that could go to canonical, indexable pages.",
            "recommended_action": "Update internal links to point directly at the redirect target.",
            "supporting_evidence": {"repeated_redirect_requests": breakdown.repeated_redirect},
            "affected_url_count": 0,
            "estimated_requests_affected": breakdown.repeated_redirect,
        })
    if breakdown.repeated_error > 20:
        issues.append({
            "issue_type": "bots_repeatedly_crawl_404s",
            "severity": "medium",
            "confidence": "high",
            "title": "Bots are repeatedly crawling error URLs",
            "description": f"{breakdown.repeated_error} bot requests hit URLs returning 4xx/5xx, more than once each.",
            "why_it_matters": "Repeated crawling of broken URLs wastes crawl budget.",
            "recommended_action": "Fix, redirect, or remove internal links to these URLs.",
            "supporting_evidence": {"repeated_error_requests": breakdown.repeated_error},
            "affected_url_count": 0,
            "estimated_requests_affected": breakdown.repeated_error,
        })
    return issues


def rule_high_crawl_volume_on_parameters(db: Session, project_id: uuid.UUID) -> list[dict]:
    breakdown = compute_waste_breakdown(db, project_id, LogEventFilters(project_id=project_id))
    if breakdown.total_bot_requests == 0:
        return []
    param_waste = breakdown.faceted_navigation + breakdown.pagination + breakdown.internal_search + breakdown.session_id
    pct = 100 * param_waste / breakdown.total_bot_requests
    if pct < 25:
        return []
    return [{
        "issue_type": "high_crawl_volume_on_parameter_urls",
        "severity": "medium",
        "confidence": "medium",
        "title": f"{pct:.0f}% of crawl activity is on parameterized URLs",
        "description": f"{param_waste} of {breakdown.total_bot_requests} bot requests hit faceted/pagination/search/session-parameter URLs.",
        "why_it_matters": "Parameter-driven URLs often duplicate canonical content and dilute crawl budget.",
        "recommended_action": "Consider robots.txt rules or canonical tags for these parameter patterns.",
        "supporting_evidence": {"parameter_requests": param_waste, "total_bot_requests": breakdown.total_bot_requests, "percentage": round(pct, 1)},
        "affected_url_count": 0,
        "estimated_requests_affected": param_waste,
    }]


RULES = [
    rule_search_crawler_activity_dropped,
    rule_increase_in_5xx,
    rule_response_time_increased,
    rule_verified_bot_percentage_declined,
    rule_fake_googlebot_traffic,
    rule_sitemap_urls_never_crawled,
    rule_sitemap_urls_return_errors,
    rule_repeated_redirects_and_errors,
    rule_high_crawl_volume_on_parameters,
]


def run_all_rules(db: Session, project_id: uuid.UUID) -> list[dict]:
    now = datetime.now(UTC)
    results = []
    for rule in RULES:
        for issue in rule(db, project_id):
            issue["first_detected_at"] = now
            issue["last_detected_at"] = now
            results.append(issue)
    return results
