import uuid

from fastapi import APIRouter

from app.api.v1._filter_deps import CommonFilters, build_filters
from app.deps import CurrentUser, DbSession, require_project_access
from app.services import insights as insights_service

router = APIRouter(prefix="/projects/{project_id}/insights", tags=["insights"])


@router.get("")
def get_insights(project_id: uuid.UUID, user: CurrentUser, db: DbSession, filters: CommonFilters) -> dict:
    require_project_access(db, user, project_id)
    f = build_filters(project_id, filters)
    return insights_service.build_insights(db, project_id, f)
