# Security considerations

## Read this before deploying anywhere other than your own machine

CrawlScope was built for **personal, local use** (see
`docs/known-limitations.md`) and has a specific consequence of that: the
frontend auto-creates and signs in a fixed local account
(`local@crawlscope.local` / a hardcoded password, in
`frontend/src/lib/auth-context.tsx`) instead of showing a login screen. This
is fine on `localhost` where nothing else can reach the API. **It is not
safe to expose port 8000 (or the frontend) to the internet or an untrusted
network as-is** — anyone who can reach the API can log in as that account
with the hardcoded password. Before any shared/hosted deployment: reinstate
a real login screen, remove the hardcoded credentials, and put the API
behind a network boundary (VPN, reverse proxy with auth, or at minimum a
firewall rule limiting source IPs).

## What is implemented

- **File-extension allow-list** (`.txt`, `.log`, `.gz`, `.csv`) enforced
  server-side, not just in the frontend's `accept` attribute.
- **Streaming size limits**: uploads are capped at `MAX_UPLOAD_BYTES` (2GB)
  *during* the stream (can't be bypassed by a spoofed `Content-Length`), and
  gzip decompression is capped at `MAX_DECOMPRESSED_BYTES` (8GB) to stop a
  small compressed file expanding into a denial-of-service — see
  `services/decompression.py`.
- **Path-traversal protection**: `LocalFilesystemStorage._resolve()`
  rejects any storage key that would resolve outside its base directory.
- **SQL injection**: not applicable in the traditional sense — every query
  goes through SQLAlchemy's Core/ORM query builder with bound parameters;
  no string-formatted SQL exists anywhere in the codebase. The one
  regex-based filter (`url_regex`) uses PostgreSQL's `~` operator via
  SQLAlchemy's `.op("~")`, still parameterized.
- **CSV formula injection**: every export cell is passed through
  `csv_safe_cell()` (`services/export_service.py`), which prefixes any value
  starting with `=`, `+`, `-`, `@`, tab, or CR with a `'` so Excel/Sheets
  treat it as literal text instead of evaluating it as a formula. Verified
  by `tests/unit/test_export_service.py`.
- **Rate limiting**: `slowapi` (in-memory — no Redis dependency, see
  `docs/known-limitations.md` for why), 100 req/min default, 5/min on
  `/auth/*`. Note this means limits reset if the process restarts and don't
  share state across multiple instances — a non-issue at single-instance
  personal-use scale, worth revisiting if that changes.
- **Raw log-line display**: the log explorer's raw-event detail panel
  renders `raw_log_line` (attacker-influenced content, since it's literally
  a request an attacker's crawler sent) as React text content — never via
  `dangerouslySetInnerHTML` — so React's automatic escaping applies. No
  admin/user ever has raw log content rendered as HTML.
- **DNS lookup timeouts**: FCrDNS verification lookups have a 3s timeout and
  2 retries (`services/bot_verification.py`) so a slow/unresponsive
  nameserver can't hang a background task indefinitely.
- **Tenant isolation**: every project-scoped query goes through
  `require_project_access()`/`require_org_member()` (`app/deps.py`), which
  checks organization membership before returning or modifying anything.
  Covered by `tests/integration/test_tenant_isolation.py` (5 tests: cross-org
  read, cross-org write, cross-org list, cross-org upload access, and a
  nonexistent-ID probe that must 403/404 rather than 500).
- **Secrets**: `JWT_SECRET` and all connection strings come from environment
  variables (`.env`, gitignored); `.env.example` ships with a clearly-marked
  placeholder secret and a comment to generate a real one
  (`openssl rand -hex 32`) for anything beyond local dev.
- **Never executes uploaded content**: log files, sitemaps, and robots.txt
  are only ever parsed as text/XML data, never as code, never `eval`'d,
  never passed to a shell.

## Known gaps

- **XML parsing** (`services/sitemap_service.py`) uses the standard
  library's `xml.etree.ElementTree`. It doesn't resolve external entities
  (no SSRF/file-read risk from a malicious sitemap), but isn't hardened
  against internal entity-expansion ("billion laughs") the way a
  `defusedxml`-based parser would be. Mitigated by a hard size cap
  (`MAX_SITEMAP_BYTES`, 50MB) on fetched/uploaded content rather than a
  DTD-aware parser — sitemaps have no legitimate use for DTDs at all, so a
  belt-and-suspenders `defusedxml` swap would be a cheap follow-up if this
  ever handles untrusted sitemap sources.
- **JWT storage**: the access token lives in `localStorage`
  (`frontend/src/lib/api-client.ts`), which is vulnerable to token theft via
  XSS. This was a deliberate MVP simplification (documented in
  `docs/implementation-plan.md`'s decision table) — production deployment
  should move to an httpOnly-cookie + same-site BFF proxy pattern. No
  refresh-token rotation is implemented; the 15-minute access token simply
  expires and the app re-authenticates via the same auto-login flow.
- **Next.js 14.2.35** has several disclosed CVEs (`npm audit`) that are
  fixed only in Next 15/16, not backported to the 14.x line — mostly
  Server-Components/cache-poisoning edge cases that matter for multi-tenant
  hosted deployments more than a local single-user app. Not upgraded here
  because Next 16 has breaking API changes that would have required
  re-verifying every one of the ~23 pages already built and tested; the risk
  is judged acceptable for local use but **should be addressed before any
  internet-facing deployment**.
- No CAPTCHA/bot-detection on the (currently nonexistent, auto-bypassed)
  auth endpoints — irrelevant for local use, relevant again if you reinstate
  real login.
