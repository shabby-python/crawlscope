import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.mixins import UUIDPKMixin, utcnow


class LogEvent(Base, UUIDPKMixin):
    __tablename__ = "log_events"
    __table_args__ = (
        Index("ix_log_events_project_timestamp", "project_id", "timestamp_utc"),
        Index("ix_log_events_project_url", "project_id", "normalized_url"),
        Index("ix_log_events_project_crawler_family", "project_id", "crawler_family"),
        Index("ix_log_events_project_crawler_category", "project_id", "crawler_category"),
        Index("ix_log_events_project_status", "project_id", "status_code"),
        Index("ix_log_events_project_ip", "project_id", "client_ip"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    upload_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploads.id", ondelete="CASCADE"), index=True
    )
    # Nullable: rows parsed before migration 0002 only know their upload batch.
    upload_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("upload_files.id", ondelete="CASCADE"), index=True, nullable=True
    )

    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    timestamp_original: Mapped[str | None] = mapped_column(String(64))
    timezone_original: Mapped[str | None] = mapped_column(String(16))

    client_ip: Mapped[str] = mapped_column(String(64))
    http_method: Mapped[str | None] = mapped_column(String(10))
    host: Mapped[str | None] = mapped_column(String(255))
    protocol: Mapped[str | None] = mapped_column(String(20))
    raw_request: Mapped[str | None] = mapped_column(Text)

    raw_path: Mapped[str] = mapped_column(Text)
    normalized_path: Mapped[str] = mapped_column(Text)
    query_string: Mapped[str | None] = mapped_column(Text)
    normalized_url: Mapped[str] = mapped_column(Text, index=True)

    status_code: Mapped[int | None] = mapped_column(Integer)
    response_bytes: Mapped[int | None] = mapped_column(BigInteger)
    response_time_ms: Mapped[float | None] = mapped_column()

    referrer: Mapped[str | None] = mapped_column(Text)
    user_agent: Mapped[str | None] = mapped_column(Text)

    crawler_name: Mapped[str | None] = mapped_column(String(100), index=True)
    crawler_family: Mapped[str | None] = mapped_column(String(100), index=True)
    crawler_category: Mapped[str | None] = mapped_column(String(50), index=True)
    crawler_device: Mapped[str | None] = mapped_column(String(30))
    claimed_bot: Mapped[bool] = mapped_column(Boolean, default=False)
    bot_verification_status: Mapped[str] = mapped_column(String(20), default="not_applicable", index=True)
    bot_verification_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    directory: Mapped[str | None] = mapped_column(Text)
    file_extension: Mapped[str | None] = mapped_column(String(20))
    has_query_parameters: Mapped[bool] = mapped_column(Boolean, default=False)
    query_parameter_names: Mapped[list | None] = mapped_column(JSONB)

    raw_log_line: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CrawlerDefinition(Base, UUIDPKMixin):
    __tablename__ = "crawler_definitions"

    name: Mapped[str] = mapped_column(String(100), unique=True)
    family: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(50))
    user_agent_patterns: Mapped[list] = mapped_column(JSONB)
    device_type: Mapped[str | None] = mapped_column(String(30))
    verification_supported: Mapped[bool] = mapped_column(Boolean, default=False)
    allowed_reverse_dns_suffixes: Mapped[list | None] = mapped_column(JSONB)


class BotVerification(Base, UUIDPKMixin):
    __tablename__ = "bot_verifications"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    client_ip: Mapped[str] = mapped_column(String(64), index=True)
    claimed_crawler_name: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(
        String(20), default="pending", index=True
    )  # verified|failed|pending|not_applicable|lookup_error
    reverse_dns_hostname: Mapped[str | None] = mapped_column(String(512))
    forward_dns_confirmed: Mapped[bool | None] = mapped_column(Boolean)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_detail: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        Index("ix_bot_verifications_project_ip_crawler", "project_id", "client_ip", "claimed_crawler_name"),
    )
