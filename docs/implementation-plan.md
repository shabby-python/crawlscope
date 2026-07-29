# CrawlScope — Implementation Plan

> **Addendum (post-MVP)**: this document describes the architecture as
> originally designed and built, including Celery + Redis for background
> jobs. That was later replaced with FastAPI `BackgroundTasks` + an
> in-process scheduler (APScheduler) to make free-tier hosting simple (see
> `docs/free-hosting-guide.md` and `docs/known-limitations.md`) — kept
> here rather than rewritten, since the reasoning for the *original* choice
> (documented in the decision table below) is still worth having on record,
> and every other decision in this document is unchanged and still accurate.

## 1. Product summary

CrawlScope is an SEO log-file analyzer. A user creates a project for a website,
uploads server access logs, the system parses them asynchronously, classifies
crawler/bot traffic, and produces dashboards, reports, issues, and CSV exports —
all backed by real parsed data in PostgreSQL, never fabricated in the frontend.

## 2. Architecture

```
                 ┌──────────────┐        ┌──────────────────┐
  Browser  ───▶  │  Next.js 14  │  REST  │     FastAPI       │
                 │  App Router  │◀──────▶│  (backend/app)    │
                 └──────────────┘        └────────┬──────────┘
                                                   │
                              ┌────────────────────┼───────────────────┐
                              ▼                    ▼                   ▼
                       ┌────────────┐       ┌────────────┐      ┌────────────┐
                       │ PostgreSQL │       │   Redis    │      │  Storage   │
                       │  (SQLAlchemy│      │ (broker +  │      │ (local fs, │
                       │  + Alembic) │      │  cache +   │      │ S3-ready   │
                       └────────────┘       │  rate-lim) │      │  interface)│
                                             └─────┬──────┘      └────────────┘
                                                   │
                                          ┌────────▼─────────┐
                                          │  Celery workers   │
                                          │  - parse_upload    │
                                          │  - verify_bot      │
                                          │  - import_sitemap  │
                                          │  - detect_issues   │
                                          │  - detect_anomalies│
                                          │  - build_export    │
                                          └────────────────────┘
```

Monorepo layout:
```
/frontend        Next.js 14 (App Router) + TS + Tailwind + shadcn/ui + TanStack Query/Table + Recharts
/backend         FastAPI + SQLAlchemy 2.0 + Alembic + Pydantic v2 + Celery + Polars
/infrastructure  docker-compose.yml, Dockerfiles, nginx (optional), CI workflow
/docs            this plan + all guides required by the spec
/sample-data     realistic sample logs, sitemaps, robots.txt
```

## 3. Key technical decisions (resolving ambiguity in the source spec)

| Decision point | Choice | Reason |
|---|---|---|
| Job queue | **Celery** (Redis broker + result backend) | Native periodic tasks (celery beat) needed for DNS cache expiry, anomaly/issue recompute jobs; RQ lacks first-class scheduling. |
| Auth | **JWT** access token (15 min), `Authorization: Bearer` header, stored client-side in `localStorage` via a React context | Simplest reliable implementation for a separate-origin SPA + API in dev. **Trade-off documented**: this is vulnerable to token theft via XSS; production deployment should move to an httpOnly-cookie + same-site BFF proxy (see `docs/security-considerations.md`). Refresh-token rotation is left as a documented post-MVP item — MVP re-prompts login after 15 minutes. |
| Password hashing | bcrypt via passlib | Industry standard, no extra infra. |
| Max upload size | 2 GB/file (configurable via `MAX_UPLOAD_BYTES`) | Matches acceptance criteria; enforced both client-side and server-side. |
| Gzip bomb protection | Stream-decompress with a hard **decompressed-size cap** (default 8 GB, project-configurable) and abort if exceeded | Concrete implementation of "safe decompression limits." |
| Backend tests | **pytest** + pytest-asyncio + httpx AsyncClient | Standard FastAPI testing stack. |
| Frontend tests | **Vitest** + React Testing Library | Fast, native ESM, works with Next.js 14. |
| E2E | **Playwright** | Explicitly requested. |
| Rate limiting | **slowapi** (Redis-backed) — 100 req/min general, 5/min on auth endpoints | Concrete numeric default. |
| Accessibility target | **WCAG 2.1 AA** | Concrete standard for "accessible". |
| CI | GitHub Actions workflow running lint + typecheck + backend/frontend tests | Not explicitly requested but required to make "run linting/type checking" commands meaningful in a team setting; kept minimal. |
| Storage | `StorageBackend` interface with `LocalFilesystemStorage` now; `S3CompatibleStorage` stubbed against the same interface (boto3), selected via `STORAGE_BACKEND` env var | Matches "local now, S3-ready later" requirement without building unused cloud code paths. |
| DNS verification | `dnspython` for reverse + forward lookups, 3s timeout, 2 retries, Redis cache (default 24h TTL, project-configurable), rate-limited to 5 concurrent lookups | Concrete FCrDNS implementation per spec. |

