import hashlib
from typing import BinaryIO


def sha256_stream(stream: BinaryIO, chunk_size: int = 1024 * 1024) -> str:
    hasher = hashlib.sha256()
    while chunk := stream.read(chunk_size):
        hasher.update(chunk)
    stream.seek(0)
    return hasher.hexdigest()
