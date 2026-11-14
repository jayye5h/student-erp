from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from core import (require, current_principal, Principal, Repo, audit, now_iso, teacher_section_ids, db)

router = APIRouter(prefix="/syllabus", tags=["syllabus"])
STATUSES = ["Planned", "In Progress", "Completed"]


class TopicIn(BaseModel):
    title: str
    planned_date: str = ""


class UnitIn(BaseModel):
    grade_id: str
    subject_id: str
    academic_year_id: str
    title: str
    description: str = ""
    topics: List[TopicIn] = []


def _pct(unit):
    tops = unit.get("topics", [])
    done = sum(1 for t in tops if t.get("status") == "Completed")
    return round(100 * done / len(tops)) if tops else (100 if unit.get("status") == "Completed" else 0)


async def _can_manage(r: Repo, p: Principal, grade_id, subject_id):
    if p.has("institution_admin", "principal", "vice_principal", "department_head"):
        return True
    return bool(await r.find_one("assignments", {"subject_id": subject_id, "teacher_id": p.user_id}))


@router.get("")
async def list_units(grade_id: Optional[str] = None, subject_id: Optional[str] = None,
                     academic_year_id: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    f = {}
    for k, v in (("grade_id", grade_id), ("subject_id", subject_id), ("academic_year_id", academic_year_id)):
        if v:
            f[k] = v
    # parents/students only see syllabus for their child's grade
    if not (p.is_office or p.has("teacher", "vice_principal", "department_head")):
        kids = await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]}, proj={"current": 1})
        gids = [k["current"]["grade_id"] for k in kids if k.get("current")]
        if not gids:
            return []
        f["grade_id"] = grade_id if (grade_id and grade_id in gids) else {"$in": gids}
    units = await r.find("syllabus_units", f, sort=[("order", 1), ("created_at", 1)])
    for u in units:
        u["progress"] = _pct(u)
    return units


@router.post("")
async def create_unit(body: UnitIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if not await _can_manage(r, p, body.grade_id, body.subject_id):
        raise HTTPException(403, "Only the subject teacher or an administrator can add syllabus")
    await r.get("grades", body.grade_id)
    await r.get("subjects", body.subject_id)
    n = await r.count("syllabus_units", {"grade_id": body.grade_id, "subject_id": body.subject_id})
    topics = [{"id": f"tp{i}", "title": t.title.strip()[:160], "planned_date": t.planned_date, "status": "Planned"}
              for i, t in enumerate(body.topics) if t.title.strip()]
    doc = await r.insert("syllabus_units", {"grade_id": body.grade_id, "subject_id": body.subject_id,
                                            "academic_year_id": body.academic_year_id, "title": body.title.strip()[:160],
                                            "description": body.description[:600], "topics": topics, "status": "Planned", "order": n})
    await audit(p, "syllabus.create", "syllabus_unit", doc["id"], body.title)
    doc["progress"] = _pct(doc)
    return doc


@router.patch("/{uid}")
async def update_unit(uid: str, body: dict, p: Principal = Depends(current_principal)):
    r = Repo(p)
    unit = await r.get("syllabus_units", uid)
    if not await _can_manage(r, p, unit["grade_id"], unit["subject_id"]):
        raise HTTPException(403, "Not allowed")
    upd = {}
    if "status" in body:
        if body["status"] not in STATUSES:
            raise HTTPException(400, "Invalid status")
        upd["status"] = body["status"]
    if "topic_id" in body and "topic_status" in body:
        if body["topic_status"] not in STATUSES:
            raise HTTPException(400, "Invalid status")
        topics = unit.get("topics", [])
        for t in topics:
            if t["id"] == body["topic_id"]:
                t["status"] = body["topic_status"]
                t["updated_at"] = now_iso()
        upd["topics"] = topics
        if all(t.get("status") == "Completed" for t in topics) and topics:
            upd["status"] = "Completed"
        elif any(t.get("status") in ("In Progress", "Completed") for t in topics):
            upd.setdefault("status", "In Progress")
    for k in ("title", "description"):
        if k in body:
            upd[k] = str(body[k])[:600]
    if upd:
        await r.update("syllabus_units", {"id": uid}, upd)
    await audit(p, "syllabus.update", "syllabus_unit", uid)
    doc = await r.get("syllabus_units", uid)
    doc["progress"] = _pct(doc)
    return doc


@router.delete("/{uid}")
async def delete_unit(uid: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    unit = await r.get("syllabus_units", uid)
    if not await _can_manage(r, p, unit["grade_id"], unit["subject_id"]):
        raise HTTPException(403, "Not allowed")
    await r.delete("syllabus_units", {"id": uid})
    await audit(p, "syllabus.delete", "syllabus_unit", uid)
    return {"ok": True}
