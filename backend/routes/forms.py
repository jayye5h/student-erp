from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import require, current_principal, Principal, Repo, audit, now_iso, visible_student, student_scope

router = APIRouter(prefix="/forms", tags=["forms"])
TYPES = ["Bonafide Certificate", "Character Certificate", "Transfer Certificate", "Authority Letter", "Bus Pass Letter", "Other"]
FLOW = {"approve": ("Pending", "Approved"), "reject": ("Pending", "Rejected"), "issue": ("Approved", "Issued")}


class Attach(BaseModel):
    name: str
    url: str
    content_type: str = ""
    size: int = 0


class RequestIn(BaseModel):
    student_id: str
    type: str
    details: str = ""
    attachments: List[Attach] = []


class ActionIn(BaseModel):
    action: str
    remark: str = ""
    document_url: str = ""


def _mgr(p: Principal):
    return p.can("forms:manage")


@router.get("/requests")
async def list_requests(status: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if _mgr(p):
        f = {}
    else:
        ids = [s["id"] for s in await r.find("students", await student_scope(r, p), proj={"id": 1})]
        f = {"student_id": {"$in": ids}}
    if status:
        f["status"] = status
    return {"requests": await r.find("form_requests", f, sort=[("created_at", -1)], limit=500), "types": TYPES}


@router.post("/requests")
async def create_request(body: RequestIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if body.type not in TYPES:
        raise HTTPException(400, "Unknown request type")
    s = await visible_student(r, p, body.student_id)
    doc = await r.insert("form_requests", {
        "student_id": s["id"], "student_name": s["name"], "section_id": s["current"]["section_id"],
        "type": body.type, "details": body.details[:2000], "attachments": [a.model_dump() for a in body.attachments],
        "status": "Pending", "requested_by": p.name, "requested_by_id": p.user_id, "document_url": "",
        "history": [{"status": "Pending", "by": p.name, "at": now_iso(), "note": ""}]})
    await audit(p, "form.request", "form_request", doc["id"], f"{body.type} for {s['name']}")
    return doc


@router.post("/requests/{fid}/action")
async def action(fid: str, body: ActionIn, p: Principal = Depends(require("forms:manage"))):
    r = Repo(p)
    req = await r.get("form_requests", fid)
    if body.action not in FLOW:
        raise HTTPException(400, "Unknown action")
    frm, new = FLOW[body.action]
    if req["status"] != frm:
        raise HTTPException(400, f"Request must be {frm} to {body.action}")
    upd = {"status": new}
    if body.action == "issue":
        if not body.document_url.strip():
            raise HTTPException(400, "Attach or link the issued document")
        if not (body.document_url.startswith("/api/files/") or body.document_url.startswith("https://")):
            raise HTTPException(400, "Document link must be an uploaded file or an https link")
        upd["document_url"] = body.document_url
    await r.update("form_requests", {"id": fid}, upd,
                   push={"history": {"status": new, "by": p.name, "at": now_iso(), "note": body.remark[:500]}})
    await audit(p, f"form.{body.action}", "form_request", fid, req["type"])
    return {"ok": True, "status": new}
