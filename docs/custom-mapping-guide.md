# Custom log mapping guide

When an uploaded `.txt`/`.log` file doesn't match any built-in format
(confidence stays below 0.6), the upload page links to
`/projects/{id}/upload/custom-mapping?uploadFileId=...` instead of a format
dropdown.

## What you provide

| Field | Meaning |
|---|---|
| **Delimiter** | The character each line is split on (space, `\|`, tab, ...) |
| **Timestamp format** | A `strptime`-style format string (`%d/%b/%Y:%H:%M:%S %z`), or the literal string `epoch` / `epoch_ms` for Unix timestamps |
| **Field positions** | For each of `client_ip`, `timestamp`, `http_method`, `url`, `status_code`, `response_bytes`, `referrer`, `user_agent`, `response_time_ms`, `hostname` — the 0-indexed position of that field after splitting the line by the delimiter. Leave blank for fields your log doesn't have. |

`client_ip`, `timestamp`, and `url` are effectively required — everything
else degrades gracefully to `null` if omitted.

## Testing before committing

The mapping screen shows up to 20 real lines from your file and a **Test
mapping** button that calls `POST /custom-mappings/test` with your current
settings against those sample lines — no data is saved yet. You'll see each
parsed row (IP, timestamp, path, status) side by side with any parse errors,
so you can iterate on delimiter/positions before running the full import.

## Saving and reuse

**Save mapping & start processing** persists the mapping as a
`custom_log_mappings` row scoped to the project (`POST
/projects/{id}/custom-mappings`) and immediately confirms the upload with
`custom_mapping_id` set, which dispatches the same background parsing task used
for built-in formats. Every future upload in that project can reuse the
saved mapping instead of redefining it — list them via `GET
/projects/{id}/custom-mappings`.

## Implementation

`CustomMappingParser` (`backend/app/services/parsers/custom.py`) drives
parsing purely from the mapping's `delimiter`/`timestamp_format`/
`field_positions` — it implements the same `LogParser` interface as every
built-in parser, so the rest of the pipeline (background task, progress
tracking, crawler classification, URL normalization) doesn't know or care
that the format is user-defined.
