"""Sitemap fetching, parsing, and crawl-comparison.

XML parsing uses the standard library's `xml.etree.ElementTree`. It does not
resolve external entities (no network/file access from within the XML), but
is not hardened against internal entity-expansion ("billion laughs") —
mitigated here by a hard size cap on fetched/uploaded content
(`MAX_SITEMAP_BYTES`) rather than a DTD-aware parser, since sitemaps have no
legitimate use for DTDs at all. See docs/security-considerations.md.
"""

import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.core import Project
from app.models.events import LogEvent
from app.models.sitemap_robots import SitemapImport, SitemapUrl
from app.services.url_normalization import NormalizationSettings, normalize_url

MAX_SITEMAP_BYTES = 50 * 1024 * 1024
FETCH_TIMEOUT_SECONDS = 10.0
MAX_NESTED_DEPTH = 3


@dataclass
class SitemapParseResult:
    urls: list[str]
    nested_sitemaps: list[str]
    is_index: bool
    error: str | None = None


def fetch_url(url: str) -> str:
    with (
        httpx.Client(timeout=FETCH_TIMEOUT_SECONDS, follow_redirects=True) as client,
        client.stream("GET", url) as resp,
    ):
        resp.raise_for_status()
        chunks = []
        total = 0
        for chunk in resp.iter_bytes():
            total += len(chunk)
            if total > MAX_SITEMAP_BYTES:
                raise ValueError(f"Sitemap exceeds {MAX_SITEMAP_BYTES} byte safety limit")
            chunks.append(chunk)
        return b"".join(chunks).decode("utf-8", errors="replace")


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def parse_sitemap_xml(content: str) -> SitemapParseResult:
    try:
        root = ET.fromstring(content)  # noqa: S314 - no DTD/external entities in sitemap XML
    except ET.ParseError as exc:
        return SitemapParseResult([], [], False, error=f"Invalid XML: {exc}")

    root_tag = _local_tag(root.tag)
    urls: list[str] = []
    nested: list[str] = []

    if root_tag == "sitemapindex":
        for sitemap_el in root:
            if _local_tag(sitemap_el.tag) != "sitemap":
                continue
            loc = next((c.text for c in sitemap_el if _local_tag(c.tag) == "loc" and c.text), None)
            if loc:
                nested.append(loc.strip())
        return SitemapParseResult(urls, nested, is_index=True)

    if root_tag == "urlset":
        for url_el in root:
            if _local_tag(url_el.tag) != "url":
                continue
            loc = next((c.text for c in url_el if _local_tag(c.tag) == "loc" and c.text), None)
            if loc:
                urls.append(loc.strip())
        return SitemapParseResult(urls, nested, is_index=False)

    return SitemapParseResult([], [], False, error=f"Unrecognized root element: {root_tag}")


def import_sitemap(
    db: Session,
    project_id: uuid.UUID,
    source_url: str | None,
    source_type: str,
    raw_content: str,
) -> SitemapImport:
    project = db.get(Project, project_id)
    if project is None:
        raise ValueError(f"Project {project_id} not found")
    sitemap_import = SitemapImport(project_id=project_id, source_url=source_url, source_type=source_type)
    db.add(sitemap_import)
    db.flush()

    normalization = NormalizationSettings()  # sitemap URLs are compared using default normalization
    all_urls: set[str] = set()
    errors: list[str] = []
    to_process = [raw_content]
    depth = 0

    while to_process and depth < MAX_NESTED_DEPTH:
        next_round: list[str] = []
        for content in to_process:
            result = parse_sitemap_xml(content)
            if result.error:
                errors.append(result.error)
                continue
            all_urls.update(result.urls)
            sitemap_import.is_index = sitemap_import.is_index or result.is_index
            for nested_url in result.nested_sitemaps:
                try:
                    next_round.append(fetch_url(nested_url))
                except (httpx.HTTPError, ValueError) as exc:
                    errors.append(f"Could not fetch nested sitemap {nested_url}: {exc}")
        to_process = next_round
        depth += 1

    for raw_url in all_urls:
        normalized = normalize_url(raw_url, None, None, project.domain, project.preferred_protocol, normalization)
        db.add(
            SitemapUrl(
                sitemap_import_id=sitemap_import.id,
                project_id=project_id,
                raw_url=raw_url,
                normalized_url=normalized.normalized_url,
            )
        )

    sitemap_import.total_urls = len(all_urls)
    sitemap_import.errors = errors
    sitemap_import.status = "completed" if all_urls or not errors else "failed"
    db.commit()
    db.refresh(sitemap_import)

    refresh_crawl_stats(db, project_id)
    return sitemap_import


