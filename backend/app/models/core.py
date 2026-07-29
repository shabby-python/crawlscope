import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin, UUIDPKMixin


class User(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    memberships: Mapped[list["OrganizationMember"]] = relationship(back_populates="user")


class Organization(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)

    members: Mapped[list["OrganizationMember"]] = relationship(back_populates="organization")
    projects: Mapped[list["Project"]] = relationship(back_populates="organization")


class OrganizationMember(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "organization_members"
    __table_args__ = (UniqueConstraint("organization_id", "user_id", name="uq_org_member"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(50), default="member")  # owner | admin | member

    organization: Mapped["Organization"] = relationship(back_populates="members")
    user: Mapped["User"] = relationship(back_populates="memberships")


class Project(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "projects"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_protocol: Mapped[str] = mapped_column(String(10), default="https")
    preferred_hostname: Mapped[str | None] = mapped_column(String(255))
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    sitemap_url: Mapped[str | None] = mapped_column(String(1024))
    robots_txt_url: Mapped[str | None] = mapped_column(String(1024))
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)

    organization: Mapped["Organization"] = relationship(back_populates="projects")
    settings: Mapped["ProjectSettings"] = relationship(
        back_populates="project", uselist=False, cascade="all, delete-orphan"
    )


class ProjectSettings(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "project_settings"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), unique=True, index=True
    )

    # URL normalization
    force_https: Mapped[bool] = mapped_column(Boolean, default=True)
    force_www: Mapped[str] = mapped_column(String(10), default="strip")  # strip | force | ignore
    strip_trailing_slash: Mapped[bool] = mapped_column(Boolean, default=True)
    lowercase_host: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_query_params: Mapped[bool] = mapped_column(Boolean, default=True)
    tracking_parameters: Mapped[list[str]] = mapped_column(
        JSONB,
        default=lambda: [
            "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
            "gclid", "fbclid", "msclkid",
        ],
    )

    # crawl waste rule weights (see docs/crawl-waste-formula.md)
    crawl_waste_rules: Mapped[dict] = mapped_column(
        JSONB,
        default=lambda: {
            "tracking_parameter": 1.0,
            "faceted_navigation": 1.0,
            "pagination": 0.5,
            "internal_search": 1.0,
            "session_id": 1.0,
            "repeated_redirect": 1.0,
            "repeated_error": 1.0,
            "duplicate_variant": 1.0,
            "robots_blocked": 1.0,
        },
    )

    # response time thresholds (ms)
    response_time_good_ms: Mapped[int] = mapped_column(Integer, default=300)
    response_time_attention_ms: Mapped[int] = mapped_column(Integer, default=1000)
    response_time_slow_ms: Mapped[int] = mapped_column(Integer, default=3000)

    bot_verification_enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    raw_file_retention_days: Mapped[int] = mapped_column(Integer, default=90)
    parsed_event_retention_days: Mapped[int] = mapped_column(Integer, default=400)
    export_retention_days: Mapped[int] = mapped_column(Integer, default=30)
    dns_cache_hours: Mapped[int] = mapped_column(Integer, default=24)

    default_date_range_days: Mapped[int] = mapped_column(Integer, default=28)

    project: Mapped["Project"] = relationship(back_populates="settings")
