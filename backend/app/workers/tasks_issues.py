import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from app.database import SessionLocal
from app.models.analysis import DetectedIssue
from app.services.issue_engine import run_all_rules

logger = logging.getLogger(__name__)


def detect_issues_for_project(project_id: str) -> dict:
    db = SessionLocal()
    try:
        pid = uuid.UUID(project_id)
        findings = run_all_rules(db, pid)
        now = datetime.now(UTC)

        for finding in findings:
            existing = db.execute(
                select(DetectedIssue).where(
                    DetectedIssue.project_id == pid,
                    DetectedIssue.issue_type == finding["issue_type"],
                    DetectedIssue.status.in_(["open", "investigating"]),
                )
            ).scalar_one_or_none()
            if existing:
                existing.last_detected_at = now
                existing.description = finding["description"]
                existing.supporting_evidence = finding["supporting_evidence"]
                existing.affected_url_count = finding["affected_url_count"]
                existing.estimated_requests_affected = finding["estimated_requests_affected"]
            else:
                db.add(DetectedIssue(project_id=pid, **finding))
        db.commit()
        return {"status": "completed", "issues_found": len(findings)}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Issue detection failed for project %s", project_id)
        return {"status": "failed", "reason": str(exc)}
    finally:
        db.close()
