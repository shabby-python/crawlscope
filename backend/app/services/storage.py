"""Storage abstraction: local filesystem now, S3-compatible later, same interface.

Only LocalFilesystemStorage is exercised in the MVP (STORAGE_BACKEND=local, the
docker-compose default). S3CompatibleStorage is implemented against the same
interface so switching STORAGE_BACKEND=s3 in production requires no call-site
changes, but it is not covered by tests here since no S3-compatible endpoint
is available in this environment.
"""

import os
from abc import ABC, abstractmethod
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO

from app.config import get_settings


class StorageBackend(ABC):
    @abstractmethod
    def save_stream(self, key: str, stream: BinaryIO) -> int:
        """Write stream to storage under key, return bytes written."""

    @abstractmethod
    def open_read(self, key: str) -> BinaryIO:
        """Open a binary stream for reading."""

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...


class LocalFilesystemStorage(StorageBackend):
    def __init__(self, base_path: str) -> None:
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        # prevent path traversal: normalize and ensure result stays under base_path
        candidate = (self.base_path / key).resolve()
        base = self.base_path.resolve()
        if base not in candidate.parents and candidate != base:
            raise ValueError(f"Invalid storage key (path traversal attempt): {key}")
        return candidate

    def save_stream(self, key: str, stream: BinaryIO) -> int:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        total = 0
        with open(path, "wb") as f:
            while chunk := stream.read(1024 * 1024):
                f.write(chunk)
                total += len(chunk)
        return total

    def open_read(self, key: str) -> BinaryIO:
        return open(self._resolve(key), "rb")  # noqa: SIM115

    def delete(self, key: str) -> None:
        path = self._resolve(key)
        if path.exists():
            os.remove(path)

    def exists(self, key: str) -> bool:
        return self._resolve(key).exists()


class S3CompatibleStorage(StorageBackend):
    """Same interface, backed by boto3. Selected via STORAGE_BACKEND=s3."""

    def __init__(self, bucket: str, endpoint_url: str | None, access_key: str | None,
                 secret_key: str | None, region: str) -> None:
        import boto3  # local import: optional dependency path

        self.bucket = bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )

    def save_stream(self, key: str, stream: BinaryIO) -> int:
        self.client.upload_fileobj(stream, self.bucket, key)
        return self.client.head_object(Bucket=self.bucket, Key=key)["ContentLength"]

    def open_read(self, key: str) -> BinaryIO:
        obj = self.client.get_object(Bucket=self.bucket, Key=key)
        return obj["Body"]

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:  # noqa: BLE001
            return False


@lru_cache
def get_storage() -> StorageBackend:
    settings = get_settings()
    if settings.STORAGE_BACKEND == "s3":
        return S3CompatibleStorage(
            bucket=settings.S3_BUCKET or "",
            endpoint_url=settings.S3_ENDPOINT_URL,
            access_key=settings.S3_ACCESS_KEY,
            secret_key=settings.S3_SECRET_KEY,
            region=settings.S3_REGION,
        )
    return LocalFilesystemStorage(settings.LOCAL_STORAGE_PATH)
