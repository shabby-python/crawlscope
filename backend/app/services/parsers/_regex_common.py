import re
from datetime import UTC, datetime

# %h %l %u %t "%r" %>s %b
COMMON_RE = re.compile(
    r'^(?P<ip>\S+) (?P<ident>\S+) (?P<user>\S+) \[(?P<ts>[^\]]+)\] '
    r'"(?P<request>[^"]*)" (?P<status>\d{3}|-) (?P<bytes>\S+)'
)

# adds referrer + user-agent, optionally trailing nginx request_time
COMBINED_RE = re.compile(
    r'^(?P<ip>\S+) (?P<ident>\S+) (?P<user>\S+) \[(?P<ts>[^\]]+)\] '
    r'"(?P<request>[^"]*)" (?P<status>\d{3}|-) (?P<bytes>\S+) '
    r'"(?P<referrer>[^"]*)" "(?P<ua>[^"]*)"'
    r'(?: (?P<rt>[\d.]+))?'
)

REQUEST_RE = re.compile(r'^(?P<method>[A-Z]+) (?P<path>\S+) (?P<protocol>\S+)$')

MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}


def parse_apache_timestamp(ts: str) -> tuple[datetime | None, str | None]:
    """'10/Oct/2000:13:55:36 -0700' -> (utc datetime, original tz offset string)."""
    m = re.match(r"(\d{2})/(\w{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-]\d{4})", ts)
    if not m:
        return None, None
    day, mon, year, hour, minute, sec, tz = m.groups()
    month = MONTHS.get(mon)
    if not month:
        return None, None
    sign = 1 if tz[0] == "+" else -1
    offset_minutes = sign * (int(tz[1:3]) * 60 + int(tz[3:5]))
    from datetime import timedelta, timezone

    naive = datetime(int(year), month, int(day), int(hour), int(minute), int(sec))
    aware_local = naive.replace(tzinfo=timezone(timedelta(minutes=offset_minutes)))
    utc = aware_local.astimezone(UTC)
    return utc, tz


def split_request(request: str) -> tuple[str | None, str, str | None]:
    """Returns (method, path, protocol). Falls back gracefully on malformed request lines."""
    m = REQUEST_RE.match(request)
    if m:
        return m.group("method"), m.group("path"), m.group("protocol")
    parts = request.split(" ")
    if len(parts) >= 2:
        return parts[0], parts[1], parts[2] if len(parts) > 2 else None
    return None, request or "/", None


def split_path_query(path: str) -> tuple[str, str | None]:
    if "?" in path:
        raw_path, _, query = path.partition("?")
        return raw_path, query
    return path, None
