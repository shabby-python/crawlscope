import uuid

from fastapi import APIRouter, BackgroundTasks
from sqlalchemy import select

from app.deps import CurrentUser, DbSession, require_org_member, require_project_access
from app.models.core import Project, ProjectSettings
from app.schemas.core import (
    ProjectCreate,
    ProjectOut,
    ProjectSettingsOut,
    ProjectSettingsUpdate,
)

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(payload: ProjectCreate, user: CurrentUser, db: DbSession) -> Project:
    require_org_member(db, user, payload.organization_id)
    project = Project(
        organization_id=payload.organization_id,
        name=payload.name,
        domain=payload.domain,
        preferred_protocol=payload.preferred_protocol,
        preferred_hostname=payload.preferred_hostname,
        timezone=payload.timezone,
        sitemap_url=payload.sitemap_url,
        robots_txt_url=payload.robots_txt_url,
    )
    db.add(project)
    db.flush()
    db.add(ProjectSettings(project_id=project.id))
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(organization_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[Project]:
    require_org_member(db, user, organization_id)
    return list(
        db.execute(
            select(Project).where(
                Project.organization_id == organization_id, Project.is_deleted.is_(False)
            )
        ).scalars()
    )


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Project:
    return require_project_access(db, user, project_id)


@router.get("/{project_id}/settings", response_model=ProjectSettingsOut)
def get_project_settings(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ProjectSettings:
    require_project_access(db, user, project_id)
    return db.execute(
        select(ProjectSettings).where(ProjectSettings.project_id == project_id)
    ).scalar_one()


@router.patch("/{project_id}/settings", response_model=ProjectSettingsOut)
def update_project_settings(
    project_id: uuid.UUID, payload: ProjectSettingsUpdate, user: CurrentUser, db: DbSession
) -> ProjectSettings:
    require_project_access(db, user, project_id)
    settings_row = db.execute(
        select(ProjectSettings).where(ProjectSettings.project_id == project_id)
    ).scalar_one()
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(settings_row, field, value)
    db.commit()
    db.refresh(settings_row)
    return settings_row


@router.delete("/{project_id}", status_code=202)
def delete_project(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession, background_tasks: BackgroundTasks
) -> dict:
    """Soft-delete now; background task purges files/events/caches (see workers.tasks_maintenance.purge_project_data)."""
    project = require_project_access(db, user, project_id)
    project.is_deleted = True
    db.commit()
    from app.workers.tasks_maintenance import purge_project_data

    background_tasks.add_task(purge_project_data, str(project_id))
    return {"status": "deletion_scheduled"}
