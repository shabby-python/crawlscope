from app.services.parsers._regex_common import (
    COMBINED_RE,
    COMMON_RE,
    parse_apache_timestamp,
    split_path_query,
    split_request,
)
from app.services.parsers.base import DetectionResult, LogParser, ParsedLogEvent, ParseError


class ApacheCommonParser(LogParser):
    format_name = "apache_common"

    def detect(self, sample_lines: list[str]) -> DetectionResult:
        matched = 0
        samples: list[dict] = []
        for line in sample_lines:
            if not line.strip():
                continue
            m = COMMON_RE.match(line)
            # Common should NOT also match combined's extra quoted fields
            if m and '"' not in line[m.end():]:
                matched += 1
                if len(samples) < 20:
                    samples.append(m.groupdict())
        total = max(1, len([line for line in sample_lines if line.strip()]))
        return DetectionResult("apache_common", matched / total, samples)

    def parse_line(self, line: str, line_number: int) -> ParsedLogEvent | ParseError:
        m = COMMON_RE.match(line)
        if not m:
            return ParseError(line_number, "Line does not match Apache Common Log Format", line)
        g = m.groupdict()
        ts, tz = parse_apache_timestamp(g["ts"])
        method, raw_path, protocol = split_request(g["request"])
        path, query = split_path_query(raw_path)
        try:
            status = int(g["status"]) if g["status"] != "-" else None
        except ValueError:
            status = None
        try:
            resp_bytes = int(g["bytes"]) if g["bytes"] not in ("-", "") else 0
        except ValueError:
            resp_bytes = None
        return ParsedLogEvent(
            timestamp_utc=ts,
            timestamp_original=g["ts"],
            timezone_original=tz,
            client_ip=g["ip"],
            http_method=method,
            host=None,
            protocol=protocol,
            raw_request=g["request"],
            raw_path=path,
            query_string=query,
            status_code=status,
            response_bytes=resp_bytes,
            response_time_ms=None,
            referrer=None,
            user_agent=None,
            raw_log_line=line,
        )


class ApacheCombinedParser(LogParser):
    format_name = "apache_combined"

    def detect(self, sample_lines: list[str]) -> DetectionResult:
        matched = 0
        samples: list[dict] = []
        for line in sample_lines:
            if not line.strip():
                continue
            m = COMBINED_RE.match(line)
            if m:
                matched += 1
                if len(samples) < 20:
                    samples.append(m.groupdict())
        total = max(1, len([line for line in sample_lines if line.strip()]))
        return DetectionResult("apache_combined", matched / total, samples)

    def parse_line(self, line: str, line_number: int) -> ParsedLogEvent | ParseError:
        m = COMBINED_RE.match(line)
        if not m:
            return ParseError(line_number, "Line does not match Apache/Nginx Combined Log Format", line)
        g = m.groupdict()
        ts, tz = parse_apache_timestamp(g["ts"])
        method, raw_path, protocol = split_request(g["request"])
        path, query = split_path_query(raw_path)
        try:
            status = int(g["status"]) if g["status"] != "-" else None
        except ValueError:
            status = None
        try:
            resp_bytes = int(g["bytes"]) if g["bytes"] not in ("-", "") else 0
        except ValueError:
            resp_bytes = None
        response_time_ms = None
        if g.get("rt"):
            try:
                response_time_ms = float(g["rt"]) * 1000  # nginx $request_time is seconds
            except ValueError:
                response_time_ms = None
        return ParsedLogEvent(
            timestamp_utc=ts,
            timestamp_original=g["ts"],
            timezone_original=tz,
            client_ip=g["ip"],
            http_method=method,
            host=None,
            protocol=protocol,
            raw_request=g["request"],
            raw_path=path,
            query_string=query,
            status_code=status,
            response_bytes=resp_bytes,
            response_time_ms=response_time_ms,
            referrer=None if g["referrer"] == "-" else g["referrer"],
            user_agent=None if g["ua"] == "-" else g["ua"],
            raw_log_line=line,
        )
