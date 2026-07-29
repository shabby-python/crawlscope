from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ParsedLogEvent:
    timestamp_utc: datetime | None
    timestamp_original: str | None
    timezone_original: str | None
    client_ip: str
    http_method: str | None
    host: str | None
    protocol: str | None
    raw_request: str | None
    raw_path: str
    query_string: str | None
    status_code: int | None
    response_bytes: int | None
    response_time_ms: float | None
    referrer: str | None
    user_agent: str | None
    raw_log_line: str


@dataclass
class ParseError:
    line_number: int
    reason: str
    raw: str


@dataclass
class ParseChunkResult:
    events: list[ParsedLogEvent] = field(default_factory=list)
    errors: list[ParseError] = field(default_factory=list)


@dataclass
class DetectionResult:
    format_name: str
    confidence: float  # 0..1
    sample_parsed: list[dict]
    notes: str | None = None


class LogParser(ABC):
    """Shared interface every log-format adapter implements.

    Format-specific parsing logic lives entirely inside these adapters —
    routers and background tasks never inspect raw log lines themselves.
    """

    format_name: str

    @abstractmethod
    def detect(self, sample_lines: list[str]) -> DetectionResult:
        """Return a confidence score for how well this parser matches the sample."""

    @abstractmethod
    def parse_line(self, line: str, line_number: int) -> ParsedLogEvent | ParseError:
        """Parse a single line."""

    def parse_chunk(self, lines: list[str], start_line_number: int) -> ParseChunkResult:
        result = ParseChunkResult()
        for offset, line in enumerate(lines):
            if not line.strip():
                continue
            parsed = self.parse_line(line, start_line_number + offset)
            if isinstance(parsed, ParseError):
                result.errors.append(parsed)
            else:
                result.events.append(parsed)
        return result
