import csv
import io
from datetime import UTC, datetime

from app.services.parsers._regex_common import split_path_query, split_request
from app.services.parsers.base import DetectionResult, LogParser, ParsedLogEvent, ParseError

# candidate column-name aliases, checked case-insensitively
FIELD_ALIASES = {
    "timestamp": ["timestamp", "time", "date", "datetime", "edgestarttimestamp", "eventtimestamp"],
    "client_ip": ["client_ip", "ip", "remote_addr", "clientip", "clientrequestip"],
    "method": ["method", "http_method", "clientrequestmethod"],
    "url": ["url", "path", "uri", "request", "clientrequesturi", "clientrequestpath"],
    "status_code": ["status", "status_code", "edgeresponsestatus", "http_status"],
    "response_bytes": ["bytes", "size", "response_bytes", "edgeresponsebytes"],
    "referrer": ["referrer", "referer", "clientrequestreferer"],
    "user_agent": ["user_agent", "useragent", "ua", "clientrequestuseragent"],
    "response_time_ms": ["response_time", "response_time_ms", "time_taken", "duration"],
    "host": ["host", "hostname", "clientrequesthost"],
}


def _guess_mapping(header: list[str]) -> dict[str, int]:
    lowered = [h.strip().lower() for h in header]
    mapping: dict[str, int] = {}
    for field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if alias in lowered:
                mapping[field] = lowered.index(alias)
                break
    return mapping


def _parse_timestamp(value: str) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            dt = datetime.strptime(value, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            continue
    try:
        # epoch seconds or ms
        num = float(value)
        if num > 10_000_000_000:  # milliseconds
            num /= 1000
        return datetime.fromtimestamp(num, tz=UTC)
    except ValueError:
        return None


class CsvParser(LogParser):
    format_name = "csv"

    def __init__(self, header: list[str] | None = None, mapping: dict[str, int] | None = None) -> None:
        self.header = header
        self.mapping = mapping or (_guess_mapping(header) if header else {})

    def detect(self, sample_lines: list[str]) -> DetectionResult:
        rows = [line for line in sample_lines if line.strip()]
        if not rows:
            return DetectionResult("csv", 0.0, [])
        header = next(csv.reader([rows[0]]))
        mapping = _guess_mapping(header)
        required_hit = sum(1 for k in ("client_ip", "status_code", "url") if k in mapping)
        confidence = 0.0
        if "," in rows[0] and required_hit >= 2:
            confidence = 0.5 + 0.5 * (required_hit / 3)
        samples = []
        for row_line in rows[1:21]:
            try:
                row = next(csv.reader([row_line]))
                samples.append(dict(zip(header, row, strict=False)))
            except csv.Error:
                continue
        return DetectionResult("csv", confidence, samples, notes=f"header={header}")

    def parse_line(self, line: str, line_number: int) -> ParsedLogEvent | ParseError:
        if self.header is None:
            return ParseError(line_number, "CSV header not set on parser instance", line)
        try:
            row = next(csv.reader(io.StringIO(line)))
        except csv.Error as exc:
            return ParseError(line_number, f"CSV parse error: {exc}", line)

        def get(field: str) -> str | None:
            idx = self.mapping.get(field)
            if idx is None or idx >= len(row):
                return None
            return row[idx] or None

        ts_raw = get("timestamp")
        ts = _parse_timestamp(ts_raw) if ts_raw else None
        url_raw = get("url") or "/"
        method, maybe_path, protocol = (None, url_raw, None)
        if url_raw.startswith(("GET ", "POST ", "PUT ", "DELETE ", "HEAD ", "PATCH ")):
            method, maybe_path, protocol = split_request(url_raw)
        path, query = split_path_query(maybe_path)

        status_raw = get("status_code")
        bytes_raw = get("response_bytes")
        rt_raw = get("response_time_ms")

        return ParsedLogEvent(
            timestamp_utc=ts,
            timestamp_original=ts_raw,
            timezone_original=None,
            client_ip=get("client_ip") or "0.0.0.0",
            http_method=method,
            host=get("host"),
            protocol=protocol,
            raw_request=url_raw,
            raw_path=path,
            query_string=query,
            status_code=int(status_raw) if status_raw and status_raw.isdigit() else None,
            response_bytes=int(bytes_raw) if bytes_raw and bytes_raw.isdigit() else None,
            response_time_ms=float(rt_raw) if rt_raw else None,
            referrer=get("referrer"),
            user_agent=get("user_agent"),
            raw_log_line=line,
        )
