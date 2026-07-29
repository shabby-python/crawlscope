from app.services.parsers.apache import ApacheCombinedParser
from app.services.parsers.base import DetectionResult


class NginxParser(ApacheCombinedParser):
    """Nginx's default `combined` log_format is wire-compatible with Apache's
    Combined Log Format; the distinguishing signal in practice is an appended
    numeric $request_time field from a custom log_format directive. Parsing
    logic is inherited from ApacheCombinedParser since the line shape is
    identical — only detect() differs, to label the format correctly and
    surface response_time_ms when present.
    """

    format_name = "nginx"

    def detect(self, sample_lines: list[str]) -> DetectionResult:
        base = super().detect(sample_lines)
        has_request_time = any(s.get("rt") for s in base.sample_parsed)
        confidence = base.confidence if has_request_time else base.confidence * 0.6
        return DetectionResult("nginx", confidence, base.sample_parsed, base.notes)
