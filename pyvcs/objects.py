"""Content-addressable, compressed object storage."""
from __future__ import annotations
import hashlib
import json
import zlib
from pathlib import Path
from .errors import ObjectCorrupt

class ObjectStore:
    def __init__(self, vcs_dir: Path):
        self.root = vcs_dir / "objects"
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def encode(kind: str, data: bytes) -> bytes:
        header = f"{kind} {len(data)}\0".encode("utf-8")
        return header + data

    @staticmethod
    def oid(kind: str, data: bytes) -> str:
        return hashlib.sha256(ObjectStore.encode(kind, data)).hexdigest()

    def write(self, kind: str, data: bytes) -> str:
        raw = self.encode(kind, data)
        oid = hashlib.sha256(raw).hexdigest()
        path = self.root / oid[:2] / oid[2:]
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(zlib.compress(raw))
        return oid

    def read(self, oid: str) -> tuple[str, bytes]:
        if len(oid) != 64 or any(c not in "0123456789abcdef" for c in oid):
            raise ObjectCorrupt(f"Invalid object id: {oid}")
        path = self.root / oid[:2] / oid[2:]
        try:
            raw = zlib.decompress(path.read_bytes())
            header, data = raw.split(b"\0", 1)
            kind, size = header.decode().split(" ", 1)
            if int(size) != len(data):
                raise ValueError("object length mismatch")
            if hashlib.sha256(raw).hexdigest() != oid:
                raise ValueError("object hash mismatch")
            return kind, data
        except FileNotFoundError as exc:
            raise ObjectCorrupt(f"Missing object {oid}") from exc
        except Exception as exc:
            if isinstance(exc, ObjectCorrupt):
                raise
            raise ObjectCorrupt(f"Corrupt object {oid}: {exc}") from exc

    def exists(self, oid: str) -> bool:
        return (self.root / oid[:2] / oid[2:]).is_file()

    def all_ids(self):
        if not self.root.exists():
            return
        for folder in self.root.iterdir():
            if folder.is_dir():
                for item in folder.iterdir():
                    yield folder.name + item.name
