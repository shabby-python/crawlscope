import contextlib
import logging
from datetime import UTC, datetime

from sqlalchemy import delete

from app.database import SessionLocal
from app.models.analysis import AuditLog, DetectedIssue, Export, SavedFilter
from app.models.events import BotVerification, LogEvent
from app.models.sitemap_robots import RobotsImport, SitemapImport
from app.models.uploads import ParsingJob, Upload, UploadFile
from app.services.storage import get_storage

logger = logging.getLogger(__name__)


def purge_project_data(project_id: str) -> dict:
    """Delete-project-data action: removes files, events, aggregations, sitemap/robots
    data, issues, exports, and saved filters for a project. Project row itself keeps
    is_deleted=True (already set by the API) so audit history is preserved.
    """
    storage = get_storage()
    with SessionLocal() as db:
        upload_files = db.execute(
            UploadFile.__table__.select().where(UploadFile.project_id == project_id)
        ).fetchall()
        for row in upload_files:
            try:
                storage.delete(row.storage_key)
            except Exception:  # noqa: BLE001
                logger.warning("Failed to delete storage key %s", row.storage_key)

        export_rows = db.execute(
            Export.__table__.select().where(Export.project_id == project_id)
        ).fetchall()
        for row in export_rows:
            if row.storage_key:
                with contextlib.suppress(Exception):
                    storage.delete(row.storage_key)

        db.execute(delete(LogEvent).where(LogEvent.project_id == project_id))
        db.execute(delete(BotVerification).where(BotVerification.project_id == project_id))
        db.execute(
            delete(ParsingJob).where(ParsingJob.project_id == project_id)
        )
        db.execute(delete(UploadFile).where(UploadFile.project_id == project_id))
        db.execute(delete(Upload).where(Upload.project_id == project_id))
        db.execute(delete(SitemapImport).where(SitemapImport.project_id == project_id))
        db.execute(delete(RobotsImport).where(RobotsImport.project_id == project_id))
        db.execute(delete(DetectedIssue).where(DetectedIssue.project_id == project_id))
        db.execute(delete(SavedFilter).where(SavedFilter.project_id == project_id))
        db.execute(delete(Export).where(Export.project_id == project_id))
        db.add(
            AuditLog(
                organization_id=None,
                project_id=project_id,
                user_id=None,
                action="project_data_purged",
                resource_type="project",
                resource_id=str(project_id),
                created_at=datetime.now(UTC),
            )
        )
        db.commit()
    return {"project_id": project_id, "status": "purged"}


def purge_expired_exports() -> dict:
    storage = get_storage()
    now = datetime.now(UTC)
    purged = 0
    with SessionLocal() as db:
        rows = db.execute(
            Export.__table__.select().where(Export.expires_at.is_not(None), Export.expires_at < now)
        ).fetchall()
        for row in rows:
            if row.storage_key:
                with contextlib.suppress(Exception):
                    storage.delete(row.storage_key)
            db.execute(delete(Export).where(Export.id == row.id))
            purged += 1
        db.commit()
    return {"purged": purged}
