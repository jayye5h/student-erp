"""Project-local + MongoDB-backed object storage.
Saves uploaded files (logos, attachments) under backend/uploads/ in the project
and also stores a copy in MongoDB (db.file_blobs) so files survive ephemeral
container restarts on Render or Railway.
"""
import uuid
import asyncio
import logging
from pathlib import Path
from bson import Binary
from core import db

logger = logging.getLogger("biglyp.storage")

UPLOAD_ROOT = Path(__file__).resolve().parent / "uploads"
APP_NAME = "biglyp-erp"
MIME_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
    "svg": "image/svg+xml",
    "pdf": "application/pdf",
}


def _safe_disk_path(path: str) -> Path:
    target = (UPLOAD_ROOT / path).resolve()
    root = UPLOAD_ROOT.resolve()
    if root not in target.parents and target != root:
        raise ValueError("Invalid storage path")
    return target


def _write_disk(path: str, data: bytes) -> None:
    target = _safe_disk_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def _read_disk(path: str) -> bytes | None:
    target = _safe_disk_path(path)
    if target.is_file():
        return target.read_bytes()
    return None


async def init_storage():
    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    return "local"


async def put_object(tenant_id, data, ext, content_type):
    rel_path = f"{APP_NAME}/{tenant_id}/{uuid.uuid4().hex}.{ext.lower()}"
    await asyncio.to_thread(_write_disk, rel_path, data)
    await db.file_blobs.update_one(
        {"path": rel_path},
        {"$set": {"path": rel_path, "content_type": content_type, "data": Binary(data)}},
        upsert=True,
    )
    return rel_path


async def get_object(path):
    content = await asyncio.to_thread(_read_disk, path)
    if content is not None:
        ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
        return content, MIME_TYPES.get(ext, "application/octet-stream")
    blob = await db.file_blobs.find_one({"path": path}, {"_id": 0, "data": 1, "content_type": 1})
    if blob and blob.get("data") is not None:
        raw = bytes(blob["data"])
        await asyncio.to_thread(_write_disk, path, raw)
        return raw, blob.get("content_type") or "application/octet-stream"
    raise FileNotFoundError(f"Stored object not found: {path}")
