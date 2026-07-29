from datetime import UTC, datetime

from app.services.parsers._regex_common import split_path_query
from app.services.parsers.base import DetectionResult, LogParser, ParsedLogEvent, ParseError


class CustomMappingParser(LogParser):
    """Drives parsing from a user-defined `CustomLogMapping` (delimiter, timestamp
    format, and field->position mapping). Used when no built-in adapter matches
    a `.txt`/`.log` file — the custom-mapping UI lets the user define and test
    this mapping against a preview before running the full import.
    """

    format_name = "custom"

    def __init__(self, delimiter: str, timestamp_format: str, field_positions: dict[str, int | list[int] | None]) -> None:
        self.delimiter = delimiter or " "
        self.timestamp_format = timestamp_format
        self.field_positions = field_positions

    def detect(self, sample_lines: list[str]) -> DetectionResult:
        # Custom mappings are explicit (user-selected), never auto-detected.
        return DetectionResult("custom", 0.0, [])

    def _field(self, parts: list[str], name: str) -> str | None:
        pos = self.field_positions.get(name)
        if pos is None:
            return None
        if isinstance(pos, list):
            if not pos or pos[-1] >= len(parts):
                return None
            return " ".join(parts[pos[0] : pos[-1] + 1])
        if pos >= len(parts):
            return None
        return parts[pos]

    def parse_line(self, line: str, line_number: int) -> ParsedLogEvent | ParseError:
        parts = line.split(self.delimiter)
        try:
            ts_raw = self._field(parts, "timestamp")
            ts = None
            if ts_raw:
                if self.timestamp_format in ("epoch", "epoch_seconds"):
                    ts = datetime.fromtimestamp(float(ts_raw), tz=UTC)
                elif self.timestamp_format == "epoch_ms":
                    ts = datetime.fromtimestamp(float(ts_raw) / 1000, tz=UTC)
                else:
                    dt = datetime.strptime(ts_raw, self.timestamp_format)
                    ts = dt if dt.tzinfo else dt.replace(tzinfo=UTC)

            client_ip = self._field(parts, "client_ip") or "0.0.0.0"
            url_raw = self._field(parts, "url") or "/"
            path, query = split_path_query(url_raw)
            status_raw = self._field(parts, "status_code")
            bytes_raw = self._field(parts, "response_bytes")
            rt_raw = self._field(parts, "response_time_ms")

            return ParsedLogEvent(
                timestamp_utc=ts,
                timestamp_original=ts_raw,
                timezone_original=None,
                client_ip=client_ip,
                http_method=self._field(parts, "http_method"),
                host=self._field(parts, "hostname"),
                protocol=None,
                raw_request=url_raw,
                raw_path=path,
                query_string=query,
                status_code=int(status_raw) if status_raw and status_raw.lstrip("-").isdigit() else None,
                response_bytes=int(bytes_raw) if bytes_raw and bytes_raw.isdigit() else None,
                response_time_ms=float(rt_raw) if rt_raw else None,
                referrer=self._field(parts, "referrer"),
                user_agent=self._field(parts, "user_agent"),
                raw_log_line=line,
            )
        except (ValueError, IndexError) as exc:
            return ParseError(line_number, f"Custom mapping parse error: {exc}", line)
