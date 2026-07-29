# Issue-detection engine guide

Issue rules live entirely in `backend/app/services/issue_engine.py` — one
`rule_*` function per issue type, each independent, each querying the
database itself and returning zero or more issue dicts. The function that
runs them (`tasks_issues.detect_issues_for_project`) doesn't know the
rule list beyond importing `RULES`; adding a rule means writing one function
and adding it to that list — nothing else changes.

## When rules run

- Automatically after every parsing job finishes.
- On a 6-hour scheduled sweep (`app/scheduler.py`, running
  `tasks_anomaly.recompute_all_projects` in-process) so
  issues surface even between uploads (e.g. a sitemap URL crossing the
  "not crawled recently" threshold).
- Manually via **Recompute now** on the Issues page (`POST
  /projects/{id}/issues/recompute`).

Re-running a rule updates the existing open `detected_issues` row for that
`issue_type` (refreshing `last_detected_at`, evidence, and affected counts)
rather than creating a duplicate — matching on `(project_id, issue_type,
status IN (open, investigating))`.

## Implemented rules (9 of the 14 in the source spec)

| Rule | Trigger |
|---|---|
| `search_crawler_activity_dropped` | Anomaly detector flags a *drop* in daily search-engine bot requests (see `anomaly-detection` below) |
| `increase_in_5xx_responses` | Anomaly detector flags an *increase* in daily 5xx responses to bots |
| `response_time_increased` | Anomaly detector flags an *increase* in average response time to bots |
| `verified_bot_percentage_declined` | Anomaly detector flags a *drop* in the daily verified/claimed-bot ratio |
| `fake_googlebot_traffic` | Any IP has a `bot_verifications` row with `status = failed` and a claimed crawler name starting with "Googlebot" |
| `sitemap_urls_never_crawled` | Count of sitemap URLs with `last_crawled_at IS NULL` > 0 |
| `sitemap_urls_return_errors` | Count of sitemap URLs with `last_status_code >= 400` > 0 |
| `bots_repeatedly_crawl_redirects` / `bots_repeatedly_crawl_404s` | From the crawl-waste breakdown's `repeated_redirect`/`repeated_error` counts, threshold > 20 |
| `high_crawl_volume_on_parameter_urls` | Faceted+pagination+search+session parameter requests exceed 25% of total bot requests |

**Not implemented** (documented gap, not a silent omission): Googlebot
smartphone-specific decline, crawl-activity shift toward low-value
directories, and new-unknown-crawler-consuming-resources. These follow the
same pattern as the implemented rules and would be straightforward
additions — they were deprioritized under time constraints in favor of
breadth across every other required feature area (see
`docs/known-limitations.md`).

## Severity, confidence, status

Each issue carries `severity` (`critical`/`high`/`medium`/`low`/
`informational`), a `confidence` label, `supporting_evidence` (the exact
numbers/formula that triggered it — never a black box), an affected-URL and
affected-request estimate, and a user-settable `status`
(`open`/`investigating`/`resolved`/`ignored`) plus free-text `user_notes`,
editable from the Issues page.

## Anomaly detection

Four of the nine rules above are driven by
`services/anomaly_detection.py` — rolling mean/stddev z-score plus median
absolute deviation (MAD), never a black-box ML model. See that module's
docstring, or the dashboard/issue evidence itself, for the exact formula
behind any specific flagged anomaly.
