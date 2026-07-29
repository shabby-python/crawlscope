import logging
import uuid
from datetime import UTC, datetime, timedelta

from app.config import get_settings
from app.database import SessionLocal
from app.models.analysis import Export
from app.models.core import ProjectSettings
from app.models.events import BotVerification
from app.services.crawl_waste import compute_waste_breakdown
from app.services.export_service import flatten_for_csv, rows_to_csv
from app.services.query_filters import LogEventFilters
from app.services.reports import (
    crawler_report,
    directory_report,
    query_parameter_report,
    response_time_report,
    status_code_report,
    url_report,
)
from app.services.sitemap_service import comparison_report
from app.services.storage import get_storage

logger = logging.getLogger(__name__)
settings = get_settings()


def _log_events_rows(db, project_id: uuid.UUID, filters: LogEventFilters) -> list[dict]:
    from sqlalchemy import select

    from app.models.events import LogEvent

    clauses = filters.to_clauses()
    rows = db.execute(select(LogEvent).where(*clauses).limit(500_000)).scalars().all()
    return [
        {
            "timestamp_utc": r.timestamp_utc.isoformat() if r.timestamp_utc else None,
            "client_ip": r.client_ip, "crawler_name": r.crawler_name, "crawler_category": r.crawler_category,
            "bot_verification_status": r.bot_verification_status, "http_method": r.http_method,
            "normalized_url": r.normalized_url, "status_code": r.status_code,
            "response_bytes": r.response_bytes, "response_time_ms": r.response_time_ms,
            "referrer": r.referrer, "user_agent": r.user_agent,
        }
        for r in rows
    ]


def _verification_failures_rows(db, project_id: uuid.UUID) -> list[dict]:
    from sqlalchemy import select

    rows = db.execute(
        select(BotVerification).where(BotVerification.project_id == project_id, BotVerification.status == "failed")
    ).scalars().all()
    return [
        {
            "client_ip": r.client_ip, "claimed_crawler_name": r.claimed_crawler_name,
            "reverse_dns_hostname": r.reverse_dns_hostname, "forward_dns_confirmed": r.forward_dns_confirmed,
            "checked_at": r.checked_at.isoformat() if r.checked_at else None, "error_detail": r.error_detail,
        }
        for r in rows
    ]


def _detected_issues_rows(db, project_id: uuid.UUID) -> list[dict]:
    from sqlalchemy import select

    from app.models.analysis import DetectedIssue

    rows = db.execute(select(DetectedIssue).where(DetectedIssue.project_id == project_id)).scalars().all()
    return [
        {
            "issue_type": r.issue_type, "severity": r.severity, "title": r.title, "status": r.status,
            "affected_url_count": r.affected_url_count, "estimated_requests_affected": r.estimated_requests_affected,
            "first_detected_at": r.first_detected_at.isoformat() if r.first_detected_at else None,
            "last_detected_at": r.last_detected_at.isoformat() if r.last_detected_at else None,
        }
        for r in rows
    ]


EXPORT_GENERATORS = {
    "log_events": lambda db, pid, f: (_log_events_rows(db, pid, f), None),
    "url_report": lambda db, pid, f: (url_report(db, pid, f, limit=100_000), None),
    "directory_report": lambda db, pid, f: (directory_report(db, pid, f, limit=10_000), None),
    "crawler_report": lambda db, pid, f: (crawler_report(db, pid, f), None),
    "status_code_issues": lambda db, pid, f: (status_code_report(db, pid, f), None),
    "query_parameter_report": lambda db, pid, f: (query_parameter_report(db, pid, f), None),
    "slow_urls": lambda db, pid, f: (response_time_report(db, pid, f, limit=1000)["slowest_urls"], None),
    "crawl_waste_findings": lambda db, pid, f: ([compute_waste_breakdown(db, pid, f).__dict__], None),
    "verification_failures": lambda db, pid, f: (_verification_failures_rows(db, pid), None),
    "sitemap_comparison": lambda db, pid, f: (comparison_report(db, pid)["never_crawled"], None),
    "detected_issues": lambda db, pid, f: (_detected_issues_rows(db, pid), None),
}


def generate_export(export_id: str) -> dict:
    db = SessionLocal()
    try:
        export = db.get(Export, uuid.UUID(export_id))
        if export is None:
            return {"status": "error", "reason": "export not found"}

        export.status = "processing"
        db.commit()

        generator = EXPORT_GENERATORS.get(export.export_type)
        if generator is None:
            export.status = "failed"
            export.error_message = f"Unknown export_type: {export.export_type}"
            db.commit()
            return {"status": "failed"}

        filters_dict = dict(export.filters or {})
        filters_dict.pop("project_id", None)
        filters = LogEventFilters(project_id=export.project_id, **filters_dict)

        rows, _ = generator(db, export.project_id, filters)
        flat_rows = flatten_for_csv(rows)
        fieldnames = list(flat_rows[0].keys()) if flat_rows else ["no_data"]
        csv_text = rows_to_csv(flat_rows, fieldnames)

        storage = get_storage()
        storage_key = f"{export.project_id}/exports/{export.id}.csv"
        import io

        storage.save_stream(storage_key, io.BytesIO(csv_text.encode("utf-8")))

        project_settings = db.query(ProjectSettings).filter(ProjectSettings.project_id == export.project_id).one_or_none()
        retention_days = project_settings.export_retention_days if project_settings else settings.EXPORT_RETENTION_DAYS

        export.status = "completed"
        export.storage_key = storage_key
        export.row_count = len(rows)
        export.expires_at = datetime.now(UTC) + timedelta(days=retention_days)
        db.commit()
        return {"status": "completed", "row_count": len(rows)}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Export generation failed for %s", export_id)
        export = db.get(Export, uuid.UUID(export_id))
        if export:
            export.status = "failed"
            export.error_message = str(exc)
            db.commit()
        return {"status": "failed", "reason": str(exc)}
    finally:
        db.close()
