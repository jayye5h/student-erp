from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import require, current_principal, Principal, Repo, audit, now_iso

router = APIRouter(prefix="/helpdesk", tags=["helpdesk"])
CATS = ["General", "Academics", "Attendance", "Transport", "Library", "Fees query", "Technical", "Other"]
STATUSES = ("Open", "In Progress", "Resolved", "Closed")


class TicketIn(BaseModel):
    subject: str
    category: str = "General"
    message: str


class ReplyIn(BaseModel):
    message: str


class StatusIn(BaseModel):
    status: str


def _mgr(p: Principal):
    return p.can("helpdesk:manage")


@router.get("/tickets")
async def tickets(status: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    f = {} if _mgr(p) else {"created_by_id": p.user_id}
    if status:
        f["status"] = status
    return {"tickets": await r.find("helpdesk_tickets", f, sort=[("updated_at", -1)], limit=500),
            "categories": CATS, "can_manage": _mgr(p)}


@router.post("/tickets")
async def create_ticket(body: TicketIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if body.category not in CATS:
        raise HTTPException(400, "Unknown category")
    if not body.subject.strip() or not body.message.strip():
        raise HTTPException(400, "Subject and message are required")
    doc = await r.insert("helpdesk_tickets", {
        "subject": body.subject[:200], "category": body.category, "status": "Open",
        "created_by": p.name, "created_by_id": p.user_id, "created_by_role": next(iter(p.roles), ""),
        "updated_at": now_iso(),
        "replies": [{"by": p.name, "by_id": p.user_id, "staff": _mgr(p), "message": body.message[:2000], "at": now_iso()}]})
    await audit(p, "helpdesk.create", "ticket", doc["id"], body.subject)
    return doc


@router.post("/tickets/{tid}/reply")
async def reply(tid: str, body: ReplyIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    t = await r.get("helpdesk_tickets", tid)
    if not (_mgr(p) or t["created_by_id"] == p.user_id):
        raise HTTPException(403, "Not allowed")
    if not body.message.strip():
        raise HTTPException(400, "Message is required")
    upd = {"updated_at": now_iso()}
    if _mgr(p) and t["status"] == "Open":
        upd["status"] = "In Progress"
    await r.update("helpdesk_tickets", {"id": tid}, upd,
                   push={"replies": {"by": p.name, "by_id": p.user_id, "staff": _mgr(p), "message": body.message[:2000], "at": now_iso()}})
    return {"ok": True}


@router.post("/tickets/{tid}/status")
async def set_status(tid: str, body: StatusIn, p: Principal = Depends(require("helpdesk:manage"))):
    r = Repo(p)
    if body.status not in STATUSES:
        raise HTTPException(400, "Invalid status")
    await r.get("helpdesk_tickets", tid)
    await r.update("helpdesk_tickets", {"id": tid}, {"status": body.status, "updated_at": now_iso()})
    return {"ok": True}
