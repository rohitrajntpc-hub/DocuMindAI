import hashlib
import socket
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Protocol
from uuid import UUID, uuid4

CHUNK_SIZE = 64 * 1024


class UploadError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class StoredFile:
    key: str
    digest: str
    size: int
    mime_type: str


class Scanner(Protocol):
    def check(self, path: Path) -> None: ...


class Storage(Protocol):
    def put(self, stream: BinaryIO, limit: int, scanner: Scanner | None) -> StoredFile: ...
    def path(self, key: str) -> Path: ...
    def remove(self, key: str) -> None: ...


def detect_mime(prefix: bytes) -> str:
    if prefix.startswith(b"%PDF-"):
        return "application/pdf"
    if prefix.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if prefix.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    raise UploadError(415, "Upload a PDF, PNG, or JPEG file")


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def path(self, key: str) -> Path:
        return self.root / UUID(hex=key).hex

    def put(self, stream: BinaryIO, limit: int, scanner: Scanner | None) -> StoredFile:
        key = uuid4().hex
        self.root.mkdir(parents=True, exist_ok=True)
        destination = self.path(key)
        digest = hashlib.sha256()
        size = 0
        try:
            with destination.open("xb") as output:
                block = stream.read(CHUNK_SIZE)
                mime_type = detect_mime(block)
                while block:
                    size += len(block)
                    if size > limit:
                        raise UploadError(413, "Document exceeds the upload limit")
                    digest.update(block)
                    output.write(block)
                    block = stream.read(CHUNK_SIZE)
            if scanner is not None:
                scanner.check(destination)
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
        return StoredFile(key, digest.hexdigest(), size, mime_type)

    def remove(self, key: str) -> None:
        self.path(key).unlink(missing_ok=True)


class ClamScanner:
    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port

    def check(self, path: Path) -> None:
        try:
            with socket.create_connection((self.host, self.port), timeout=10) as connection:
                connection.sendall(b"zINSTREAM\x00")
                with path.open("rb") as source:
                    for chunk in iter(lambda: source.read(CHUNK_SIZE), b""):
                        connection.sendall(struct.pack("!I", len(chunk)) + chunk)
                connection.sendall(struct.pack("!I", 0))
                with connection.makefile("rb") as response:
                    result = response.read(4096).rstrip(b"\x00\r\n")
        except OSError as exc:
            raise UploadError(503, "Document scanning is unavailable") from exc
        if result.endswith(b" FOUND"):
            raise UploadError(422, "Document failed the malware scan")
        if result != b"stream: OK":
            raise UploadError(503, "Document scanning is unavailable")
