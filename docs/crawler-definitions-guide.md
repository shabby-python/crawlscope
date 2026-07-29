# Crawler definitions guide

Every crawler CrawlScope recognizes is defined in one file:
`backend/app/data/crawler_definitions.yaml`. Classification logic
(`backend/app/services/crawler_classification.py`) loads and compiles it
once (`@lru_cache`), then matches a request's `User-Agent` string against
each definition's regex patterns **in file order** — the first match wins.

## Definition shape

```yaml
- name: Googlebot Desktop        # shown throughout the UI
  family: Googlebot              # groups related crawler_name variants (used for "requests by family" charts)
  category: search_engine        # search_engine | ai_crawler | seo_crawler | social_preview | monitoring_bot | unknown_bot
  device_type: desktop           # or smartphone, or null
  verification_supported: true   # whether FCrDNS verification applies (see bot-verification-guide.md)
  allowed_reverse_dns_suffixes: [".googlebot.com", ".google.com"]
  user_agent_patterns: ["Googlebot/2\\.1;", "Googlebot \\("]
```

`user_agent_patterns` are Python regexes (case-insensitive), checked with
`.search()` — any pattern matching anywhere in the UA string is a hit.

## Coverage

Google (8 variants: Smartphone, Desktop, Image, Video, GoogleOther, AdsBot,
Storebot, Google-InspectionTool), Bingbot, BingPreview, Applebot, YandexBot,
Baiduspider, DuckDuckBot, GPTBot family (GPTBot, ChatGPT-User,
OAI-SearchBot), ClaudeBot, PerplexityBot, CommonCrawl, AhrefsBot,
SemrushBot, MJ12bot, DotBot, Screaming Frog, Sitebulb, social-preview bots
(Facebook, Twitter, LinkedIn, Slack), monitoring bots (UptimeRobot,
Pingdom), and a generic "Unknown Bot" catch-all (`bot|crawl|spider|...`)
that only fires if nothing more specific matched first.

## Order matters — the catch-all trap

The generic `Unknown Bot` pattern (`bot`, `crawl`, `spider`, ...) would
match almost every crawler's UA string, including Googlebot's. It's placed
**last** in the file specifically so every named definition gets first
refusal. If you add a new crawler, put it before the catch-all — this is
exactly the bug `tests/unit/test_crawler_classification.py::
test_first_match_wins_googlebot_not_shadowed_by_catch_all` guards against.

## Adding a crawler

1. Add an entry to the YAML (respecting the ordering rule above).
2. If it publishes verifiable IP ranges via reverse DNS, set
   `verification_supported: true` and fill in
   `allowed_reverse_dns_suffixes` — otherwise leave it `false` (a fabricated
   suffix list would produce false "verified" results).
3. Add a test case to `tests/unit/test_crawler_classification.py` with a
   real example UA string.

No code change or restart is needed beyond the process picking up the YAML
file at next import — the `@lru_cache` means a running process won't see
edits until it restarts, which is fine for a normal deploy cycle.
