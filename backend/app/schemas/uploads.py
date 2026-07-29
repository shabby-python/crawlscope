import uuid
from datetime import datetime

from pydantic import BaseModel


class UploadOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    label: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class UploadFileOut(BaseModel):
    id: uuid.UUID
    upload_id: uuid.UUID
    original_filename: str
    size_bytes: int
    sha256_checksum: str
    detected_format: str | None
    confirmed_format: str | None
    detection_sample: list | None
    detection_confidence: float | None
    status: str
    is_duplicate_of: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConfirmFormatRequest(BaseModel):
    format: str | None = None  # apache_common | apache_combined | nginx | csv | cloudflare_csv
    custom_mapping_id: uuid.UUID | None = None


class CustomLogMappingCreate(BaseModel):
    name: str
    delimiter: str = " "
    timestamp_format: str = "%d/%b/%Y:%H:%M:%S %z"
    field_positions: dict


class CustomLogMappingOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    delimiter: str
    timestamp_format: str
    field_positions: dict

    model_config = {"from_attributes": True}


class CustomMappingTestRequest(BaseModel):
    sample_lines: list[str]
    delimiter: str = " "
    timestamp_format: str = "%d/%b/%Y:%H:%M:%S %z"
    field_positions: dict


class ParsingJobOut(BaseModel):
    id: uuid.UUID
    upload_file_id: uuid.UUID
    status: str
    total_lines: int
    processed_lines: int
    valid_rows: int
    rejected_rows: int
    lines_per_second: float | None
    sample_errors: list | None
    error_message: str | None

    model_config = {"from_attributes": True}
