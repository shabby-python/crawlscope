from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str = "postgresql+psycopg://crawlscope:crawlscope@localhost:5432/crawlscope"

    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    STORAGE_BACKEND: str = "local"  # local | s3
    LOCAL_STORAGE_PATH: str = "/data/uploads"
    S3_BUCKET: str | None = None
    S3_ENDPOINT_URL: str | None = None
    S3_ACCESS_KEY: str | None = None
    S3_SECRET_KEY: str | None = None
    S3_REGION: str = "us-east-1"

    MAX_UPLOAD_BYTES: int = 2 * 1024 * 1024 * 1024  # 2 GB
    MAX_DECOMPRESSED_BYTES: int = 8 * 1024 * 1024 * 1024  # gzip-bomb cap
    PARSE_CHUNK_SIZE: int = 5_000  # small batches keep memory low on 512 MB hosts

    DNS_LOOKUP_TIMEOUT_SECONDS: float = 3.0
    DNS_LOOKUP_RETRIES: int = 2
    DNS_VERIFICATION_CACHE_HOURS: int = 24

    RATE_LIMIT_DEFAULT: str = "100/minute"
    RATE_LIMIT_AUTH: str = "5/minute"

    EXPORT_RETENTION_DAYS: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
