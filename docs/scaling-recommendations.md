# Scaling recommendations

This project targets personal/local use (see
`docs/known-limitations.md`) and is not tuned for high-volume production
traffic out of the box. If you outgrow the defaults, here's the order to
address things in, roughly cheapest-first:

## 1. Live vs. precomputed dashboard aggregation

Dashboard cards and charts currently run **live SQL aggregation** against
`log_events` on every request (`api/v1/dashboard.py`, `services/reports.py`)
— `COUNT`/`AVG`/`percentile_cont` grouped queries, filtered by the shared
`LogEventFilters`. This is simpler and always-correct (no staleness), and
fast enough below roughly 10M rows per project given the indexes already in
place (`docs/database-schema.md`).

Past that, the first thing to change is **not** query tuning — it's
converting the highest-traffic dashboard queries (daily request counts,
status-code breakdowns) into a **materialized view or a
`project_daily_summary` rollup table**, refreshed at the end of each
parsing job (the same place `refresh_crawl_stats` and issue detection
already hook in). This trades a small amount of staleness (updated once per
upload, not per request) for aggregation cost that no longer scales with
table size.

## 2. Table partitioning

Once a single project's `log_events` exceeds roughly 50M rows, convert to a
PostgreSQL declarative range partition on `timestamp_utc` (monthly), using
`pg_partman` for automated partition management. See
`docs/database-schema.md` for why this isn't done by default (it's a
breaking schema change, not worth taking on before it's needed).

## 3. Parsing throughput

The background parsing task already streams (never loads a full file into
memory) and batches inserts at `PARSE_CHUNK_SIZE` (50,000 rows). To go
faster, the single biggest remaining lever is replacing
`db.bulk_save_objects` with PostgreSQL's `COPY` protocol (via `psycopg`'s
`copy()` API) for the raw insert — deferred here because `bulk_save_objects`
was simpler to get correct first and the target scale (personal use, files
in the hundreds-of-MB to low-GB range) doesn't need it. Since parsing now
runs as an in-process background task rather than a separate Celery worker
(see `docs/known-limitations.md`), the other lever — running more worker
processes — isn't available the same way; if a single instance's background
task throughput becomes the bottleneck, that's the point to reconsider a
dedicated worker process (Celery, RQ, or similar) rather than before.

## 4. Storage backend

`services/storage.py`'s `StorageBackend` interface already has an
`S3CompatibleStorage` implementation behind the same interface as
`LocalFilesystemStorage` — switch `STORAGE_BACKEND=s3` (plus
`S3_BUCKET`/`S3_ENDPOINT_URL`/credentials) once local disk (or the Docker
volume backing it) becomes a constraint. No application code changes.

## 5. Bot verification and DNS load

FCrDNS lookups are already rate-limited (5 concurrent — see
`docs/bot-verification-guide.md`). If you're processing logs
with a very high volume of distinct claimed-bot IPs, the DNS cache TTL
(`dns_cache_hours`, default 24h) is the main lever — raising it trades
verification freshness for fewer lookups.

## What NOT to do first

Don't reach for read replicas, sharding, or a different database engine
before the above — none of that addresses the actual bottleneck (query
shape against an unpartitioned table, or per-row insert overhead) that will
show up first at realistic personal-project scale.
