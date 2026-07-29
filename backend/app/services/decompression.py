import gzip
from collections.abc import Iterator
from typing import BinaryIO


class DecompressionLimitExceeded(Exception):
    pass


class _CappedReader:
    """Wraps a binary stream and raises once more than `limit` bytes have been read.

    Used as the concrete gzip-bomb protection: a small compressed file that
    would decompress to an enormous size is aborted mid-stream rather than
    exhausting disk/memory.
    """

    def __init__(self, stream: BinaryIO, limit: int) -> None:
        self._stream = stream
        self._limit = limit
        self._read = 0

    def read(self, size: int = -1) -> bytes:
        chunk = self._stream.read(size)
        self._read += len(chunk)
        if self._read > self._limit:
            raise DecompressionLimitExceeded(
                f"Decompressed size exceeded the {self._limit} byte safety limit"
            )
        return chunk


def iter_text_lines(raw_stream: BinaryIO, is_gzip: bool, max_decompressed_bytes: int) -> Iterator[str]:
    """Yields decoded text lines from a (possibly gzip-compressed) binary stream,
    never materializing the whole file in memory.
    """
    if is_gzip:
        capped = _CappedReader(raw_stream, max_decompressed_bytes)
        binary_source = gzip.GzipFile(fileobj=capped)  # type: ignore[call-overload]
    else:
        binary_source = raw_stream

    buffer = b""
    while True:
        chunk = binary_source.read(1024 * 1024)
        if not chunk:
            break
        buffer += chunk
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            yield line.decode("utf-8", errors="replace")
    if buffer:
        yield buffer.decode("utf-8", errors="replace")
