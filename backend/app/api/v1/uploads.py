import contextlib
import hashlib
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File
from fastapi import UploadFile as FastAPIUploadFile
from sqlalchemy import delete, select

from app.config import get_settings
from app.deps import CurrentUser, DbSession, require_project_access
from app.exceptions import AppError, NotFoundError
from app.models.events import LogEvent
from app.models.uploads import CustomLogMapping, ParsingJob, Upload, UploadFile
from app.schemas.uploads import (
    ConfirmFormatRequest,
    CustomLogMappingCreate,
    CustomLogMappingOut,
    CustomMappingTestRequest,
    ParsingJobOut,
    UploadFileOut,
    UploadOut,
)
from app.services.decompression import DecompressionLimitExceeded, iter_text_lines
from app.services.format_detection import detect_format
from app.services.parsers.custom import CustomMappingParser
from app.services.storage import get_storage

router = APIRouter(tags=["uploads"])
settings = get_settings()

ALLOWED_EXTENSIONS = {".txt", ".log", ".gz", ".csv"}
SAMPLE_LINE_COUNT = 50


@router.post("/projects/{project_id}/uploads", response_model=UploadOut, status_code=201)
def create_upload(project_id: uuid.UUID, user: CurrentUser, db: DbSession, label: str | None = None) -> Upload:
    require_project_access(db, user, project_id)
    upload = Upload(project_id=project_id, uploaded_by_user_id=user.id, label=label)
    db.add(upload)
    db.commit()
    db.refresh(upload)
    return upload


