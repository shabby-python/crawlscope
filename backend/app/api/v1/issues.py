import uuid

from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy import select

from app.deps import CurrentUser, DbSession, require_project_access
from app.exceptions import NotFoundError
from app.models.analysis import DetectedIssue

router = APIRouter(tags=["issues"])


class IssueUpdate(BaseModel):
    status: str | None = None  # open | investigating | resolved | ignored
    user_notes: str | None = None


def _serialize(i: DetectedIssue) -> dict:
    return {
        "id": str(i.id),
        "issue_type": i.issue_type,
        "severity": i.severity,
        "confidence": i.confidence,
        "title": i.title,
        "description": i.description,
        "why_it_matters": i.why_it_matters,
        "recommended_action": i.recommended_action,
        "supporting_evidence": i.supporting_evidence,
        "affected_url_count": i.affected_url_count,
        "estimated_requests_affected": i.estimated_requests_affected,
        "first_detected_at": i.first_detected_at.isoformat() if i.first_detected_at else None,
        "last_detected_at": i.last_detected_at.isoformat() if i.last_detected_at else None,
        "status": i.status,
        "user_notes": i.user_notes,
    }


@router.get("/projects/{project_id}/issues")
def list_issues(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession,
    status: str | None = None, severity: str | None = None,
) -> list[dict]:
    require_project_access(db, user, project_id)
    clauses = [DetectedIssue.project_id == project_id]
    if status:
        clauses.append(DetectedIssue.status == status)
    if severity:
        clauses.append(DetectedIssue.severity == severity)
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "informational": 4}
    rows = list(db.execute(select(DetectedIssue).where(*clauses)).scalars().all())
    rows.sort(key=lambda i: (severity_order.get(i.severity, 9), -i.last_detected_at.timestamp()))
    return [_serialize(i) for i in rows]


@router.patch("/issues/{issue_id}")
def update_issue(issue_id: uuid.UUID, payload: IssueUpdate, user: CurrentUser, db: DbSession) -> dict:
    issue = db.get(DetectedIssue, issue_id)
    if issue is None:
        raise NotFoundError("DetectedIssue")
    require_project_access(db, user, issue.project_id)
    if payload.status is not None:
        issue.status = payload.status
    if payload.user_notes is not None:
        issue.user_notes = payload.user_notes
    db.commit()
    db.refresh(issue)
    return _serialize(issue)


@router.post("/projects/{project_id}/issues/recompute", status_code=202)
def recompute_issues(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession, background_tasks: BackgroundTasks
) -> dict:
    require_project_access(db, user, project_id)
    from app.workers.tasks_issues import detect_issues_for_project

    background_tasks.add_task(detect_issues_for_project, str(project_id))
    return {"status": "scheduled"}
