import logging

from sqlalchemy import select

from app.database import SessionLocal
from app.models.core import Project

logger = logging.getLogger(__name__)


def recompute_all_projects() -> dict:
    """Periodic sweep (see app/scheduler.py): re-runs anomaly/issue detection
    for every active project, so issues surface even between uploads (e.g. a
    sitemap URL that has now gone unfetched for too long) rather than only
    right after a parse job.
    """
    from app.workers.tasks_issues import detect_issues_for_project

    db = SessionLocal()
    try:
        project_ids = db.execute(select(Project.id).where(Project.is_deleted.is_(False))).scalars().all()
        for pid in project_ids:
            detect_issues_for_project(str(pid))
        return {"status": "completed", "project_count": len(project_ids)}
    finally:
        db.close()