@router.get("/projects/{project_id}/uploads", response_model=list[UploadOut])
def list_uploads(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[Upload]:
    require_project_access(db, user, project_id)
    return list(db.execute(select(Upload).where(Upload.project_id == project_id).order_by(Upload.created_at.desc())).scalars())


@router.get("/projects/{project_id}/upload-files", response_model=list[UploadFileOut])
def list_upload_files(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[UploadFile]:
    require_project_access(db, user, project_id)
    return list(
        db.execute(
            select(UploadFile).where(UploadFile.project_id == project_id).order_by(UploadFile.created_at.desc())
        ).scalars()
    )


@router.post("/uploads/{upload_id}/files", response_model=UploadFileOut, status_code=201)
async def upload_file_endpoint(
    upload_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    background_tasks: BackgroundTasks,
    file: FastAPIUploadFile = File(...),  # noqa: B008 - required FastAPI pattern for file uploads
) -> UploadFile:
    upload = db.get(Upload, upload_id)
    if upload is None:
        raise NotFoundError("Upload")
    require_project_access(db, user, upload.project_id)

    filename = file.filename or "upload"
    ext = Path(filename).suffix.lower()
    if ext == ".gz":
        ext2 = Path(filename[:-3]).suffix.lower()
        if ext2 not in {".txt", ".log", ".csv", ""}:
            raise AppError("UNSUPPORTED_FORMAT", f"Unsupported file type: {filename}", 415)
    elif ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            "UNSUPPORTED_FORMAT",
            f"Unsupported file extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
            415,
        )

    storage = get_storage()
    storage_key = f"{upload.project_id}/{upload_id}/{uuid.uuid4()}_{filename}"

    hasher = hashlib.sha256()
    total = 0
    tmp_key = storage_key + ".part"

    class _HashingReader:
        def read(self, size: int = 1024 * 1024) -> bytes:
            nonlocal total
            chunk = file.file.read(size)
            if not chunk:
                return b""
            total_local = total + len(chunk)
            if total_local > settings.MAX_UPLOAD_BYTES:
                raise AppError(
                    "FILE_TOO_LARGE",
                    f"File exceeds the {settings.MAX_UPLOAD_BYTES} byte upload limit.",
                    413,
                )
            hasher.update(chunk)
            return chunk

    reader = _HashingReader()
    written = storage.save_stream(tmp_key, reader)  # type: ignore[arg-type]
    total = written
    checksum = hasher.hexdigest()

    existing = db.execute(
        select(UploadFile).where(
            UploadFile.project_id == upload.project_id, UploadFile.sha256_checksum == checksum
        )
    ).scalar_one_or_none()

    # A failed or cancelled copy doesn't count: replace it (and any partial
    # data it left behind) so the user can simply upload the file again.
    if existing is not None and existing.status in ("failed", "cancelled"):
        _remove_upload_file(db, existing)
        background_tasks.add_task(_refresh_project_after_delete, str(upload.project_id))
        existing = None

    if existing is not None:
        storage.delete(tmp_key)
        raise AppError(
            "DUPLICATE_FILE",
            f"This file was already uploaded as '{existing.original_filename}' "
            f"({existing.created_at.date()}).",
            409,
            details={"existing_upload_file_id": str(existing.id)},
        )

    final_key = storage_key
    with storage.open_read(tmp_key) as src:
        storage.save_stream(final_key, src)
    storage.delete(tmp_key)

    is_gzip = ext == ".gz"
    sample_lines: list[str] = []
    try:
        with storage.open_read(final_key) as f:
            for line in iter_text_lines(f, is_gzip, settings.MAX_DECOMPRESSED_BYTES):
                sample_lines.append(line)
                if len(sample_lines) >= SAMPLE_LINE_COUNT:
                    break
    except DecompressionLimitExceeded as exc:
        storage.delete(final_key)
        raise AppError("DECOMPRESSION_LIMIT", str(exc), 413) from None

    detection = detect_format(sample_lines)

    upload_file = UploadFile(
        upload_id=upload_id,
        project_id=upload.project_id,
        original_filename=filename,
        storage_key=final_key,
        storage_backend=settings.STORAGE_BACKEND,
        size_bytes=total,
        sha256_checksum=checksum,
        detected_format=detection.detected_format,
        detection_sample=sample_lines[:20],
        detection_confidence=detection.confidence,
        status="uploaded" if detection.detected_format else "waiting",
    )
    db.add(upload_file)
    db.commit()
    db.refresh(upload_file)
    return upload_file


@router.get("/upload-files/{upload_file_id}", response_model=UploadFileOut)
def get_upload_file(upload_file_id: uuid.UUID, user: CurrentUser, db: DbSession) -> UploadFile:
    uf = db.get(UploadFile, upload_file_id)
    if uf is None:
        raise NotFoundError("UploadFile")
    require_project_access(db, user, uf.project_id)
    return uf


@router.post("/upload-files/{upload_file_id}/confirm-format", response_model=ParsingJobOut)
def confirm_format(
    upload_file_id: uuid.UUID, payload: ConfirmFormatRequest, user: CurrentUser, db: DbSession,
    background_tasks: BackgroundTasks,
) -> ParsingJob:
    uf = db.get(UploadFile, upload_file_id)
    if uf is None:
        raise NotFoundError("UploadFile")
    require_project_access(db, user, uf.project_id)

    if payload.custom_mapping_id:
        mapping = db.get(CustomLogMapping, payload.custom_mapping_id)
        if mapping is None or mapping.project_id != uf.project_id:
            raise NotFoundError("CustomLogMapping")
        uf.custom_mapping_id = mapping.id
        uf.confirmed_format = "custom"
    elif payload.format:
        uf.confirmed_format = payload.format
    else:
        raise AppError("INVALID_REQUEST", "Provide either 'format' or 'custom_mapping_id'.", 422)

    uf.status = "waiting"

    # ParsingJob has a unique constraint on upload_file_id — re-confirming a
    # format (retrying after a failure, or changing the confirmed format)
    # must reset the existing job rather than insert a second one.
    job = db.execute(select(ParsingJob).where(ParsingJob.upload_file_id == uf.id)).scalar_one_or_none()
    if job is None:
        job = ParsingJob(upload_file_id=uf.id, project_id=uf.project_id)
        db.add(job)
    job.status = "waiting"
    job.total_lines = 0
    job.processed_lines = 0
    job.valid_rows = 0
    job.rejected_rows = 0
    job.lines_per_second = None
    job.sample_errors = []
    job.error_message = None
    job.started_at = None
    job.finished_at = None
    job.cancel_requested = False
    db.commit()
    db.refresh(job)

    from app.workers.tasks_parsing import parse_upload_file

    background_tasks.add_task(parse_upload_file, str(uf.id))
    return job


@router.get("/upload-files/{upload_file_id}/progress", response_model=ParsingJobOut)
def get_progress(upload_file_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ParsingJob:
    uf = db.get(UploadFile, upload_file_id)
    if uf is None:
        raise NotFoundError("UploadFile")
    require_project_access(db, user, uf.project_id)
    job = db.execute(select(ParsingJob).where(ParsingJob.upload_file_id == uf.id)).scalar_one_or_none()
    if job is None:
        raise NotFoundError("ParsingJob")
    return job


@router.post("/upload-files/{upload_file_id}/cancel", status_code=202)
def cancel_parsing(upload_file_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    uf = db.get(UploadFile, upload_file_id)
    if uf is None:
        raise NotFoundError("UploadFile")
    require_project_access(db, user, uf.project_id)
    job = db.execute(select(ParsingJob).where(ParsingJob.upload_file_id == uf.id)).scalar_one_or_none()
    if job is None:
        raise NotFoundError("ParsingJob")
    job.cancel_requested = True
    db.commit()
    return {"status": "cancel_requested"}


def _refresh_project_after_delete(project_id: str) -> None:
    from app.database import SessionLocal
    from app.services.sitemap_service import refresh_crawl_stats
    from app.workers.tasks_issues import detect_issues_for_project

    with SessionLocal() as db:
        refresh_crawl_stats(db, uuid.UUID(project_id))
    detect_issues_for_project(project_id)


def _remove_upload_file(db, uf: UploadFile) -> None:
    """Deletes an UploadFile with its ParsingJob, its LogEvents and its stored file."""
    # Events parsed before migration 0002 have no upload_file_id; they can be
    # attributed to this file only when it is the sole file in its batch.
    siblings = db.execute(
        select(UploadFile.id).where(UploadFile.upload_id == uf.upload_id, UploadFile.id != uf.id)
    ).first()
    if siblings is None:
        db.execute(
            delete(LogEvent).where(LogEvent.upload_id == uf.upload_id, LogEvent.upload_file_id.is_(None))
        )
    storage_key = uf.storage_key
    db.delete(uf)  # cascades to its ParsingJob and its LogEvents
    db.commit()
    # The stored file may already be gone (e.g. the ephemeral disk was wiped).
    with contextlib.suppress(Exception):
        get_storage().delete(storage_key)


@router.delete("/upload-files/{upload_file_id}", status_code=204)
def delete_upload_file(
    upload_file_id: uuid.UUID, user: CurrentUser, db: DbSession, background_tasks: BackgroundTasks
) -> None:
    """Removes an uploaded file, its parsing job and every log event parsed
    from it, so the same file can be uploaded again."""
    uf = db.get(UploadFile, upload_file_id)
    if uf is None:
        raise NotFoundError("UploadFile")
    require_project_access(db, user, uf.project_id)
    job = db.execute(select(ParsingJob).where(ParsingJob.upload_file_id == uf.id)).scalar_one_or_none()
    if job is not None and job.status in ("waiting", "processing"):
        raise AppError("FILE_IN_PROGRESS", "Cancel processing before removing this file.", 409)

    project_id = str(uf.project_id)
    _remove_upload_file(db, uf)
    background_tasks.add_task(_refresh_project_after_delete, project_id)


@router.post("/projects/{project_id}/custom-mappings", response_model=CustomLogMappingOut, status_code=201)
def create_custom_mapping(
    project_id: uuid.UUID, payload: CustomLogMappingCreate, user: CurrentUser, db: DbSession
) -> CustomLogMapping:
    require_project_access(db, user, project_id)
    mapping = CustomLogMapping(project_id=project_id, **payload.model_dump())
    db.add(mapping)
    db.commit()
    db.refresh(mapping)
    return mapping


@router.get("/projects/{project_id}/custom-mappings", response_model=list[CustomLogMappingOut])
def list_custom_mappings(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[CustomLogMapping]:
    require_project_access(db, user, project_id)
    return list(db.execute(select(CustomLogMapping).where(CustomLogMapping.project_id == project_id)).scalars())


@router.post("/custom-mappings/test")
def test_custom_mapping(payload: CustomMappingTestRequest) -> dict:
    parser = CustomMappingParser(
        delimiter=payload.delimiter,
        timestamp_format=payload.timestamp_format,
        field_positions=payload.field_positions,
    )
    result = parser.parse_chunk(payload.sample_lines, 1)
    return {
        "parsed": [vars(e) for e in result.events],
        "errors": [vars(e) for e in result.errors],
    }
