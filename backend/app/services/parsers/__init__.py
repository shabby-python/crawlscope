from app.services.parsers.apache import ApacheCombinedParser, ApacheCommonParser
from app.services.parsers.base import DetectionResult, LogParser, ParseChunkResult, ParsedLogEvent, ParseError
from app.services.parsers.cloudflare import CloudflareCsvParser
from app.services.parsers.csv_parser import CsvParser
from app.services.parsers.custom import CustomMappingParser
from app.services.parsers.nginx import NginxParser

REGISTRY: dict[str, type[LogParser]] = {
    "apache_common": ApacheCommonParser,
    "apache_combined": ApacheCombinedParser,
    "nginx": NginxParser,
    "csv": CsvParser,
    "cloudflare_csv": CloudflareCsvParser,
}

__all__ = [
    "LogParser",
    "ParsedLogEvent",
    "ParseError",
    "ParseChunkResult",
    "DetectionResult",
    "ApacheCommonParser",
    "ApacheCombinedParser",
    "NginxParser",
    "CsvParser",
    "CloudflareCsvParser",
    "CustomMappingParser",
    "REGISTRY",
]
