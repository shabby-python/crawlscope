import uuid

from fastapi import APIRouter, File
from fastapi import UploadFile as FastAPIUploadFile
from sqlalchemy import select

from app.deps import CurrentUser, DbSession, require_project_access
from app.exceptions import AppError
from app.models.sitemap_robots import RobotsImport
from app.services.robots_service import parse_robots_txt, path_is_disallowed
from app.services.sitemap_service import fetch_url

router = APIRouter(prefix="/projects/{project_id}/robots", tags=["robots"])


def _save(db, project_id: uuid.UUID, source_url: str | None, source_type: str, content: str) -> RobotsImport:
    parsed = parse_robots_txt(content)
    robots_import = RobotsImport(
        project_id=project_id, source_url=source_url, source_type=source_type,
        raw_content=content, parsed_rules=parsed,
    )
    db.add(robots_import)
    db.commit()
    db.refresh(robots_import)
    return robots_import


@router.post("/upload", status_code=201)
async def upload_robots(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession, file: FastAPIUploadFile = File(...)  # noqa: B008
) -> dict:
    require_project_access(db, user, project_id)
    content = (await file.read()).decode("utf-8", errors="replace")
    r = _save(db, project_id, None, "upload", content)
    return {"id": str(r.id), "parsed_rules": r.parsed_rules}


@router.post("/fetch", status_code=201)
def fetch_robots(project_id: uuid.UUID, user: CurrentUser, db: DbSession, url: str) -> dict:
    require_project_access(db, user, project_id)
    if not url.startswith(("http://", "https://")):
        raise AppError("INVALID_URL", "robots.txt URL must start with http:// or https://", 422)
    try:
        content = fetch_url(url)
    except Exception as exc:  # noqa: BLE001
        raise AppError("FETCH_FAILED", f"Could not fetch robots.txt: {exc}", 502) from exc
    r = _save(db, project_id, url, "url", content)
    return {"id": str(r.id), "parsed_rules": r.parsed_rules}


@router.get("")
def list_robots_imports(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[dict]:
    require_project_access(db, user, project_id)
    rows = db.execute(
        select(RobotsImport).where(RobotsImport.project_id == project_id).order_by(RobotsImport.created_at.desc())
    ).scalars().all()
    return [
        {"id": str(r.id), "source_url": r.source_url, "source_type": r.source_type, "parsed_rules": r.parsed_rules, "created_at": r.created_at.isoformat()}
        for r in rows
    ]


@router.get("/issues")
def get_robots_issues(project_id: uuid.UUID, user: CurrentUser, db: DbSession, user_agent: str = "*", limit: int = 200) -> dict:
    """Log-based observation only: flags crawler requests to paths a Disallow
    rule covers. Cannot prove whether the crawler respected the rule outside
    the uploaded log period — see docs/known-limitations.md.
    """
    require_project_access(db, user, project_id)
    latest = db.execute(
        select(RobotsImport).where(RobotsImport.project_id == project_id).order_by(RobotsImport.created_at.desc())
    ).scalars().first()
    if not latest or not latest.parsed_rules:
        return {"note": "No robots.txt imported for this project yet.", "blocked_requests": []}

    from app.models.events import LogEvent

    rows = db.execute(
        select(LogEvent.normalized_path, LogEvent.crawler_name, LogEvent.timestamp_utc)
        .where(LogEvent.project_id == project_id, LogEvent.claimed_bot.is_(True))
        .limit(50_000)
    ).all()

    blocked: dict[str, dict] = {}
    for path, crawler_name, ts in rows:
        agent = crawler_name or user_agent
        if path_is_disallowed(latest.parsed_rules, path, agent):
            key = f"{agent}|{path}"
            entry = blocked.setdefault(key, {"path": path, "crawler_name": crawler_name, "hits": 0, "last_seen": ts})
            entry["hits"] += 1
            if ts and (not entry["last_seen"] or ts > entry["last_seen"]):
                entry["last_seen"] = ts

    results = sorted(blocked.values(), key=lambda r: -r["hits"])[:limit]
    for r in results:
        r["last_seen"] = r["last_seen"].isoformat() if r["last_seen"] else None
    return {
        "note": "Log-based observation: requests to paths your robots.txt disallows. This cannot prove the crawler ignored the rule outside this log's time window.",
        "blocked_requests": results,
    }
