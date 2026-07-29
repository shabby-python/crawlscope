import csv

from app.services.parsers.base import DetectionResult
from app.services.parsers.csv_parser import CsvParser

CLOUDFLARE_SIGNATURE_COLUMNS = {
    "clientrequestip", "clientrequestmethod", "clientrequesturi",
    "edgeresponsestatus", "edgestarttimestamp", "clientrequestuseragent",
}


class CloudflareCsvParser(CsvParser):
    """Cloudflare HTTP request logs exported as CSV (Logpush / Instant Logs field names)."""

    format_name = "cloudflare_csv"

    def detect(self, sample_lines: list[str]) -> DetectionResult:
        rows = [line for line in sample_lines if line.strip()]
        if not rows:
            return DetectionResult("cloudflare_csv", 0.0, [])
        header = [h.strip().lower() for h in next(csv.reader([rows[0]]))]
        matches = len(CLOUDFLARE_SIGNATURE_COLUMNS & set(header))
        confidence = min(1.0, matches / 3) if matches >= 2 else 0.0
        base = super().detect(sample_lines)
        return DetectionResult("cloudflare_csv", max(confidence, 0.0), base.sample_parsed, base.notes)
