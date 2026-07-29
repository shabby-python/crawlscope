import uuid

from fastapi import APIRouter, BackgroundTasks, File
from fastapi import UploadFile as FastAPIUploadFile
from sqlalchemy import select

from app.deps import CurrentUser, DbSession, require_project_access
from app.exceptions import AppError, NotFoundError
from app.models.sitemap_robots import SitemapImport
from app.services.sitemap_service import comparison_report, import_sitemap

router = APIRouter(prefix="/projects/{project_id}/sitemaps", tags=["sitemaps"])


@router.post("/upload", status_code=201)
async def upload_sitemap(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession, file: FastAPIUploadFile = File(...)  # noqa: B008
) -> dict:
    require_project_access(db, user, project_id)
    content = (await file.read()).decode("utf-8", errors="replace")
    sitemap_import = import_sitemap(db, project_id, None, "upload", content)
    return {"id": str(sitemap_import.id), "status": sitemap_import.status, "total_urls": sitemap_import.total_urls, "errors": sitemap_import.errors}


@router.post("/fetch", status_code=202)
def fetch_sitemap(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession, background_tasks: BackgroundTasks, url: str
) -> dict:
    require_project_access(db, user, project_id)
    if not url.startswith(("http://", "https://")):
        raise AppError("INVALID_URL", "Sitemap URL must start with http:// or https://", 422)
    from app.workers.tasks_sitemap import import_from_url

    background_tasks.add_task(import_from_url, str(project_id), url)
    return {"status": "import_scheduled"}


@router.get("")
def list_sitemap_imports(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[dict]:
    require_project_access(db, user, project_id)
    rows = db.execute(
        select(SitemapImport).where(SitemapImport.project_id == project_id).order_by(SitemapImport.created_at.desc())
    ).scalars().all()
    return [
        {
            "id": str(r.id), "source_url": r.source_url, "source_type": r.source_type,
            "is_index": r.is_index, "status": r.status, "total_urls": r.total_urls,
            "errors": r.errors, "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/{sitemap_import_id}/recheck", status_code=202)
def recheck_sitemap(
    project_id: uuid.UUID, sitemap_import_id: uuid.UUID, user: CurrentUser, db: DbSession,
    background_tasks: BackgroundTasks,
) -> dict:
    require_project_access(db, user, project_id)
    existing = db.get(SitemapImport, sitemap_import_id)
    if existing is None or existing.project_id != project_id:
        raise NotFoundError("SitemapImport")
    if not existing.source_url:
        raise AppError("INVALID_REQUEST", "Only URL-based sitemap imports can be rechecked.", 422)
    from app.workers.tasks_sitemap import import_from_url

    background_tasks.add_task(import_from_url, str(project_id), existing.source_url)
    return {"status": "recheck_scheduled"}


@router.get("/comparison")
def get_sitemap_comparison(project_id: uuid.UUID, user: CurrentUser, db: DbSession, stale_days: int = 30) -> dict:
    require_project_access(db, user, project_id)
    return comparison_report(db, project_id, stale_days)
