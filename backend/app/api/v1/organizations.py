import re
import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app.deps import CurrentUser, DbSession, require_org_member
from app.exceptions import NotFoundError
from app.models.core import Organization, OrganizationMember
from app.schemas.core import OrganizationCreate, OrganizationOut

router = APIRouter(prefix="/organizations", tags=["organizations"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "org"
    return f"{base}-{uuid.uuid4().hex[:6]}"


@router.post("", response_model=OrganizationOut, status_code=201)
def create_organization(payload: OrganizationCreate, user: CurrentUser, db: DbSession) -> OrganizationOut:
    org = Organization(name=payload.name, slug=_slugify(payload.name))
    db.add(org)
    db.flush()
    db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role="owner"))
    db.commit()
    db.refresh(org)
    return OrganizationOut(id=org.id, name=org.name, slug=org.slug, role="owner")


@router.get("", response_model=list[OrganizationOut])
def list_organizations(user: CurrentUser, db: DbSession) -> list[OrganizationOut]:
    rows = db.execute(
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == user.id)
    ).all()
    return [OrganizationOut(id=org.id, name=org.name, slug=org.slug, role=role) for org, role in rows]


@router.get("/{organization_id}", response_model=OrganizationOut)
def get_organization(organization_id: uuid.UUID, user: CurrentUser, db: DbSession) -> OrganizationOut:
    membership = require_org_member(db, user, organization_id)
    org = db.get(Organization, organization_id)
    if org is None:
        raise NotFoundError("Organization")
    return OrganizationOut(id=org.id, name=org.name, slug=org.slug, role=membership.role)
