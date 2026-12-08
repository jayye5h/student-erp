from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import (require, current_principal, Principal, Repo, audit, notify, now_iso, today_str,
                  teacher_section_ids, class_section_ids, db)

router = APIRouter(tags=["learning"])

DIARY_CATEGORIES = ["Homework summary", "Class notes", "Teacher remark", "Behaviour observation", "Reminder"]


class Attachment(BaseModel):
    name: str = ""
    url: str
    kind: str = "link"


class HomeworkIn(BaseModel):
    section_id: str
    subject_id: str
    title: str
    description: str = ""
    due_date: str
    max_marks: Optional[int] = None
    attachments: List[Attachment] = []
    recurring: str = "None"


class SubmitIn(BaseModel):
    student_id: str
    text: str = ""
    link: str = ""
    attachments: List[Attachment] = []


class EvaluateIn(BaseModel):
    student_id: str
    action: str = "evaluate"
    marks: Optional[float] = None
    comments: str = ""


class DiaryIn(BaseModel):
    section_id: str
    date: str
    category: str
    title: str
    content: str = ""
    subject_id: str = ""
    student_ids: List[str] = []


def _mgr(p: Principal):
    return p.has("institution_admin", "principal", "vice_principal", "campus_admin")


def _valid_date(s: str) -> bool:
    try:
        from datetime import date as _d
        _d.fromisoformat(s)
        return True
    except Exception:
        return False


async def _my_section_ids(r: Repo, p: Principal):
    """Sections the caller can see homework/diary for."""
    if p.is_office or _mgr(p):
        return None  # all sections in tenant
    secs = set()
    if p.has("teacher"):
        secs |= set(await teacher_section_ids(r, p))
    if p.has("parent", "student"):
        for s in await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]}, proj={"current": 1}):
            if s.get("current", {}).get("section_id"):
                secs.add(s["current"]["section_id"])
    return list(secs)


async def _my_children(r: Repo, p: Principal, section_id=None):
    q = {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]}
    if section_id:
        q = {"$and": [q, {"current.section_id": section_id}]}
    return await r.find("students", q)


async def _can_teach(r: Repo, p: Principal, section_id, subject_id=None):
    if _mgr(p):
        return True
    if subject_id:
        return bool(await r.find_one("assignments", {"section_id": section_id, "subject_id": subject_id, "teacher_id": p.user_id}))
    return section_id in await teacher_section_ids(r, p) or section_id in await class_section_ids(r, p)


# ---------------- Homework ----------------

