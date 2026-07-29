import uuid
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from app.models.core import OrganizationMember, Project, User
from app.security import decode_token

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError()
    token = authorization.split(" ", 1)[1]
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise UnauthorizedError("Invalid or expired token")
    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError):
        raise UnauthorizedError("Invalid token subject") from None
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise UnauthorizedError("User not found or inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_org_member(db: Session, user: User, organization_id: uuid.UUID) -> OrganizationMember:
    """Tenant isolation gate: caller must belong to the organization."""
    membership = db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user.id,
        )
    ).scalar_one_or_none()
    if not membership:
        raise ForbiddenError("Not a member of this organization")
    return membership


def require_project_access(db: Session, user: User, project_id: uuid.UUID) -> Project:
    """Tenant isolation gate: every project-scoped query must go through this."""
    project = db.get(Project, project_id)
    if not project or project.is_deleted:
        raise NotFoundError("Project")
    require_org_member(db, user, project.organization_id)
    return project
