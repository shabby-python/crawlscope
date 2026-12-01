# Upload and parsing guide

## The pipeline, end to end

1. **Create an upload batch** — `POST /projects/{id}/uploads` (the frontend
   does this automatically the first time you add a file).
2. **Upload a file** — `POST /uploads/{upload_id}/files`, multipart. The
   backend:
   - Rejects unsupported extensions (only `.txt`, `.log`, `.gz`, `.csv`) with
     a 415.
   - Streams the file to storage while computing a **SHA-256 checksum** and
     enforcing `MAX_UPLOAD_BYTES` (2GB default) *during* the stream — a
     spoofed `Content-Length` header can't bypass this, since the check runs
     on actual bytes read.
   - Checks the checksum against every existing `upload_files` row for the
     project; an exact duplicate is rejected with 409 `DUPLICATE_FILE`
     (naming the original upload).
   - Samples the first 50 lines (decompressing transparently if `.gz`) and
     runs [format detection](supported-log-formats.md).
3. **Confirm the format** — `POST /upload-files/{id}/confirm-format`, either
   `{"format": "apache_combined"}` or `{"custom_mapping_id": "..."}`. This
   creates a `parsing_jobs` row and dispatches
   `tasks_parsing.parse_upload_file` as a FastAPI background task (see
   `docs/known-limitations.md` for why this isn't a separate Celery worker).
4. **Parsing runs in two passes**, never loading the whole file into memory:
   - A cheap **line-count pass** (streaming, just counts newlines) to
     populate `total_lines` up front, so the progress bar has a denominator.
   - The **real pass**: streams lines in batches of `PARSE_CHUNK_SIZE`
     (50,000), parsing each with the confirmed format's `LogParser`,
     classifying the crawler, normalizing the URL, and batch-inserting
     `LogEvent` rows (one Core `INSERT` per batch) — never one `INSERT` per row.
     `processed_lines`/`valid_rows`/`rejected_rows`/`lines_per_second` are
     committed to the `parsing_jobs` row after every chunk, which is what the
     UI polls (`GET /upload-files/{id}/progress`, every 1.5s while active).
5. **Cancellation** is checked every chunk (`job.cancel_requested`, set by
   `POST /upload-files/{id}/cancel`) — a cancel takes effect within one
   chunk's worth of rows, not instantly, by design (checking every row would
   add a DB round-trip per line).
6. **On completion**, the job status becomes `completed` (zero rejected
   rows) or `completed_with_warnings` (some rejected — up to 50 sample
   errors are kept for display); the upload_file mirrors the same status.
   Sitemap crawl stats are refreshed, and bot verification + issue detection
   are dispatched automatically.

## Processing states

`uploaded` → `waiting` (format confirmed, queued) → `processing` →
`completed` / `completed_with_warnings` / `failed` / `cancelled` — the exact
state machine required by the spec, surfaced identically on both
`upload_files.status` and `parsing_jobs.status`.

## Why two DB passes instead of one

Computing `total_lines` requires reading the whole file once; doing that in
the same pass as parsing would mean the progress bar shows 0% denominator
until the file is fully read (useless). The line-count pass is deliberately
cheap — no regex, no allocation beyond the line split — so its cost is small
relative to the real parse pass.

## Storage

Files are written via a small `StorageBackend` interface
(`services/storage.py`) with a `LocalFilesystemStorage` implementation
(default, `/data/uploads` inside the backend container, a named Docker
volume so it survives container restarts) and an `S3CompatibleStorage`
implementation behind the same interface, selected via
`STORAGE_BACKEND=s3` — see `docs/scaling-recommendations.md`.