@router.get("/homework")
async def list_homework(section_id: Optional[str] = None, subject_id: Optional[str] = None,
                        status: Optional[str] = None, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    f = {}
    scope = await _my_section_ids(r, p)
    if scope is not None:
        if not scope:
            return []
        f["section_id"] = {"$in": scope}
    if section_id:
        if scope is not None and section_id not in scope:
            raise HTTPException(403, "Not your section")
        f["section_id"] = section_id
    if subject_id:
        f["subject_id"] = subject_id
    if status:
        f["status"] = status
    rows = await r.find("homework", f, sort=[("due_date", -1), ("created_at", -1)], limit=500)
    is_family = p.has("parent", "student") and not (p.is_office or _mgr(p) or p.has("teacher"))
    for hw in rows:
        subs = await r.find("homework_submissions", {"homework_id": hw["id"]}, proj={"student_id": 1, "status": 1, "late": 1, "marks": 1})
        hw["submission_count"] = len(subs)
        if is_family:
            kids = await _my_children(r, p, hw["section_id"])
            kid_ids = {s["id"] for s in kids}
            hw["my_submissions"] = [s for s in subs if s["student_id"] in kid_ids]
            hw["children"] = [{"id": s["id"], "name": s["name"]} for s in kids]
    return rows


@router.post("/homework")
async def create_homework(body: HomeworkIn, p: Principal = Depends(require("homework:manage"))):
    r = Repo(p)
    sec = await r.get("sections", body.section_id)
    if not await _can_teach(r, p, body.section_id, body.subject_id):
        raise HTTPException(403, "You can only set homework for a subject you teach in this section")
    if not body.title.strip():
        raise HTTPException(400, "Title is required")
    if not _valid_date(body.due_date):
        raise HTTPException(400, "Due date must be a valid date (YYYY-MM-DD)")
    for a in body.attachments:
        if a.kind == "link" and not a.url.startswith(("http://", "https://")):
            raise HTTPException(400, "Links must start with http:// or https://")
    doc = await r.insert("homework", {
        "section_id": body.section_id, "grade_id": sec["grade_id"], "subject_id": body.subject_id,
        "title": body.title.strip()[:160], "description": body.description[:4000], "due_date": body.due_date,
        "max_marks": body.max_marks, "attachments": [a.model_dump() for a in body.attachments],
        "recurring": body.recurring if body.recurring in ("None", "Daily", "Weekly") else "None",
        "status": "Open", "teacher_id": p.user_id, "teacher": p.name})
    for s in await r.find("students", {"current.section_id": body.section_id, "status": "Active"}):
        await notify(p.tenant_id, "homework.assigned",
                     f"New homework \"{doc['title']}\" assigned, due {body.due_date}. Regards [SCHOOL_CODE]", student=s, channels=("in_app",))
    await audit(p, "homework.create", "homework", doc["id"], doc["title"])
    return doc


@router.patch("/homework/{hid}")
async def update_homework(hid: str, body: dict, p: Principal = Depends(require("homework:manage"))):
    r = Repo(p)
    hw = await r.get("homework", hid)
    if not (_mgr(p) or hw["teacher_id"] == p.user_id):
        raise HTTPException(403, "Only the teacher who set this homework or an admin can edit it")
    upd = {}
    for k in ("title", "description", "due_date"):
        if k in body:
            upd[k] = str(body[k])[:4000]
    if "status" in body:
        if body["status"] not in ("Open", "Closed"):
            raise HTTPException(400, "Invalid status")
        upd["status"] = body["status"]
    if "max_marks" in body:
        upd["max_marks"] = body["max_marks"]
    if upd:
        await r.update("homework", {"id": hid}, upd)
    await audit(p, "homework.update", "homework", hid)
    return await r.get("homework", hid)


@router.delete("/homework/{hid}")
async def delete_homework(hid: str, p: Principal = Depends(require("homework:manage"))):
    r = Repo(p)
    hw = await r.get("homework", hid)
    if not (_mgr(p) or hw["teacher_id"] == p.user_id):
        raise HTTPException(403, "Not allowed")
    await r.delete("homework", {"id": hid})
    await db.homework_submissions.delete_many({"tenant_id": p.tenant_id, "homework_id": hid})
    await audit(p, "homework.delete", "homework", hid)
    return {"ok": True}


@router.get("/homework/{hid}/submissions")
async def list_submissions(hid: str, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    hw = await r.get("homework", hid)
    if _mgr(p) or hw["teacher_id"] == p.user_id or (p.has("teacher") and hw["section_id"] in await teacher_section_ids(r, p)):
        return await r.find("homework_submissions", {"homework_id": hid}, sort=[("submitted_at", -1)])
    kids = {s["id"] for s in await _my_children(r, p, hw["section_id"])}
    if not kids:
        raise HTTPException(403, "Not allowed")
    return await r.find("homework_submissions", {"homework_id": hid, "student_id": {"$in": list(kids)}}, sort=[("submitted_at", -1)])


@router.post("/homework/{hid}/submit")
async def submit_homework(hid: str, body: SubmitIn, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    hw = await r.get("homework", hid)
    if hw["status"] != "Open":
        raise HTTPException(400, "This homework is closed for submissions")
    kids = {s["id"]: s for s in await _my_children(r, p, hw["section_id"])}
    if body.student_id not in kids and not (_mgr(p) or hw["teacher_id"] == p.user_id):
        raise HTTPException(403, "You can only submit for your own child in this class")
    if not (body.text.strip() or body.link.strip() or body.attachments):
        raise HTTPException(400, "Add some text, a link or a file")
    if body.link and not body.link.startswith(("http://", "https://")):
        raise HTTPException(400, "Links must start with http:// or https://")
    student = kids.get(body.student_id) or await r.get("students", body.student_id)
    late = today_str() > hw["due_date"]
    existing = await r.find_one("homework_submissions", {"homework_id": hid, "student_id": body.student_id})
    payload = {"text": body.text[:4000], "link": body.link.strip(), "attachments": [a.model_dump() for a in body.attachments],
               "submitted_at": now_iso(), "status": "Submitted", "late": late, "submitted_by": p.name}
    if existing:
        await r.update("homework_submissions", {"id": existing["id"]}, payload)
        doc = await r.get("homework_submissions", existing["id"])
    else:
        doc = await r.insert("homework_submissions", {**payload, "homework_id": hid, "student_id": body.student_id,
                                                      "student_name": student["name"], "section_id": hw["section_id"]})
    await audit(p, "homework.submit", "homework", hid, student["name"])
    return doc


@router.post("/homework/{hid}/evaluate")
async def evaluate_submission(hid: str, body: EvaluateIn, p: Principal = Depends(require("homework:manage"))):
    r = Repo(p)
    hw = await r.get("homework", hid)
    if not (_mgr(p) or hw["teacher_id"] == p.user_id):
        raise HTTPException(403, "Only the teacher who set this homework or an admin can evaluate it")
    sub = await r.find_one("homework_submissions", {"homework_id": hid, "student_id": body.student_id})
    if not sub:
        raise HTTPException(404, "No submission from this student yet")
    if body.action == "return":
        upd = {"status": "Returned", "comments": body.comments[:2000], "evaluated_by": p.name, "evaluated_at": now_iso()}
    else:
        if body.marks is not None and body.marks < 0:
            raise HTTPException(400, "Marks cannot be negative")
        if hw.get("max_marks") and body.marks is not None and not (0 <= body.marks <= hw["max_marks"]):
            raise HTTPException(400, f"Marks must be between 0 and {hw['max_marks']}")
        upd = {"status": "Evaluated", "marks": body.marks, "comments": body.comments[:2000],
               "evaluated_by": p.name, "evaluated_at": now_iso()}
    await r.update("homework_submissions", {"id": sub["id"]}, upd)
    s = await r.find_one("students", {"id": body.student_id})
    msg = f"Homework \"{hw['title']}\" was returned for revision." if body.action == "return" else f"Homework \"{hw['title']}\" has been evaluated."
    await notify(p.tenant_id, "homework.evaluated", f"{msg} Regards [SCHOOL_CODE]", student=s, channels=("in_app",))
    await audit(p, "homework.evaluate", "homework", hid, body.action)
    return {"ok": True, "status": upd["status"]}


# ---------------- Diary ----------------

@router.get("/diary")
async def list_diary(section_id: Optional[str] = None, date_from: Optional[str] = None,
                     date_to: Optional[str] = None, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    f = {}
    scope = await _my_section_ids(r, p)
    if scope is not None:
        if not scope:
            return {"entries": [], "categories": DIARY_CATEGORIES}
        f["section_id"] = {"$in": scope}
    if section_id:
        if scope is not None and section_id not in scope:
            raise HTTPException(403, "Not your section")
        f["section_id"] = section_id
    if date_from or date_to:
        f["date"] = {}
        if date_from:
            f["date"]["$gte"] = date_from
        if date_to:
            f["date"]["$lte"] = date_to
    entries = await r.find("diary_entries", f, sort=[("date", -1), ("created_at", -1)], limit=400)
    is_family = p.has("parent", "student") and not (p.is_office or _mgr(p) or p.has("teacher"))
    kids_by_section = {}
    if is_family:
        for s in await _my_children(r, p):
            kids_by_section.setdefault(s.get("current", {}).get("section_id"), []).append({"id": s["id"], "name": s["name"]})
    if is_family:
        mine = {k["id"] for v in kids_by_section.values() for k in v}
        entries = [e for e in entries if not e.get("student_ids") or mine & set(e["student_ids"])]
    for e in entries:
        acks = e.get("acks") or []
        e["ack_count"] = len(acks)
        e["student_count"] = len(e.get("student_ids") or [])
        if is_family:
            kids = [k for k in kids_by_section.get(e["section_id"], []) if not e.get("student_ids") or k["id"] in e["student_ids"]]
            e["children"] = kids
            kid_ids = {k["id"] for k in kids}
            e["my_ack"] = any(a.get("student_id") in kid_ids for a in acks)
    return {"entries": entries, "categories": DIARY_CATEGORIES}


@router.post("/diary")
async def create_diary(body: DiaryIn, p: Principal = Depends(require("diary:manage"))):
    r = Repo(p)
    sec = await r.get("sections", body.section_id)
    if not await _can_teach(r, p, body.section_id):
        raise HTTPException(403, "You can only write diary entries for your own classes")
    if body.category not in DIARY_CATEGORIES:
        raise HTTPException(400, "Invalid category")
    if not body.title.strip():
        raise HTTPException(400, "Title is required")
    if not _valid_date(body.date):
        raise HTTPException(400, "Date must be a valid date (YYYY-MM-DD)")
    if body.student_ids:
        valid = {x["id"] for x in await r.find("students", {"id": {"$in": body.student_ids}, "current.section_id": body.section_id}, proj={"id": 1})}
        if valid != set(body.student_ids):
            raise HTTPException(400, "Some selected students are not in this section")
        names = [x["name"] for x in await r.find("students", {"id": {"$in": body.student_ids}}, proj={"name": 1})]
    doc = await r.insert("diary_entries", {"student_ids": body.student_ids, "student_names": names if body.student_ids else [],
        "section_id": body.section_id, "grade_id": sec["grade_id"], "date": body.date, "category": body.category,
        "title": body.title.strip()[:160], "content": body.content[:4000], "subject_id": body.subject_id,
        "teacher_id": p.user_id, "teacher": p.name, "acks": []})
    q = {"id": {"$in": body.student_ids}} if body.student_ids else {"current.section_id": body.section_id, "status": "Active"}
    for st in await r.find("students", q):
        await notify(p.tenant_id, "diary.new", f"Diary: {body.title.strip()[:80]} — {p.name}", student=st, channels=("in_app",))
    await audit(p, "diary.create", "diary", doc["id"], body.title)
    return doc


@router.post("/diary/{did}/ack")
async def ack_diary(did: str, body: dict, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    entry = await r.get("diary_entries", did)
    sid = body.get("student_id")
    kids = {s["id"] for s in await _my_children(r, p, entry["section_id"])}
    if sid not in kids:
        raise HTTPException(403, "You can only acknowledge for your own child")
    if not any(a.get("student_id") == sid for a in (entry.get("acks") or [])):
        await r.update("diary_entries", {"id": did}, push={"acks": {"student_id": sid, "by": p.name, "at": now_iso()}})
    await audit(p, "diary.ack", "diary", did)
    return {"ok": True}


@router.delete("/diary/{did}")
async def delete_diary(did: str, p: Principal = Depends(require("diary:manage"))):
    r = Repo(p)
    entry = await r.get("diary_entries", did)
    if not (_mgr(p) or entry["teacher_id"] == p.user_id):
        raise HTTPException(403, "Not allowed")
    await r.delete("diary_entries", {"id": did})
    await audit(p, "diary.delete", "diary", did)
    return {"ok": True}
