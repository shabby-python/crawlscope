import uuid

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.deps import CurrentUser, DbSession, require_project_access
from app.exceptions import NotFoundError
from app.models.analysis import SavedFilter

router = APIRouter(tags=["saved-filters"])


class SavedFilterCreate(BaseModel):
    name: str
    filters: dict


@router.get("/projects/{project_id}/saved-filters")
def list_saved_filters(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[dict]:
    require_project_access(db, user, project_id)
    rows = db.execute(select(SavedFilter).where(SavedFilter.project_id == project_id)).scalars().all()
    return [{"id": str(r.id), "name": r.name, "filters": r.filters, "created_at": r.created_at.isoformat()} for r in rows]


@router.post("/projects/{project_id}/saved-filters", status_code=201)
def create_saved_filter(project_id: uuid.UUID, payload: SavedFilterCreate, user: CurrentUser, db: DbSession) -> dict:
    require_project_access(db, user, project_id)
    row = SavedFilter(project_id=project_id, created_by_user_id=user.id, name=payload.name, filters=payload.filters)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": str(row.id), "name": row.name, "filters": row.filters}


@router.delete("/saved-filters/{filter_id}", status_code=204)
def delete_saved_filter(filter_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    row = db.get(SavedFilter, filter_id)
    if row is None:
        raise NotFoundError("SavedFilter")
    require_project_access(db, user, row.project_id)
    db.delete(row)
    db.commit()
