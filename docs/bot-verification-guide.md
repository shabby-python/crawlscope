# Bot verification guide

A `User-Agent` string is just text anyone can send — "claims to be
Googlebot" and "is Googlebot" are different things. CrawlScope verifies the
difference with **forward-confirmed reverse DNS (FCrDNS)**, the same method
Google documents for verifying its own crawler.

## The algorithm (`backend/app/services/bot_verification.py`)

1. **Reverse-resolve** the client IP to a hostname (PTR record).
2. Check the hostname ends with an **allowed suffix** for the claimed
   crawler (e.g. `.googlebot.com` for any Googlebot variant — see each
   crawler's `allowed_reverse_dns_suffixes` in
   [crawler-definitions-guide.md](crawler-definitions-guide.md)). A hostname
   under an unrelated domain means the UA is spoofed — stop here, `failed`.
3. **Forward-resolve** that hostname back to an IP (A record).
4. Confirm the **original IP appears** in the forward result. This is the
   "confirmed" half: without it, an attacker who controls reverse DNS for
   some IP range (which is easier to get than you'd think — many hosting
   providers let you set arbitrary PTR records) could claim any hostname
   they like. Forward DNS control for `*.googlebot.com` specifically is a
   much higher bar.

Only crawlers with `verification_supported: true` in the YAML are ever
looked up — for a crawler with no published verification method (most SEO
tools and AI crawlers), a request just gets `bot_verification_status:
not_applicable` and is never queued for a DNS lookup.

## Statuses

| Status | Meaning |
|---|---|
| `verified` | Reverse DNS hostname matched an allowed suffix, and forward DNS confirmed the IP |
| `failed` | Either the reverse hostname didn't match, or forward DNS didn't confirm — **this is the spoofing signal** |
| `pending` | Claimed a verification-supported crawler; lookup hasn't run yet |
| `not_applicable` | Not a bot, or a bot with no verification method |
| `lookup_error` | DNS lookup itself failed (timeout, no nameservers) — inconclusive, not evidence of spoofing |

## When it runs

Automatically, asynchronously, after every parsing job finishes
(`tasks_parsing.py` dispatches `tasks_verification.verify_pending_for_project`)
— it never blocks file parsing. You can also trigger it manually from the
Bot Verification page (`POST /projects/{id}/verification/run`).

## Rate limits, timeouts, caching

- Verification runs as a FastAPI background task (`app.scheduler`/
  `BackgroundTasks` — see `docs/known-limitations.md` for why this replaced
  a separate Celery worker), dispatched right after parsing finishes so it
  never blocks the upload request.
- Up to **5 concurrent lookups** per run (`ThreadPoolExecutor`,
  `MAX_CONCURRENT_LOOKUPS` in `tasks_verification.py`).
- Each lookup has a **3-second timeout with 2 retries**
  (`DNS_LOOKUP_TIMEOUT_SECONDS` / `DNS_LOOKUP_RETRIES` in `.env`).
- Results are **cached** per (project, IP, claimed crawler) in
  `bot_verifications`, expiring after `dns_cache_hours` (project setting,
  default 24h) — an hourly `expire_stale_cache` job (in-process scheduler,
  `app/scheduler.py`) prunes expired rows.

## Verified live, during development

This exact code was run against real DNS from the sandbox this project was
built in (see `docs/known-limitations.md` for why Docker itself wasn't
available there) — `66.249.66.1` correctly verified as Googlebot
(`crawl-66-249-66-1.googlebot.com`), `157.55.39.2` correctly verified as
Bingbot, and a TEST-NET-3 IP (`203.0.113.5`) claiming to be Googlebot
correctly came back `failed` (no PTR record at all). This wasn't testable
end-to-end through the UI/database, but the core FCrDNS logic is proven
correct against real-world data, not just unit-tested with mocks.
