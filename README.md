# CrawlScope

CrawlScope is an SEO log-file analyzer. Upload server access logs, and it
parses them, identifies search-engine and AI-crawler traffic, verifies bots
against real DNS records, and turns the result into dashboards, reports, a
prioritized issue list, and CSV exports — all backed by real parsed data in
PostgreSQL.

Built for **personal/local use**: there's no sign-up screen. The app
auto-authenticates a single local account the first time it loads (see
[`docs/known-limitations.md`](docs/known-limitations.md)) and drops you
straight into project creation.

## Getting it running — pick one

**Option A: Free hosting (recommended, no Docker/local setup at all)**

Deploy for free on Vercel + Render + Neon in about 15 minutes — see
[`docs/free-hosting-guide.md`](docs/free-hosting-guide.md).

**Option B: Local with Docker**

```bash
git clone <this repo>
cd crawlscope
cp .env.example .env
docker compose up --build
```

Then open **http://localhost:3000**. First run: create a project, point it at
your site's domain, and upload one of the files in `/sample-data` to see it
work end to end (`apache-combined.txt` is the easiest one to start with).

The API is at **http://localhost:8000/api/v1**, with interactive docs at
**http://localhost:8000/api/v1/docs**.

## Architecture

```
/frontend        Next.js 14 (App Router) + TypeScript + Tailwind + TanStack Query/Table + Recharts
/backend         FastAPI + SQLAlchemy 2.0 + Alembic + Polars/streaming parsers
/infrastructure  (reserved for nginx/CI configs — not needed for local dev)
/docs            architecture, guides, and limitations — start with docs/implementation-plan.md
/sample-data     realistic sample logs, sitemaps, and robots.txt for testing
```

Background work (parsing, bot verification, sitemap fetching, issue
detection, exports) runs as FastAPI background tasks in the same process,
with a lightweight in-process scheduler (APScheduler) for the few periodic
jobs — no separate worker process, no Redis. This was a deliberate
simplification to make free hosting straightforward; see
`docs/implementation-plan.md`'s decision table for the original Celery/Redis
design and why it was dropped.

See [`docs/implementation-plan.md`](docs/implementation-plan.md) for the full
architecture and key technical decisions, and
[`docs/known-limitations.md`](docs/known-limitations.md) for an honest list
of what hasn't been verified against a live stack and why.

## Commands

All backend commands assume `cd backend` first (or run inside the container
with `docker compose exec backend <cmd>`); frontend commands assume `cd frontend`.

| Task | Command |
|---|---|
| Start the whole stack (Docker) | `docker compose up --build` |
| Start in the background | `docker compose up -d --build` |
| Stop the stack | `docker compose down` |
| Stop and wipe all data (Postgres volume too) | `docker compose down -v` |
| Run migrations | `docker compose exec backend alembic upgrade head` |
| Create a new migration | `docker compose exec backend alembic revision --autogenerate -m "..."` |
| Seed sample data | Upload a file from `/sample-data` through the UI, or `POST` it via the API — see `docs/upload-and-parsing-guide.md` |
| Reset the local database | `docker compose down -v && docker compose up --build` |
| Backend tests (unit, no DB needed) | `pip install -r requirements.txt && pytest tests/unit -v` |
| Backend tests (integration, needs Postgres) | see `backend/tests/integration/README.md` |
| Backend lint | `ruff check app tests` |
| Backend type check | `mypy app --ignore-missing-imports` |
| Frontend tests | `npm install && npm run test` |
| Frontend E2E tests (needs full stack running) | `npm run e2e` |
| Frontend lint | `npm run lint` |
| Frontend type check | `npm run typecheck` |
| Frontend production build | `npm run build` |

## Documentation index

- [`docs/free-hosting-guide.md`](docs/free-hosting-guide.md) — deploy for free, no Docker needed
- [`docs/implementation-plan.md`](docs/implementation-plan.md) — architecture, DB models, API contract, key decisions
- [`docs/database-schema.md`](docs/database-schema.md) — all 20 tables and their indexes
- [`docs/supported-log-formats.md`](docs/supported-log-formats.md) — Apache/Nginx/CSV/Cloudflare formats and how detection works
- [`docs/custom-mapping-guide.md`](docs/custom-mapping-guide.md) — mapping an unrecognized log format
- [`docs/crawler-definitions-guide.md`](docs/crawler-definitions-guide.md) — how bot classification works and how to add a crawler
- [`docs/bot-verification-guide.md`](docs/bot-verification-guide.md) — forward-confirmed reverse DNS explained
- [`docs/sitemap-guide.md`](docs/sitemap-guide.md) — importing and comparing sitemaps
- [`docs/crawl-waste-formula.md`](docs/crawl-waste-formula.md) — the exact, transparent waste-estimate formula
- [`docs/issue-rules-guide.md`](docs/issue-rules-guide.md) — how the issue-detection engine works
- [`docs/upload-and-parsing-guide.md`](docs/upload-and-parsing-guide.md) — the upload → detect → parse pipeline
- [`docs/api-overview.md`](docs/api-overview.md) — REST API conventions and endpoint groups
- [`docs/security-considerations.md`](docs/security-considerations.md)
- [`docs/scaling-recommendations.md`](docs/scaling-recommendations.md)
- [`docs/deployment-guide.md`](docs/deployment-guide.md)
- [`docs/known-limitations.md`](docs/known-limitations.md) — read this one
- [`docs/feature-checklist.md`](docs/feature-checklist.md) — spec acceptance criteria, item by item

## A note on how this was built

This project could not run `docker compose up` inside the sandbox it was
built in (no nested virtualization available — see
`docs/known-limitations.md` for the full explanation). Every piece was still
validated as thoroughly as the environment allowed: 69 backend unit tests
pass, mypy and ruff are clean across all 71 backend source files, the FastAPI
app was loaded in-process to confirm all 53 routes wire up correctly, all 20
tables were compiled to real PostgreSQL DDL, bot verification and sitemap
fetching were tested live against real Googlebot/Bingbot DNS records and
google.com's actual sitemap, and the frontend was built, type-checked,
linted, unit-tested (19 tests), and rendered live in a browser. What's
genuinely unverified is the full `docker compose up` path itself (or a full
free-hosting deploy) and anything that only shows up when every piece talks
to every other piece at once — run it once yourself before relying on this
in anger, and see `docs/known-limitations.md` for the specifics.
