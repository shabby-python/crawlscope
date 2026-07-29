import re
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, unquote, urlencode

_MULTI_SLASH_RE = re.compile(r"/{2,}")


@dataclass
class NormalizedUrl:
    normalized_url: str
    normalized_path: str
    directory: str
    file_extension: str | None
    has_query_parameters: bool
    query_parameter_names: list[str]


@dataclass
class NormalizationSettings:
    """Plain-data mirror of the fields on `ProjectSettings` this module needs.

    Kept independent of the SQLAlchemy model so URL normalization — pure
    domain logic — has no database dependency and is unit-testable without a
    DB session. Callers construct this from a `ProjectSettings` row (see
    `from_project_settings`).
    """

    force_https: bool = True
    force_www: str = "strip"  # strip | force | ignore
    strip_trailing_slash: bool = True
    lowercase_host: bool = True
    sort_query_params: bool = True
    tracking_parameters: list[str] = field(default_factory=list)

    @classmethod
    def from_project_settings(cls, settings) -> "NormalizationSettings":
        return cls(
            force_https=settings.force_https,
            force_www=settings.force_www,
            strip_trailing_slash=settings.strip_trailing_slash,
            lowercase_host=settings.lowercase_host,
            sort_query_params=settings.sort_query_params,
            tracking_parameters=settings.tracking_parameters or [],
        )


def normalize_url(
    raw_path: str,
    query_string: str | None,
    host: str | None,
    project_domain: str,
    project_protocol: str,
    settings: NormalizationSettings,
) -> NormalizedUrl:
    resolved_host = host or project_domain
    if settings.lowercase_host:
        resolved_host = resolved_host.lower()

    if settings.force_www == "strip" and resolved_host.startswith("www."):
        resolved_host = resolved_host[4:]
    elif settings.force_www == "force" and not resolved_host.startswith("www."):
        resolved_host = f"www.{resolved_host}"

    protocol = "https" if settings.force_https else project_protocol

    path = unquote(raw_path or "/")
    path = _MULTI_SLASH_RE.sub("/", path)
    if not path.startswith("/"):
        path = "/" + path
    if settings.strip_trailing_slash and len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"

    param_names: list[str] = []
    filtered_pairs: list[tuple[str, str]] = []
    has_query = bool(query_string)
    if query_string:
        pairs = parse_qsl(query_string, keep_blank_values=True)
        param_names = [k for k, _ in pairs]
        tracking = set(settings.tracking_parameters or [])
        filtered_pairs = [(k, v) for k, v in pairs if k not in tracking]
        if settings.sort_query_params:
            filtered_pairs.sort(key=lambda kv: kv[0])

    normalized_url = f"{protocol}://{resolved_host}{path}"
    if filtered_pairs:
        normalized_url += "?" + urlencode(filtered_pairs)

    directory = path.rsplit("/", 1)[0] or "/"
    last_segment = path.rsplit("/", 1)[-1]
    file_extension = None
    if "." in last_segment:
        ext = last_segment.rsplit(".", 1)[-1]
        if 1 <= len(ext) <= 10 and ext.isalnum():
            file_extension = ext.lower()

    return NormalizedUrl(
        normalized_url=normalized_url,
        normalized_path=path,
        directory=directory,
        file_extension=file_extension,
        has_query_parameters=has_query,
        query_parameter_names=param_names,
    )
