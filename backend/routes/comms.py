import re
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import (require, current_principal, Principal, Repo, audit, now_iso, today_str, teacher_section_ids, db)

router = APIRouter(tags=["comms"])
AUDIENCES = ("all", "staff", "parents", "students", "grade", "section")


class Attachment(BaseModel):
    name: str = ""
    url: str
    kind: str = "link"


class CircularIn(BaseModel):
    title: str
    content: str
    from_date: str = ""
    to_date: str = ""
    audience: str = "all"
    target_ids: List[str] = []
    attachments: List[Attachment] = []


async def _audience_filter(r: Repo, p: Principal):
    if p.has("institution_admin", "principal", "campus_admin", "vice_principal"):
        return {}
    ors = [{"audience": "all"}]
    if p.has("teacher", "admission_staff"):
        ors.append({"audience": "staff"})
    kids = await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]}, proj={"current": 1})
    if p.has("parent"):
        ors.append({"audience": "parents"})
    if p.has("student"):
        ors.append({"audience": "students"})
    grade_ids = [k["current"]["grade_id"] for k in kids if k.get("current", {}).get("grade_id")]
    sec_ids = [k["current"]["section_id"] for k in kids if k.get("current", {}).get("section_id")]
    if grade_ids:
        ors.append({"audience": "grade", "target_ids": {"$in": grade_ids}})
    if sec_ids:
        ors.append({"audience": "section", "target_ids": {"$in": sec_ids}})
    if p.has("teacher"):
        t_secs = await teacher_section_ids(r, p)
        secs = await r.find("sections", {"id": {"$in": t_secs}}, proj={"grade_id": 1})
        ors.append({"audience": "section", "target_ids": {"$in": t_secs}})
        ors.append({"audience": "grade", "target_ids": {"$in": [s["grade_id"] for s in secs]}})
    return {"$or": ors}


@router.get("/circulars")
async def list_circulars(active_only: bool = False, p: Principal = Depends(current_principal)):
    r = Repo(p)
    f = await _audience_filter(r, p)
    if active_only:
        today = today_str()
        active = {"$and": [{"$or": [{"from_date": ""}, {"from_date": {"$lte": today}}]},
                           {"$or": [{"to_date": ""}, {"to_date": {"$gte": today}}]}]}
        f = {"$and": [f, active]} if f else active
    rows = await r.find("circulars", f, sort=[("created_at", -1)], limit=300)
    is_admin = p.has("institution_admin", "principal", "campus_admin")
    for c in rows:
        reads = c.get("reads") or []
        c["read"] = p.user_id in reads
        if is_admin:
            c["read_count"] = len(reads)
        c.pop("reads", None)
    return rows


@router.post("/circulars")
async def create_circular(body: CircularIn, p: Principal = Depends(require("circulars:manage"))):
    r = Repo(p)
    if body.audience not in AUDIENCES:
        raise HTTPException(400, "Invalid audience")
    if body.audience in ("grade", "section") and not body.target_ids:
        raise HTTPException(400, "Choose at least one grade or section")
    if not body.title.strip() or not body.content.strip():
        raise HTTPException(400, "Title and content are required")
    if p.has("teacher") and not p.has("institution_admin", "principal", "campus_admin", "vice_principal"):
        if body.audience in ("all", "staff"):
            raise HTTPException(403, "Teachers can send circulars to their own grades or sections only")
        allowed = set(await teacher_section_ids(r, p))
        grade_ids = {s["grade_id"] for s in await r.find("sections", {"id": {"$in": list(allowed)}}, proj={"grade_id": 1})}
        ok = allowed if body.audience == "section" else grade_ids
        if any(t not in ok for t in body.target_ids):
            raise HTTPException(403, "You can only target your own grades or sections")
    for a in body.attachments:
        if a.kind == "link" and not a.url.startswith(("http://", "https://")):
            raise HTTPException(400, "Links must start with http:// or https://")
    doc = await r.insert("circulars", {
        "title": body.title.strip()[:160], "content": body.content.strip()[:6000], "from_date": body.from_date,
        "to_date": body.to_date, "audience": body.audience, "target_ids": body.target_ids,
        "attachments": [a.model_dump() for a in body.attachments], "author": p.name, "author_id": p.user_id, "reads": [], "published_at": now_iso()})
    await audit(p, "circular.create", "circular", doc["id"], f"{body.audience}: {body.title}")
    doc.pop("reads", None)
    if p.has("institution_admin", "principal", "campus_admin"):
        doc["read_count"] = 0
    doc["read"] = False
    return doc


@router.post("/circulars/{cid}/read")
async def mark_read(cid: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    c = await r.find_one("circulars", {"$and": [{"id": cid}, await _audience_filter(r, p)]})
    if not c:
        raise HTTPException(404, "Circular not found")
    await db.circulars.update_one({"id": cid, "tenant_id": p.tenant_id}, {"$addToSet": {"reads": p.user_id}})
    return {"ok": True}


@router.delete("/circulars/{cid}")
async def delete_circular(cid: str, p: Principal = Depends(require("circulars:manage"))):
    r = Repo(p)
    c = await r.get("circulars", cid)
    if not (p.has("institution_admin", "principal", "campus_admin") or c.get("author_id") == p.user_id):
        raise HTTPException(403, "Only an admin or the author can delete this circular")
    await r.delete("circulars", {"id": cid})
    await audit(p, "circular.delete", "circular", cid)
    return {"ok": True}


@router.get("/notifications/feed")
async def my_feed(student_id: Optional[str] = None, category: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    kids = await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]}, proj={"id": 1, "name": 1})
    ids = [k["id"] for k in kids]
    if not ids:
        return {"notifications": [], "children": []}
    q = {"channel": "in_app", "student_id": {"$in": [student_id] if (student_id and student_id in ids) else ids}}
    if category:
        q["event"] = {"$regex": f"^{re.escape(category)}"}
    rows = await r.find("notifications", q, sort=[("created_at", -1)], limit=200,
                        proj={"message": 1, "event": 1, "student_id": 1, "student_name": 1, "status": 1, "created_at": 1})
    return {"notifications": rows, "children": [{"id": k["id"], "name": k["name"]} for k in kids]}