## 4. Database schema (PostgreSQL, SQLAlchemy models in `backend/app/models/`)

Core tables (see spec list — all 20 implemented): `users`, `organizations`,
`organization_members`, `projects`, `project_settings`, `uploads`,
`upload_files`, `parsing_jobs`, `custom_log_mappings`, `log_events`,
`crawler_definitions`, `bot_verifications`, `sitemap_imports`, `sitemap_urls`,
`robots_imports`, `saved_filters`, `issue_rules`, `detected_issues`,
`exports`, `audit_logs`.

Indexes: composite `(project_id, timestamp_utc)`, `(project_id, normalized_url)`,
`(project_id, crawler_family)`, `(project_id, crawler_category)`,
`(project_id, status_code)`, `(project_id, client_ip)`, `upload_id`,
`bot_verification_status`, plus a partial index on `sitemap_urls.last_crawled_at
IS NULL` for the "never crawled" report.

**Partitioning strategy (documented, not implemented in MVP):** for projects
exceeding ~50M rows, convert `log_events` to a PostgreSQL declarative range
partition on `timestamp_utc` (monthly partitions), with a per-project
sub-partition by `project_id` hash if a single project dominates volume.
`pg_partman` recommended for automated partition creation/retention. This is
documented in `docs/scaling-recommendations.md` and left as a post-MVP
migration since it changes primary-key shape (must include partition key).

## 5. API contract

Versioned REST API under `/api/v1`, consistent envelope:
```json
{ "data": ..., "meta": { "page": 1, "page_size": 50, "total": 1234 } }
```
Errors:
```json
{ "error": { "code": "VALIDATION_ERROR", "message": "...", "details": {...} } }
```
OpenAPI docs auto-generated by FastAPI at `/api/v1/docs`.

Endpoint groups (implemented across phases 2–4): auth, organizations, projects,
project-settings, uploads, upload-files, format-detection, custom-mappings,
parsing-jobs, dashboard/metrics, dashboard/charts, log-events, url-reports,
directory-reports, crawler-reports, verification, status-code-reports,
response-time-reports, query-parameter-reports, crawl-waste, sitemaps,
robots, issues, saved-filters, exports, health/ready/live.

## 6. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Full spec is multi-week scope for one engineering pass | Build phases in priority order (core upload→parse→dashboard spine first); every shipped piece is real/working, not mocked; remaining gaps tracked explicitly in `docs/known-limitations.md` rather than silently skipped. |
| 2GB file / 10M row processing must not OOM | Streaming line-iteration (never `.readlines()` on the whole file), Polars chunked `read_csv`/manual line-batch parsing in batches of 50k rows, batched `COPY`-style inserts. |
| FCrDNS lookups can hang or exhaust workers | 3s socket timeout, 2 retries, dedicated low-concurrency Celery queue (`verification`), Redis result cache. |
| Sandboxed/offline environments can't reach DNS/HTTP for verification or sitemap fetch | Verification and sitemap-URL fetch degrade to `lookup_error` / stored-error state with a clear UI message rather than hanging; local file upload for sitemap/robots always available as a fallback. |
| Frontend must never compute headline metrics itself | All dashboard numbers come from backend aggregation endpoints (SQL `GROUP BY` / materialized views), frontend only renders. |

## 7. Precomputation strategy (documented tradeoff)

Dashboard cards/charts read from **materialized views** refreshed after each
completed parsing job (`project_daily_summary`, `project_crawler_summary`),
not live `COUNT()` scans, once event volume passes a threshold. For MVP scale
(<2M rows) live aggregation queries are fast enough and simpler to keep
correct; the materialized-view refresh is implemented but documented as the
first thing to convert to incremental/streaming aggregation if a project
exceeds ~10M events (recompute cost grows with table size).

## 8. Phase execution order

1. Planning (this document) — done
2. Foundation: Docker Compose, Postgres, Redis, FastAPI, Next.js, auth, orgs, projects, health checks
3. Upload & parsing: adapters, custom mapping, gz, Celery jobs, progress, tests
4. SEO analysis: normalization, classification, verification, reports, sitemap/robots, crawl-waste, issues, anomalies
5. Frontend: all required pages/charts/tables/filters
6. Testing & quality
7. Sample data, docs, finalization

Each phase leaves the app runnable via `docker compose up --build`.
