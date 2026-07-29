# Crawl-waste formula

**This is an estimate, not a proven fact.** A log file can show a bot
requested a parameterized URL twice, but it can't prove that request was
"wasted" in any absolute sense — that judgment depends on your site's
architecture and intent. Every waste number in the product is labeled as an
estimate for this reason (see `services/crawl_waste.py`'s module docstring
and every API response that includes one).

## The formula

```
estimated_wasted_requests =
      w_tracking          × requests on tracking-parameter URLs
    + w_faceted            × requests on faceted-navigation-parameter URLs
    + w_pagination         × requests on pagination-parameter URLs
    + w_internal_search    × requests on internal-search URLs
    + w_session            × requests on session-identifier URLs
    + w_repeated_redirect  × bot requests hitting a URL that 3xx'd more than once
    + w_repeated_error     × bot requests hitting a URL that 4xx/5xx'd more than once
    + w_duplicate_variant  × requests whose raw path needed normalization (case/slash/encoding differences)
    + w_robots_blocked     × bot requests on a robots.txt-disallowed path

estimated_waste_percentage = min(100, 100 × estimated_wasted_requests / total_bot_requests)
```

Every `w_*` is a **per-project weight** (`ProjectSettings.crawl_waste_rules`,
editable on the Settings page), defaulting to `1.0` ("count fully") except
`pagination` at `0.5` (pagination is often legitimate and shouldn't count as
fully wasteful by default). Set a weight to `0` to exclude that category
entirely for a site where it doesn't apply.

## Category definitions

| Category | Detected by |
|---|---|
| Tracking parameters | Query param name in the project's `tracking_parameters` list (default: `utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content`, `gclid`, `fbclid`, `msclkid`) |
| Faceted navigation | Query param in `{color, size, brand, filter, facet, attr}` or a sort param (`sort`, `order`, `orderby`, `sort_by`) |
| Pagination | Query param in `{page, p, offset, start}` |
| Internal search | Query param in `{q, query, search, s}` |
| Session identifiers | Query param in `{sessionid, session_id, sid, phpsessid, jsessionid}` |
| Repeated redirects | `(normalized_url, status_code)` pair in the 3xx range with `COUNT(*) > 1` |
| Repeated errors | Same, for the 4xx/5xx range |
| Duplicate URL variants | `raw_path != normalized_path` — the request needed case-folding, duplicate-slash collapsing, or percent-decoding to reach its canonical form, meaning the bot hit a non-canonical URL that already existed in canonical form |
| Robots-blocked | The request's path matches a `Disallow` rule in the most recently imported `robots.txt` for that crawler's user-agent (or `*`) — see `services/robots_service.py::path_is_disallowed` |

A single request can match more than one category (e.g. a tracking-parameter
URL that also 404s) — the categories aren't mutually exclusive, so the
weighted sum can exceed the raw bot-request count on a badly-affected site.
That's intentional: it reflects overlapping problems on the same requests.
The reported percentage is capped at 100 regardless.

## Not currently modeled

The source spec also lists HTTP/HTTPS duplicates, hostname variants, and
uppercase/lowercase URL variants as waste categories. These are folded into
"duplicate variant" via the same `raw_path != normalized_path` signal where
detectable, but a full account requires comparing the request's `Host`
header against the canonical hostname — which the Apache/Nginx Combined Log
Format parsers don't capture (`host` is only populated when a CSV/Cloudflare
export or a custom mapping includes it). Low-value file-type detection
(images, fonts, etc.) is also not implemented as a separate category; it's
a reasonable follow-up if you extend `crawl_waste_rules`.
