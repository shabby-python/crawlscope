import logging
import time
import uuid
from datetime import UTC, datetime

from sqlalchemy import insert

from app.config import get_settings
from app.database import SessionLocal
from app.models.core import Project, ProjectSettings
from app.models.events import LogEvent
from app.models.uploads import CustomLogMapping, ParsingJob, UploadFile
from app.services.crawler_classification import classify
from app.services.decompression import DecompressionLimitExceeded, iter_text_lines
from app.services.parser_factory import build_parser
from app.services.parsers.base import ParseError
from app.services.sitemap_service import refresh_crawl_stats
from app.services.storage import get_storage
from app.services.url_normalization import NormalizationSettings, normalize_url

logger = logging.getLogger(__name__)
settings = get_settings()

MAX_SAMPLE_ERRORS = 50
# If this many leading lines are all rejected, the confirmed format is wrong:
# stop instead of grinding through the whole file.
WRONG_FORMAT_PROBE_LINES = 1000

# Bounded VARCHAR columns on LogEvent populated from raw/untrusted parser
# output (not from our own classification/normalization code, which only ever
# emits known-safe values) — real-world traffic includes non-HTTP garbage
# (e.g. a raw TLS ClientHello sent to the HTTP port) that a lenient parser
# happily returns as an oversized "method" string, which Postgres then
# rejects with StringDataRightTruncation. Clamped defensively here rather
# than trusted to be well-formed.
_FIELD_MAX_LEN = {
    "client_ip": 64,
    "http_method": 10,
    "host": 255,
    "protocol": 20,
    "timestamp_original": 64,
    "timezone_original": 16,
}


def _sanitize(value: str | None, field: str) -> str | None:
    if value is None:
        return None
    cleaned = value.replace("\x00", "")  # Postgres/psycopg reject NUL bytes in text outright
    max_len = _FIELD_MAX_LEN.get(field)
    return cleaned[:max_len] if max_len else cleaned


def _flush_batch(db, batch: list[dict], sample_errors: list[dict]) -> int:
    """Bulk-inserts a batch of row dicts with a single Core INSERT (much faster
    and lighter on memory than building ORM objects); on failure, retries one
    row at a time inside savepoints so a single bad row (sanitization is
    best-effort) is isolated as rejected without losing the rest of the batch.
    Returns how many rows in the batch failed to persist.
    """
    if not batch:
        return 0
    try:
        db.execute(insert(LogEvent), batch)
        db.commit()
        return 0
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("Batch insert failed (%s), retrying %d rows individually", exc, len(batch))
        failed = 0
        for row in batch:
            try:
                with db.begin_nested():
                    db.execute(insert(LogEvent), [row])
            except Exception as row_exc:  # noqa: BLE001
                failed += 1
                if len(sample_errors) < MAX_SAMPLE_ERRORS:
                    raw = row.get("raw_log_line") or ""
                    sample_errors.append(
                        {"line_number": -1, "reason": f"Rejected at insert time: {row_exc}", "raw": raw[:500]}
                    )
        db.commit()
        return failed


def _count_lines(storage, storage_key: str, is_gzip: bool) -> int:
    count = 0
    try:
        with storage.open_read(storage_key) as f:
            for _ in iter_text_lines(f, is_gzip, settings.MAX_DECOMPRESSED_BYTES):
                count += 1
    except DecompressionLimitExceeded:
        pass  # real pass will raise + fail the job with a clear message
    return count


