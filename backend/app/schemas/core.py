import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class OrganizationOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    role: str | None = None

    model_config = {"from_attributes": True}


class ProjectCreate(BaseModel):
    organization_id: uuid.UUID
    name: str = Field(min_length=1, max_length=255)
    domain: str = Field(min_length=1, max_length=255)
    preferred_protocol: str = "https"
    preferred_hostname: str | None = None
    timezone: str = "UTC"
    sitemap_url: str | None = None
    robots_txt_url: str | None = None


class ProjectOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    domain: str
    preferred_protocol: str
    preferred_hostname: str | None
    timezone: str
    sitemap_url: str | None
    robots_txt_url: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectSettingsOut(BaseModel):
    force_https: bool
    force_www: str
    strip_trailing_slash: bool
    lowercase_host: bool
    sort_query_params: bool
    tracking_parameters: list[str]
    crawl_waste_rules: dict
    response_time_good_ms: int
    response_time_attention_ms: int
    response_time_slow_ms: int
    bot_verification_enabled: bool
    raw_file_retention_days: int
    parsed_event_retention_days: int
    export_retention_days: int
    dns_cache_hours: int
    default_date_range_days: int

    model_config = {"from_attributes": True}


class ProjectSettingsUpdate(BaseModel):
    force_https: bool | None = None
    force_www: str | None = None
    strip_trailing_slash: bool | None = None
    lowercase_host: bool | None = None
    sort_query_params: bool | None = None
    tracking_parameters: list[str] | None = None
    crawl_waste_rules: dict | None = None
    response_time_good_ms: int | None = None
    response_time_attention_ms: int | None = None
    response_time_slow_ms: int | None = None
    bot_verification_enabled: bool | None = None
    raw_file_retention_days: int | None = None
    parsed_event_retention_days: int | None = None
    export_retention_days: int | None = None
    dns_cache_hours: int | None = None
    default_date_range_days: int | None = None
