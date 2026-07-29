# Deployment guide

## Free hosting (recommended)

See [`docs/free-hosting-guide.md`](free-hosting-guide.md) — Vercel +
Render + Neon, no Docker, no servers to manage.

## Local with Docker

```bash
cp .env.example .env
docker compose up --build
```

That's it — `docker compose up` starts Postgres, the FastAPI backend (runs
`alembic upgrade head` before `uvicorn` starts, so the schema is always
current — its background tasks and scheduled jobs, like DNS-cache expiry and
periodic issue recomputation, run in-process, no separate worker needed),
and the Next.js dev server.

## Before deploying anywhere else

Read `docs/security-considerations.md` in full first — the auto-login
local account and the localStorage JWT storage are both fine on
`localhost` and **not** fine on a network anyone else can reach.

If you do deploy beyond your own machine, at minimum:

1. **Reinstate real authentication.** Remove the hardcoded local-account
   auto-login in `frontend/src/lib/auth-context.tsx`; bring back a login
   screen (the backend's `/auth/register` and `/auth/login` endpoints are
   untouched and ready — only the frontend gate was removed).
2. **Generate a real `JWT_SECRET`** (`openssl rand -hex 32`) — never use the
   placeholder from `.env.example`.
3. **Set `STORAGE_BACKEND=s3`** (or another durable, backed-up store) rather
   than the local Docker volume, unless you're comfortable losing uploaded
   files on host loss.
4. **Put the API behind TLS** and a reverse proxy (nginx, Caddy, or your
   platform's load balancer) — nothing in this stack terminates TLS itself.
5. **Upgrade Next.js** past 14.2.35 (see `docs/security-considerations.md`
   for the specific CVE list) — this needs re-verification against the
   Next 16 API surface, which wasn't done here.
6. **Set `ENVIRONMENT=production` and `DEBUG=false`** in `.env`.
7. **Review rate limits** (`RATE_LIMIT_DEFAULT`/`RATE_LIMIT_AUTH`) for your
   expected traffic.
8. **Set real per-project retention** (`raw_file_retention_days`,
   `parsed_event_retention_days`, `export_retention_days` — currently
   defaults, not enforced by an automated purge job; only `expire_stale_cache`
   and `purge_expired_exports` run on a schedule today (`app/scheduler.py`).
   A retention-sweep job following the same pattern would be the next
   addition if this matters for your deployment).

## Container images

`backend/Dockerfile` and `frontend/Dockerfile` are both single-stage dev
images (the backend runs `uvicorn --reload`; the frontend runs `npm run
dev`). For a real deployment, build production images instead: a multi-stage
backend build without `--reload`, and `next build && next start` (or `output:
"standalone"`, already set in `next.config.mjs`) for the frontend — neither
was done here since it wasn't verifiable without a running Docker daemon in
the build environment (see `docs/known-limitations.md`), and `npm run build`
was confirmed to succeed locally as the closest available proxy for
production-build correctness.

## Scaling beyond a single host

See `docs/scaling-recommendations.md`.