def parse_upload_file(upload_file_id: str) -> dict:
    """Runs in the background (FastAPI BackgroundTasks — see api/v1/uploads.py),
    off the request thread, but in-process. See docs/known-limitations.md for
    why this replaced a separate Celery worker.
    """
    storage = get_storage()
    db = SessionLocal()
    try:
        upload_file = db.get(UploadFile, uuid.UUID(upload_file_id))
        if upload_file is None:
            return {"status": "error", "reason": "upload_file not found"}

        job = db.query(ParsingJob).filter(ParsingJob.upload_file_id == upload_file.id).one()
        project = db.get(Project, upload_file.project_id)
        if project is None:
            job.status = "failed"
            job.error_message = f"Project {upload_file.project_id} not found"
            upload_file.status = "failed"
            db.commit()
            return {"status": "failed", "reason": "project not found"}
        project_settings_row = (
            db.query(ProjectSettings).filter(ProjectSettings.project_id == project.id).one()
        )
        normalization_settings = NormalizationSettings.from_project_settings(project_settings_row)
        custom_mapping = (
            db.get(CustomLogMapping, upload_file.custom_mapping_id)
            if upload_file.custom_mapping_id
            else None
        )

        job.status = "processing"
        job.started_at = datetime.now(UTC).isoformat()
        upload_file.status = "processing"
        db.commit()

        is_gzip = upload_file.original_filename.lower().endswith(".gz")

        job.total_lines = _count_lines(storage, upload_file.storage_key, is_gzip)
        db.commit()

        # peek first line for CSV header if needed
        first_line = None
        if upload_file.confirmed_format in ("csv", "cloudflare_csv") and not custom_mapping:
            with storage.open_read(upload_file.storage_key) as f:
                for line in iter_text_lines(f, is_gzip, settings.MAX_DECOMPRESSED_BYTES):
                    first_line = line
                    break

        parser = build_parser(upload_file.confirmed_format, custom_mapping, first_line)
        is_csv_like = upload_file.confirmed_format in ("csv", "cloudflare_csv") and not custom_mapping

        processed = 0
        valid = 0
        rejected = 0
        sample_errors: list[dict] = []
        batch: list[dict] = []
        chunk_size = settings.PARSE_CHUNK_SIZE
        start_time = time.monotonic()

        with storage.open_read(upload_file.storage_key) as f:
            for line_number, line in enumerate(
                iter_text_lines(f, is_gzip, settings.MAX_DECOMPRESSED_BYTES), start=1
            ):
                if is_csv_like and line_number == 1:
                    continue  # header row
                if not line.strip():
                    continue

                parsed = parser.parse_line(line, line_number)
                processed += 1

                # A row without a timestamp can never be stored (NOT NULL), so
                # reject it here instead of failing the whole batch insert —
                # that happens when the wrong format is confirmed (e.g. an
                # Apache log parsed as CSV).
                if not isinstance(parsed, ParseError) and parsed.timestamp_utc is None:
                    parsed = ParseError(line_number, "Missing or unreadable timestamp", line)

                if isinstance(parsed, ParseError):
                    rejected += 1
                    if len(sample_errors) < MAX_SAMPLE_ERRORS:
                        sample_errors.append(
                            {"line_number": parsed.line_number, "reason": parsed.reason, "raw": parsed.raw[:500]}
                        )
                else:
                    classification = classify(parsed.user_agent)
                    normalized = normalize_url(
                        parsed.raw_path,
                        parsed.query_string,
                        parsed.host,
                        project.domain,
                        project.preferred_protocol,
                        normalization_settings,
                    )
                    bot_status = "not_applicable"
                    if classification.claimed_bot and classification.verification_supported:
                        bot_status = "pending"

                    batch.append(
                        dict(
                            organization_id=project.organization_id,
                            project_id=project.id,
                            upload_id=upload_file.upload_id,
                            upload_file_id=upload_file.id,
                            timestamp_utc=parsed.timestamp_utc,
                            timestamp_original=_sanitize(parsed.timestamp_original, "timestamp_original"),
                            timezone_original=_sanitize(parsed.timezone_original, "timezone_original"),
                            client_ip=_sanitize(parsed.client_ip, "client_ip") or "0.0.0.0",
                            http_method=_sanitize(parsed.http_method, "http_method"),
                            host=_sanitize(parsed.host, "host"),
                            protocol=_sanitize(parsed.protocol, "protocol"),
                            raw_request=_sanitize(parsed.raw_request, "raw_request"),
                            raw_path=_sanitize(parsed.raw_path, "raw_path") or "/",
                            normalized_path=normalized.normalized_path,
                            query_string=_sanitize(parsed.query_string, "query_string"),
                            normalized_url=normalized.normalized_url,
                            status_code=parsed.status_code,
                            response_bytes=parsed.response_bytes,
                            response_time_ms=parsed.response_time_ms,
                            referrer=_sanitize(parsed.referrer, "referrer"),
                            user_agent=_sanitize(parsed.user_agent, "user_agent"),
                            crawler_name=classification.crawler_name,
                            crawler_family=classification.crawler_family,
                            crawler_category=classification.crawler_category,
                            crawler_device=classification.crawler_device,
                            claimed_bot=classification.claimed_bot,
                            bot_verification_status=bot_status,
                            directory=normalized.directory,
                            file_extension=normalized.file_extension,
                            has_query_parameters=normalized.has_query_parameters,
                            query_parameter_names=normalized.query_parameter_names,
                            raw_log_line=(_sanitize(parsed.raw_log_line, "raw_log_line") or "")[:4000],
                        )
                    )
                    valid += 1

                if processed == WRONG_FORMAT_PROBE_LINES and rejected == processed:
                    hint = ""
                    if upload_file.detected_format and upload_file.detected_format != upload_file.confirmed_format:
                        hint = f" It looks like '{upload_file.detected_format}'."
                    message = (
                        f"None of the first {processed:,} lines match the '{upload_file.confirmed_format}' "
                        f"format.{hint} Remove this file and upload it again with the right format."
                    )
                    job.status = "failed"
                    job.error_message = message
                    job.processed_lines = processed
                    job.rejected_rows = rejected
                    job.sample_errors = sample_errors
                    job.finished_at = datetime.now(UTC).isoformat()
                    upload_file.status = "failed"
                    db.commit()
                    return {"status": "failed", "reason": message}

                if len(batch) >= chunk_size:
                    failed = _flush_batch(db, batch, sample_errors)
                    valid -= failed
                    rejected += failed
                    batch = []

                if processed % chunk_size == 0:
                    db.refresh(job)
                    if job.cancel_requested:
                        failed = _flush_batch(db, batch, sample_errors)
                        valid -= failed
                        rejected += failed
                        job.status = "cancelled"
                        job.processed_lines = processed
                        job.valid_rows = valid
                        job.rejected_rows = rejected
                        upload_file.status = "cancelled"
                        db.commit()
                        return {"status": "cancelled", "processed": processed}

                    now = time.monotonic()
                    elapsed = max(0.001, now - start_time)
                    job.processed_lines = processed
                    job.valid_rows = valid
                    job.rejected_rows = rejected
                    job.lines_per_second = round(processed / elapsed, 1)
                    job.sample_errors = sample_errors
                    db.commit()

            if batch:
                failed = _flush_batch(db, batch, sample_errors)
                valid -= failed
                rejected += failed

        elapsed = max(0.001, time.monotonic() - start_time)
        job.processed_lines = processed
        job.valid_rows = valid
        job.rejected_rows = rejected
        job.lines_per_second = round(processed / elapsed, 1)
        job.sample_errors = sample_errors
        job.finished_at = datetime.now(UTC).isoformat()
        job.status = "completed_with_warnings" if rejected > 0 else "completed"
        upload_file.status = job.status
        db.commit()

        refresh_crawl_stats(db, project.id)

        from app.workers.tasks_issues import detect_issues_for_project
        from app.workers.tasks_verification import verify_pending_for_project

        verify_pending_for_project(str(project.id))
        detect_issues_for_project(str(project.id))

        return {"status": job.status, "processed": processed, "valid": valid, "rejected": rejected}

    except DecompressionLimitExceeded as exc:
        db.rollback()
        recovery_job = db.query(ParsingJob).filter(ParsingJob.upload_file_id == uuid.UUID(upload_file_id)).one_or_none()
        recovery_upload_file = db.get(UploadFile, uuid.UUID(upload_file_id))
        if recovery_job:
            recovery_job.status = "failed"
            recovery_job.error_message = str(exc)
        if recovery_upload_file:
            recovery_upload_file.status = "failed"
        db.commit()
        logger.warning("Decompression limit exceeded for upload_file %s: %s", upload_file_id, exc)
        return {"status": "failed", "reason": str(exc)}

    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Parsing failed for upload_file %s", upload_file_id)
        recovery_job = db.query(ParsingJob).filter(ParsingJob.upload_file_id == uuid.UUID(upload_file_id)).one_or_none()
        recovery_upload_file = db.get(UploadFile, uuid.UUID(upload_file_id))
        if recovery_job:
            recovery_job.status = "failed"
            recovery_job.error_message = str(exc)
        if recovery_upload_file:
            recovery_upload_file.status = "failed"
        db.commit()
        return {"status": "failed", "reason": str(exc)}
    finally:
        db.close()
