import logging
import uuid

import httpx

from app.database import SessionLocal
from app.models.sitemap_robots import SitemapImport
from app.services.sitemap_service import fetch_url, import_sitemap

logger = logging.getLogger(__name__)


def import_from_url(project_id: str, url: str) -> dict:
    """Fetches and imports a sitemap by URL asynchronously (the fetch can be
    slow or fail against a remote server, so this never runs on the request
    thread). Poll GET /projects/{project_id}/sitemaps for the new row.
    """
    db = SessionLocal()
    try:
        try:
            content = fetch_url(url)
        except (httpx.HTTPError, ValueError) as exc:
            db.add(SitemapImport(
                project_id=uuid.UUID(project_id), source_url=url, source_type="url",
                status="failed", errors=[str(exc)],
            ))
            db.commit()
            return {"status": "failed", "reason": str(exc)}

        import_sitemap(db, uuid.UUID(project_id), url, "url", content)
        return {"status": "completed"}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Sitemap import failed for %s", url)
        return {"status": "failed", "reason": str(exc)}
    finally:
        db.close()
