import uuid

from sqlalchemy import BigInteger, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin, UUIDPKMixin


class Upload(Base, UUIDPKMixin, TimestampMixin):
    """A logical upload batch, possibly containing multiple files."""

    __tablename__ = "uploads"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    label: Mapped[str | None] = mapped_column(String(255))

    files: Mapped[list["UploadFile"]] = relationship(back_populates="upload")


class UploadFile(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "upload_files"

    upload_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploads.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )

    original_filename: Mapped[str] = mapped_column(String(512))
    storage_key: Mapped[str] = mapped_column(String(1024))
    storage_backend: Mapped[str] = mapped_column(String(20), default="local")
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256_checksum: Mapped[str] = mapped_column(String(64), index=True)
    is_duplicate_of: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("upload_files.id"), nullable=True
    )

    detected_format: Mapped[str | None] = mapped_column(String(50))  # apache_common | apache_combined | nginx | csv | cloudflare_csv | unknown
    confirmed_format: Mapped[str | None] = mapped_column(String(50))
    custom_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("custom_log_mappings.id"), nullable=True
    )
    detection_sample: Mapped[list | None] = mapped_column(JSONB)
    detection_confidence: Mapped[float | None] = mapped_column()

    status: Mapped[str] = mapped_column(
        String(30), default="uploaded"
    )  # uploaded|waiting|processing|completed|completed_with_warnings|failed|cancelled

    upload: Mapped["Upload"] = relationship(back_populates="files")
    parsing_job: Mapped["ParsingJob"] = relationship(
        back_populates="upload_file", uselist=False, cascade="all, delete-orphan"
    )


class ParsingJob(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "parsing_jobs"

    upload_file_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("upload_files.id", ondelete="CASCADE"), unique=True, index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )

    status: Mapped[str] = mapped_column(String(30), default="waiting")
    total_lines: Mapped[int] = mapped_column(Integer, default=0)
    processed_lines: Mapped[int] = mapped_column(Integer, default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, default=0)
    rejected_rows: Mapped[int] = mapped_column(Integer, default=0)
    lines_per_second: Mapped[float | None] = mapped_column()
    sample_errors: Mapped[list | None] = mapped_column(JSONB, default=list)
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[str | None] = mapped_column(String(64))
    finished_at: Mapped[str | None] = mapped_column(String(64))
    cancel_requested: Mapped[bool] = mapped_column(default=False)

    upload_file: Mapped["UploadFile"] = relationship(back_populates="parsing_job")


class CustomLogMapping(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "custom_log_mappings"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))
    delimiter: Mapped[str] = mapped_column(String(10), default=" ")
    timestamp_format: Mapped[str] = mapped_column(String(100), default="%d/%b/%Y:%H:%M:%S %z")
    field_positions: Mapped[dict] = mapped_column(JSONB)
    # e.g. {"client_ip":0,"http_method":5,"url":6,"status_code":8,"response_bytes":9,
    #       "referrer":10,"user_agent":11,"response_time_ms":null,"hostname":null}
