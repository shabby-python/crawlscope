import uuid

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select

from app.deps import CurrentUser, DbSession, require_project_access
from app.exceptions import AppError, NotFoundError
from app.models.analysis import Export
from app.services.storage import get_storage

router = APIRouter(tags=["exports"])

VALID_EXPORT_TYPES = {
    "log_events", "url_report", "directory_report", "crawler_report",
    "status_code_issues", "query_parameter_report", "slow_urls",
    "crawl_waste_findings", "verification_failures", "sitemap_comparison", "detected_issues",
}


class ExportRequest(BaseModel):
    export_type: str
    filters: dict = {}


@router.post("/projects/{project_id}/exports", status_code=202)
def create_export(
    project_id: uuid.UUID, payload: ExportRequest, user: CurrentUser, db: DbSession, background_tasks: BackgroundTasks
) -> dict:
    require_project_access(db, user, project_id)
    if payload.export_type not in VALID_EXPORT_TYPES:
        raise AppError("INVALID_EXPORT_TYPE", f"Unknown export_type. Valid: {sorted(VALID_EXPORT_TYPES)}", 422)

    export = Export(project_id=project_id, requested_by_user_id=user.id, export_type=payload.export_type, filters=payload.filters, status="pending")
    db.add(export)
    db.commit()
    db.refresh(export)

    from app.workers.tasks_export import generate_export

    background_tasks.add_task(generate_export, str(export.id))
    return {"id": str(export.id), "status": export.status}


@router.get("/projects/{project_id}/exports")
def list_exports(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[dict]:
    require_project_access(db, user, project_id)
    rows = db.execute(select(Export).where(Export.project_id == project_id).order_by(Export.created_at.desc())).scalars().all()
    return [
        {
            "id": str(r.id), "export_type": r.export_type, "status": r.status,
            "row_count": r.row_count, "error_message": r.error_message,
            "created_at": r.created_at.isoformat(), "expires_at": r.expires_at.isoformat() if r.expires_at else None,
        }
        for r in rows
    ]


@router.get("/exports/{export_id}/download")
def download_export(export_id: uuid.UUID, user: CurrentUser, db: DbSession) -> StreamingResponse:
    export = db.get(Export, export_id)
    if export is None:
        raise NotFoundError("Export")
    require_project_access(db, user, export.project_id)
    if export.status != "completed" or not export.storage_key:
        raise AppError("EXPORT_NOT_READY", "This export is not ready for download yet.", 409)

    storage = get_storage()
    stream = storage.open_read(export.storage_key)
    return StreamingResponse(
        stream,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{export.export_type}_{export.id}.csv"'},
    )
