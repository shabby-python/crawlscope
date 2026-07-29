import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin, UUIDPKMixin


class SitemapImport(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "sitemap_imports"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    source_url: Mapped[str | None] = mapped_column(String(1024))
    source_type: Mapped[str] = mapped_column(String(20), default="url")  # url|upload
    is_index: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|completed|failed
    total_urls: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list | None] = mapped_column(JSONB, default=list)

    urls: Mapped[list["SitemapUrl"]] = relationship(back_populates="sitemap_import", cascade="all, delete-orphan")


class SitemapUrl(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "sitemap_urls"

    sitemap_import_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sitemap_imports.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    raw_url: Mapped[str] = mapped_column(Text)
    normalized_url: Mapped[str] = mapped_column(Text, index=True)
    lastmod: Mapped[str | None] = mapped_column(String(64))

    last_crawled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    crawl_count: Mapped[int] = mapped_column(Integer, default=0)
    most_frequent_crawler: Mapped[str | None] = mapped_column(String(100))
    last_status_code: Mapped[int | None] = mapped_column(Integer)

    sitemap_import: Mapped["SitemapImport"] = relationship(back_populates="urls")


class RobotsImport(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "robots_imports"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    source_url: Mapped[str | None] = mapped_column(String(1024))
    source_type: Mapped[str] = mapped_column(String(20), default="url")
    raw_content: Mapped[str | None] = mapped_column(Text)
    parsed_rules: Mapped[dict | None] = mapped_column(JSONB)
    # {"user_agents": {"*": {"disallow": [...], "allow": [...]}, "Googlebot": {...}}}
