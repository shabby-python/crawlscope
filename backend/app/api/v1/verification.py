import uuid

from fastapi import APIRouter, BackgroundTasks
from sqlalchemy import func, select

from app.deps import CurrentUser, DbSession, require_project_access
from app.models.events import BotVerification

router = APIRouter(prefix="/projects/{project_id}/verification", tags=["verification"])


@router.get("/summary")
def verification_summary(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    require_project_access(db, user, project_id)
    rows = db.execute(
        select(BotVerification.status, func.count())
        .where(BotVerification.project_id == project_id)
        .group_by(BotVerification.status)
    ).all()
    return {status: count for status, count in rows}


@router.get("")
def list_verifications(project_id: uuid.UUID, user: CurrentUser, db: DbSession, status: str | None = None, limit: int = 200) -> list[dict]:
    require_project_access(db, user, project_id)
    clauses = [BotVerification.project_id == project_id]
    if status:
        clauses.append(BotVerification.status == status)
    rows = db.execute(
        select(BotVerification).where(*clauses).order_by(BotVerification.checked_at.desc()).limit(limit)
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "client_ip": r.client_ip,
            "claimed_crawler_name": r.claimed_crawler_name,
            "status": r.status,
            "reverse_dns_hostname": r.reverse_dns_hostname,
            "forward_dns_confirmed": r.forward_dns_confirmed,
            "checked_at": r.checked_at.isoformat() if r.checked_at else None,
            "error_detail": r.error_detail,
        }
        for r in rows
    ]


@router.post("/run", status_code=202)
def trigger_verification(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession, background_tasks: BackgroundTasks
) -> dict:
    require_project_access(db, user, project_id)
    from app.workers.tasks_verification import verify_pending_for_project

    background_tasks.add_task(verify_pending_for_project, str(project_id))
    return {"status": "scheduled"}
