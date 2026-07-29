from dataclasses import dataclass

from app.services.parsers.apache import ApacheCombinedParser, ApacheCommonParser
from app.services.parsers.cloudflare import CloudflareCsvParser
from app.services.parsers.csv_parser import CsvParser
from app.services.parsers.nginx import NginxParser

DETECTABLE_PARSERS = [
    CloudflareCsvParser(),  # checked before generic CSV since it's more specific
    CsvParser(),
    NginxParser(),
    ApacheCombinedParser(),
    ApacheCommonParser(),
]

MIN_CONFIDENCE = 0.6


@dataclass
class FormatDetectionOutcome:
    detected_format: str | None
    confidence: float
    sample: list[dict]
    all_scores: dict[str, float]


def detect_format(sample_lines: list[str]) -> FormatDetectionOutcome:
    scores: dict[str, float] = {}
    best = None
    for parser in DETECTABLE_PARSERS:
        result = parser.detect(sample_lines)
        scores[result.format_name] = result.confidence
        if best is None or result.confidence > best.confidence:
            best = result
    if best is None or best.confidence < MIN_CONFIDENCE:
        return FormatDetectionOutcome(None, best.confidence if best else 0.0, best.sample_parsed if best else [], scores)
    return FormatDetectionOutcome(best.format_name, best.confidence, best.sample_parsed, scores)
