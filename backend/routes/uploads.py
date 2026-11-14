from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from core import current_principal, Principal, Repo, audit
from storage import put_object

router = APIRouter(tags=["uploads"])

UPLOAD_EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif", "application/pdf": "pdf"}
MAX_SIZE = 5_000_000


@router.post("/uploads")
async def upload_file(file: UploadFile = File(...), p: Principal = Depends(current_principal)):
    ct = (file.content_type or "").lower()
    if ct not in UPLOAD_EXT:
        raise HTTPException(400, "File must be a PDF or image (PNG, JPG, WEBP, GIF)")
    data = await file.read()
    if len(data) > MAX_SIZE:
        raise HTTPException(400, "File must be under 5 MB")
    r = Repo(p)
    path = await put_object(p.tenant_id, data, UPLOAD_EXT[ct], ct)
    doc = await r.insert("files", {"path": path, "content_type": ct, "ext": UPLOAD_EXT[ct], "kind": "upload",
                                   "is_deleted": False, "size": len(data), "name": (file.filename or "file")[:120],
                                   "uploaded_by": p.user_id})
    await audit(p, "file.upload", "file", doc["id"], doc["name"])
    return {"url": f"/api/files/{doc['id']}", "name": doc["name"], "content_type": ct, "size": len(data), "kind": "file"}
