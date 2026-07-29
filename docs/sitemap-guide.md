# Sitemap guide

## Importing

Two ways in, both on the Sitemaps page:

- **Upload a file** (`POST /projects/{id}/sitemaps/upload`) — parsed
  synchronously since the content is already local; supports both a plain
  `<urlset>` sitemap and a `<sitemapindex>` (nested sitemaps referenced by
  `<loc>` are fetched and expanded, up to 3 levels deep, `MAX_NESTED_DEPTH`
  in `sitemap_service.py`).
- **Import from URL** (`POST /projects/{id}/sitemaps/fetch`) — runs as a
  background task (`tasks_sitemap.import_from_url`), since fetching a remote
  URL can be slow or fail and must never block the request. Poll `GET
  /projects/{id}/sitemaps` for the new row.

Every sitemap URL is stored both **raw** (`raw_url`, exactly as written in
the XML) and **normalized** (`normalized_url`, using the project's URL
normalization settings — see `services/url_normalization.py`) — normalized
is what's joined against crawl history; raw is preserved for display and
re-export.

## Comparison report

`GET /projects/{id}/sitemaps/comparison` (rendered on the Sitemaps page)
returns, for the project's full set of imported sitemap URLs:

- **Crawled** vs **never crawled** (`crawl_count == 0`)
- **Not crawled recently** (`last_crawled_at` older than `stale_days`,
  default 30 — a URL that *was* crawled once six months ago but hasn't been
  since is a different problem than one that's never been touched)
- **Returning errors** (`last_status_code >= 400`)
- **Crawled but not in the sitemap** — the reverse direction: URLs bots are
  actively visiting that your sitemap doesn't mention at all

## Freshness

Sitemap crawl stats (`last_crawled_at`, `crawl_count`,
`most_frequent_crawler`, `last_status_code`) are recomputed
(`refresh_crawl_stats` in `sitemap_service.py`) both right after an import
and automatically at the end of every successful log-parsing job — so
uploading a new week of logs updates sitemap coverage without a manual
re-sync.

## A note on "crawled"

"Crawled" here means present in `log_events` with `claimed_bot = true` — it
reflects what your uploaded logs show, for whatever date range they cover.
It is not a live crawl-status check against Google Search Console; treat it
as "did any bot request this URL in the log window you uploaded", which is
exactly what it is.