def comparison_report(db: Session, project_id: uuid.UUID, stale_days: int = 30) -> dict:
    from datetime import datetime, timedelta

    from app.models.events import LogEvent

    sitemap_urls = db.execute(select(SitemapUrl).where(SitemapUrl.project_id == project_id)).scalars().all()
    crawled = [su for su in sitemap_urls if su.crawl_count > 0]
    never_crawled = [su for su in sitemap_urls if su.crawl_count == 0]
    errored = [su for su in sitemap_urls if su.last_status_code and su.last_status_code >= 400]
    stale_cutoff = datetime.now(UTC) - timedelta(days=stale_days)
    not_crawled_recently = [su for su in crawled if su.last_crawled_at and su.last_crawled_at < stale_cutoff]

    sitemap_url_set = {su.normalized_url for su in sitemap_urls}
    crawled_not_in_sitemap = db.execute(
        select(LogEvent.normalized_url)
        .where(LogEvent.project_id == project_id, LogEvent.claimed_bot.is_(True))
        .group_by(LogEvent.normalized_url)
        .having(func.count() > 0)
    ).scalars().all()
    crawled_not_in_sitemap = [u for u in crawled_not_in_sitemap if u not in sitemap_url_set][:500]

    def _row(su: SitemapUrl) -> dict:
        return {
            "normalized_url": su.normalized_url,
            "raw_url": su.raw_url,
            "last_crawled_at": su.last_crawled_at.isoformat() if su.last_crawled_at else None,
            "crawl_count": su.crawl_count,
            "most_frequent_crawler": su.most_frequent_crawler,
            "last_status_code": su.last_status_code,
        }

    return {
        "total_sitemap_urls": len(sitemap_urls),
        "crawled_count": len(crawled),
        "never_crawled_count": len(never_crawled),
        "error_count": len(errored),
        "not_crawled_recently_count": len(not_crawled_recently),
        "never_crawled": [_row(su) for su in never_crawled],
        "returning_errors": [_row(su) for su in errored],
        "not_crawled_recently": [_row(su) for su in not_crawled_recently],
        "crawled_not_in_sitemap": crawled_not_in_sitemap,
    }


def refresh_crawl_stats(db: Session, project_id: uuid.UUID) -> None:
    """Populate last_crawled_at / crawl_count / most_frequent_crawler / last_status_code
    on every SitemapUrl for the project by joining against LogEvent. Called after
    a sitemap import and safe to re-run any time (e.g. after a new upload finishes).
    """
    sitemap_urls = db.execute(select(SitemapUrl).where(SitemapUrl.project_id == project_id)).scalars().all()
    if not sitemap_urls:
        return

    normalized_urls = [su.normalized_url for su in sitemap_urls]
    stats_rows = db.execute(
        select(
            LogEvent.normalized_url,
            func.max(LogEvent.timestamp_utc),
            func.count(),
        )
        .where(LogEvent.project_id == project_id, LogEvent.normalized_url.in_(normalized_urls), LogEvent.claimed_bot.is_(True))
        .group_by(LogEvent.normalized_url)
    ).all()
    stats = {url: (last_seen, count) for url, last_seen, count in stats_rows}

    for su in sitemap_urls:
        if su.normalized_url not in stats:
            continue
        last_seen, count = stats[su.normalized_url]
        su.last_crawled_at = last_seen
        su.crawl_count = count

        top_crawler = db.execute(
            select(LogEvent.crawler_name, func.count().label("n"))
            .where(LogEvent.project_id == project_id, LogEvent.normalized_url == su.normalized_url, LogEvent.claimed_bot.is_(True))
            .group_by(LogEvent.crawler_name)
            .order_by(func.count().desc())
            .limit(1)
        ).first()
        su.most_frequent_crawler = top_crawler[0] if top_crawler else None

        last_status = db.execute(
            select(LogEvent.status_code)
            .where(LogEvent.project_id == project_id, LogEvent.normalized_url == su.normalized_url, LogEvent.claimed_bot.is_(True))
            .order_by(LogEvent.timestamp_utc.desc())
            .limit(1)
        ).scalar_one_or_none()
        su.last_status_code = last_status

    db.commit()
