import csv
import io

from app.models.uploads import CustomLogMapping
from app.services.parsers import REGISTRY
from app.services.parsers.base import LogParser
from app.services.parsers.csv_parser import _guess_mapping
from app.services.parsers.custom import CustomMappingParser


def build_parser(
    confirmed_format: str | None,
    custom_mapping: CustomLogMapping | None,
    first_line: str | None,
) -> LogParser:
    if custom_mapping is not None:
        return CustomMappingParser(
            delimiter=custom_mapping.delimiter,
            timestamp_format=custom_mapping.timestamp_format,
            field_positions=custom_mapping.field_positions,
        )
    if confirmed_format in ("csv", "cloudflare_csv"):
        header = next(csv.reader(io.StringIO(first_line))) if first_line else []
        mapping = _guess_mapping(header)
        cls = REGISTRY[confirmed_format]
        return cls(header=header, mapping=mapping)  # type: ignore[call-arg]
    if confirmed_format in REGISTRY:
        return REGISTRY[confirmed_format]()
    raise ValueError(f"Unsupported or unconfirmed format: {confirmed_format}")
