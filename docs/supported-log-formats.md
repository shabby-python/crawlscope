# Supported log formats

Format detection and parsing both live in `backend/app/services/parsers/` —
one file per format, all implementing the shared `LogParser` interface
(`base.py`). Detection (`services/format_detection.py`) runs a sample of the
first ~50 lines through every built-in parser's `.detect()` and picks the
highest-confidence match above a 0.6 threshold; below that, the upload is
routed to the [custom mapping screen](custom-mapping-guide.md).

## Built-in formats

| Format | `format_name` | Detected by |
|---|---|---|
| Apache Common Log Format | `apache_common` | `%h %l %u %t "%r" %>s %b`, and *not* followed by quoted referrer/UA fields (which would make it Combined) |
| Apache Combined Log Format | `apache_combined` | Common fields + quoted referrer + quoted user-agent |
| Nginx access log | `nginx` | Same wire format as Combined — disambiguated by a trailing numeric `$request_time` field from a custom `log_format` directive. Parsing logic is shared with `ApacheCombinedParser` since the line shape is identical; only `detect()` differs. |
| Generic CSV | `csv` | A comma-delimited file whose header contains at least 2 of `client_ip`/`status_code`/`url` (checked case-insensitively against a table of common aliases — see `FIELD_ALIASES` in `csv_parser.py`) |
| Cloudflare CSV export | `cloudflare_csv` | A CSV whose header contains at least 2 of the Cloudflare Logpush/Instant Logs field names (`ClientRequestIP`, `EdgeResponseStatus`, etc.) |

Example lines (from `/sample-data`):

```text
# Apache Combined
66.249.66.1 - - [28/Jul/2026:10:15:23 +0000] "GET /products/shoes HTTP/1.1" 200 5421 "-" "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"

# Nginx (with $request_time appended)
157.55.39.2 - - [28/Jul/2026:10:16:00 +0000] "GET /blog/post-1 HTTP/1.1" 404 512 "-" "Mozilla/5.0 (compatible; bingbot/2.0)" 0.045
```

## Handling `.gz` files

Any of the above formats can be uploaded gzip-compressed (`.txt.gz`,
`.log.gz`, `.csv.gz` are all accepted — the extension is stripped before
format detection, which runs against the decompressed content). Decompression
is streamed (`services/decompression.py`) and capped at
`MAX_DECOMPRESSED_BYTES` (default 8GB) to protect against a small compressed
file expanding to an enormous one ("zip bomb").

## Malformed lines

A line that doesn't match the confirmed format's grammar becomes a
`ParseError` (line number + reason + the raw text, truncated to 500 chars) —
never an exception that aborts the whole import. Up to 50 sample errors are
stored on the `parsing_jobs` row and shown in the upload UI; the row is
still counted in `rejected_rows` even past that cap.

## Unrecognized text formats

If no built-in parser scores above 0.6 confidence, the file is left
`detected_format: null` and the UI offers the [custom mapping
screen](custom-mapping-guide.md) instead.
