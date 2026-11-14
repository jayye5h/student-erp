"""Temporary, swap-ready object storage (Emergent object store).
Stores files remotely; DB keeps the canonical reference. Designed so the backend
can later be pointed at Cloudflare R2 without touching callers."""
import os
import uuid
import asyncio
import logging
import requests

logger = logging.getLogger("biglyp.storage")

STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
EMERGENT_KEY = os.environ.get("EMERGENT_LLM_KEY")
APP_NAME = "biglyp-erp"
MIME_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif",
              "webp": "image/webp", "svg": "image/svg+xml", "pdf": "application/pdf"}

_storage_key = None


def _init(force=False):
    global _storage_key
    if _storage_key and not force:
        return _storage_key
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_KEY}, timeout=30)
    resp.raise_for_status()
    _storage_key = resp.json()["storage_key"]
    return _storage_key


def _put(path, data, content_type):
    key = _init()
    resp = requests.put(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key, "Content-Type": content_type},
                        data=data, timeout=120)
    if resp.status_code == 404:
        key = _init(force=True)
        resp = requests.put(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key, "Content-Type": content_type},
                            data=data, timeout=120)
    resp.raise_for_status()
    return resp.json()


def _get(path):
    key = _init()
    resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    if resp.status_code == 404:
        key = _init(force=True)
        resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    resp.raise_for_status()
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")


async def init_storage():
    return await asyncio.to_thread(_init)


async def put_object(tenant_id, data, ext, content_type):
    path = f"{APP_NAME}/{tenant_id}/{uuid.uuid4().hex}.{ext.lower()}"
    await asyncio.to_thread(_put, path, data, content_type)
    return path


async def get_object(path):
    return await asyncio.to_thread(_get, path)
