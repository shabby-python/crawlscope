"""CSV export generation shared by the exports API and the background export task.

Every cell is passed through `csv_safe_cell` before being written: a value
starting with `=`, `+`, `-`, `@`, tab, or CR is prefixed with a leading `'`
so spreadsheet software (Excel, Google Sheets, LibreOffice) treats it as a
literal string instead of evaluating it as a formula — the standard mitigation
for CSV formula injection.
"""

import csv
import io
from typing import Any

DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def csv_safe_cell(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(DANGEROUS_PREFIXES):
        return "'" + value
    return value


def rows_to_csv(rows: list[dict], fieldnames: list[str]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: csv_safe_cell(v) for k, v in row.items()})
    return buffer.getvalue()


def flatten_for_csv(rows: list[dict]) -> list[dict]:
    """Collapses list/dict values into a compact string so nested report
    fields (status_code_distribution, crawler_families, ...) still fit a CSV cell.
    """
    flat = []
    for row in rows:
        flat_row = {}
        for k, v in row.items():
            if isinstance(v, (list, tuple)):
                flat_row[k] = "; ".join(str(x) for x in v)
            elif isinstance(v, dict):
                flat_row[k] = "; ".join(f"{ik}={iv}" for ik, iv in v.items())
            else:
                flat_row[k] = v
        flat.append(flat_row)
    return flat
