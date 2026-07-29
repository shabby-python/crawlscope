# Database schema

All tables live in one PostgreSQL database (`crawlscope`), defined as
SQLAlchemy 2.0 models under `backend/app/models/` and created by the single
bootstrap migration `backend/alembic/versions/0001_initial_schema.py`.

## Tables

| Table | File | Purpose |
|---|---|---|
| `users` | `models/core.py` | Login accounts (auto-managed local account only, see known-limitations) |
| `organizations` | `models/core.py` | Top-level tenant grouping |
| `organization_members` | `models/core.py` | User↔organization role (`owner`/`admin`/`member`) |
| `projects` | `models/core.py` | One website being analyzed |
| `project_settings` | `models/core.py` | Per-project normalization rules, crawl-waste weights, thresholds, retention |
| `uploads` | `models/uploads.py` | A logical upload batch (can hold multiple files) |
| `upload_files` | `models/uploads.py` | One uploaded file: checksum, detected/confirmed format, status |
| `parsing_jobs` | `models/uploads.py` | Progress/results of parsing one `upload_file` |
| `custom_log_mappings` | `models/uploads.py` | Saved field-position mapping for a non-standard log format |
| `log_events` | `models/events.py` | One normalized HTTP request — the core fact table |
| `crawler_definitions` | `models/events.py` | Admin-visible mirror of `data/crawler_definitions.yaml` |
| `bot_verifications` | `models/events.py` | Cached FCrDNS verification result per (project, IP, claimed crawler) |
| `sitemap_imports` | `models/sitemap_robots.py` | One sitemap/sitemap-index import |
| `sitemap_urls` | `models/sitemap_robots.py` | Each URL from a sitemap, joined against crawl history |
| `robots_imports` | `models/sitemap_robots.py` | Parsed robots.txt rules |
| `saved_filters` | `models/analysis.py` | Named, reusable filter presets |
| `issue_rules` | `models/analysis.py` | Per-project overrides for issue severity/enabled state (global defaults have `project_id IS NULL`) |
| `detected_issues` | `models/analysis.py` | Output of the issue-detection engine |
| `exports` | `models/analysis.py` | CSV export job status + storage location |
| `audit_logs` | `models/analysis.py` | Record of sensitive actions (currently: project-data deletion) |

## Indexes

Per the spec's required index list, all present on `log_events`:
`(project_id, timestamp_utc)`, `(project_id, normalized_url)`,
`(project_id, crawler_family)`, `(project_id, crawler_category)`,
`(project_id, status_code)`, `(project_id, client_ip)`, plus a standalone
index on `upload_id` and on `bot_verification_status`. `sitemap_urls` has an
index on `project_id` used for the "never crawled" query
(`last_crawled_at IS NULL`).

## Partitioning (documented, not implemented)

For a project exceeding roughly 50M `log_events` rows, convert the table to
a PostgreSQL **declarative range partition on `timestamp_utc`** (monthly
partitions), using `pg_partman` for automated partition creation and
retention-based dropping. This is deliberately *not* done in the MVP schema
because:

- It changes the primary key shape (partitioned tables must include the
  partition key in every unique constraint), which is a breaking migration.
- At the scale this project is built for (personal/local use, see
  `docs/known-limitations.md`), a single unpartitioned table with the
  indexes above is both simpler and fast enough.

If you outgrow this: add the partitioning migration before you need it, not
after query latency becomes a problem — converting a live, populated table
to partitioned requires a full data rewrite either way, so there's no
advantage to waiting.
