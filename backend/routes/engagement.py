import csv
import io
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from core import (require, current_principal, Principal, Repo, audit, notify, now_iso, today_str, student_scope,
                  visible_student, teacher_section_ids, class_section_ids, db)

router = APIRouter(tags=["engagement"])
ACH_FLOW = {"verify": ("Submitted", "Verified"), "approve": ("Verified", "Approved"), "publish": ("Approved", "Published")}


class HealthIn(BaseModel):
    date: str
    height_cm: float
    weight_kg: float
    vision: str = ""
    notes: str = ""


class ActivityIn(BaseModel):
    kind: str
    category: str
    name: str
    level: str = "School"
    position: str = "Participant"
    date: str


class AchievementIn(BaseModel):
    student_id: str
    title: str
    category: str
    level: str
    date: str
    description: str = ""
    evidence_url: str = ""


class AchActionIn(BaseModel):
    action: str
    hall_of_fame: bool = False
    note: str = ""


class OnlineClassIn(BaseModel):
    section_id: str
    subject_id: str
    title: str
    start_at: str
    duration_min: int = 40
    provider: str = "Google Meet"
    meeting_link: str


class MessageIn(BaseModel):
    title: str
    body: str
    audio_url: str = ""
    video_url: str = ""
    audience: str = "all"
    target_ids: List[str] = []


def _health_ok(p):
    return p.can("health:manage")


async def _current_year(r):
    ay = await r.find_one("academic_years", {"is_current": True})
    return (ay or {}).get("name", "")


@router.get("/health/{sid}")
async def get_health(sid: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    if not (_health_ok(p) or p.has("parent", "student")):
        raise HTTPException(403, "Health records are restricted to health staff and administrators")
    recs = await r.find("health_records", {"student_id": sid}, sort=[("date", 1)])
    await audit(p, "health.view", "student", sid)
    out = {"records": recs, "can_edit": _health_ok(p)}
    if _health_ok(p):
        out["medical"] = s.get("medical", "")
    return out


@router.post("/health/{sid}")
async def add_health(sid: str, body: HealthIn, p: Principal = Depends(require("health:manage"))):
    r = Repo(p)
    await visible_student(r, p, sid)
    if not (30 <= body.height_cm <= 230 and 5 <= body.weight_kg <= 200):
        raise HTTPException(400, "Height or weight out of range")
    bmi = round(body.weight_kg / ((body.height_cm / 100) ** 2), 1)
    year = await _current_year(r)
    doc = await r.insert("health_records", {**body.model_dump(), "student_id": sid, "bmi": bmi, "academic_year": year, "recorded_by": p.name})
    await audit(p, "health.edit", "student", sid, f"{body.date} {body.height_cm}cm {body.weight_kg}kg")
    return doc


@router.get("/health/{sid}/export")
async def export_health(sid: str, p: Principal = Depends(require("health:manage"))):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["student", "admission_no", "academic_year", "date", "height_cm", "weight_kg", "bmi", "vision", "notes"])
    for x in await r.find("health_records", {"student_id": sid}, sort=[("date", 1)]):
        w.writerow([s["name"], s["admission_no"], x["academic_year"], x["date"], x["height_cm"], x["weight_kg"], x["bmi"], x.get("vision", ""), x.get("notes", "")])
    await audit(p, "health.export", "student", sid)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=health_{s['admission_no'].replace('/', '-')}.csv"})


@router.get("/students/{sid}/activities")
async def list_activities(sid: str, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    await visible_student(r, p, sid)
    return {"activities": await r.find("activities", {"student_id": sid}, sort=[("date", -1)]),
            "achievements": await r.find("achievements", {"student_id": sid}, sort=[("date", -1)])}


@router.post("/students/{sid}/activities")
async def add_activity(sid: str, body: ActivityIn, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    if not (p.has("institution_admin", "principal") or s["current"]["section_id"] in await teacher_section_ids(r, p)):
        raise HTTPException(403, "Only staff can record activities")
    if body.kind not in ("Internal", "External"):
        raise HTTPException(400, "Kind must be Internal or External")
    doc = await r.insert("activities", {**body.model_dump(), "student_id": sid, "academic_year": await _current_year(r), "recorded_by": p.name})
    await audit(p, "activity.add", "student", sid, body.name)
    return doc


async def _ach_scope(r, p):
    if p.is_office:
        return {}
    ids = [s["id"] for s in await r.find("students", await student_scope(r, p), proj={"id": 1})]
    return {"student_id": {"$in": ids}}


@router.get("/achievements")
async def list_achievements(status: Optional[str] = None, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    f = await _ach_scope(r, p)
    if status:
        f["status"] = status
    return await r.find("achievements", f, sort=[("created_at", -1)])


@router.post("/achievements")
async def submit_achievement(body: AchievementIn, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    s = await visible_student(r, p, body.student_id)
    doc = await r.insert("achievements", {**body.model_dump(), "student_name": s["name"], "section_id": s["current"]["section_id"],
                                          "status": "Submitted", "hall_of_fame": False, "submitted_by": p.name,
                                          "history": [{"status": "Submitted", "by": p.name, "at": now_iso()}]})
    await audit(p, "achievement.submit", "achievement", doc["id"], body.title)
    return doc


@router.post("/achievements/{aid}/action")
async def achievement_action(aid: str, body: AchActionIn, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    a = await r.get("achievements", aid)
    if body.action == "reject":
        allowed = p.has("institution_admin", "principal") or a["section_id"] in await class_section_ids(r, p)
        if not allowed or a["status"] == "Published":
            raise HTTPException(403, "Not allowed")
        new = "Rejected"
    else:
        if body.action not in ACH_FLOW:
            raise HTTPException(400, "Unknown action")
        frm, new = ACH_FLOW[body.action]
        if body.action == "verify":
            ok = p.has("institution_admin", "principal") or a["section_id"] in await class_section_ids(r, p)
        else:
            ok = p.has("institution_admin", "principal")
        if not ok:
            raise HTTPException(403, "Not allowed for your role")
        if a["status"] != frm:
            raise HTTPException(400, f"Achievement must be {frm} to {body.action}")
    upd = {"status": new}
    if new == "Published":
        upd["hall_of_fame"] = body.hall_of_fame
        upd["published_at"] = now_iso()
        s = await r.find_one("students", {"id": a["student_id"]})
        await notify(p.tenant_id, "achievement.published", f"Congratulations! {a['student_name']}'s achievement \"{a['title']}\" is now on the student profile. Regards [SCHOOL_CODE]", student=s)
    await r.update("achievements", {"id": aid}, upd, push={"history": {"status": new, "by": p.name, "at": now_iso(), "note": body.note}})
    await audit(p, f"achievement.{body.action}", "achievement", aid)
    return {"ok": True, "status": new}


@router.get("/hall-of-fame")
async def hall_of_fame(p: Principal = Depends(current_principal)):
    r = Repo(p)
    rows = await r.find("achievements", {"status": "Published", "hall_of_fame": True}, sort=[("date", -1)])
    grades = {g["id"]: g["name"] for g in await r.find("grades")}
    secs = {s["id"]: f"{grades.get(s['grade_id'], '')}-{s['name']}" for s in await r.find("sections")}
    return [{k: x.get(k) for k in ("id", "title", "category", "level", "date", "description", "student_name")} | {"class": secs.get(x["section_id"], "")} for x in rows]


async def _class_scope(r, p):
    if p.is_office:
        return {}
    ors = []
    if p.has("teacher"):
        ors.append({"section_id": {"$in": await teacher_section_ids(r, p)}})
    if p.has("parent", "student"):
        secs = [(s.get("current") or {}).get("section_id") for s in await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]})]
        secs = [x for x in secs if x]
        ors.append({"section_id": {"$in": secs}})
    return {"$or": ors} if ors else {"id": "__none__"}


@router.get("/online-classes")
async def list_online(p: Principal = Depends(current_principal)):
    r = Repo(p)
    rows = await r.find("online_classes", await _class_scope(r, p), sort=[("start_at", -1)], limit=200)
    my_kids = {s["id"] for s in await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]}, proj={"id": 1})}
    for x in rows:
        x["attended_count"] = len(x.get("attendance", []))
        x["my_children_attended"] = [sid for sid in x.get("attendance", []) if sid in my_kids]
        if not (p.is_office or p.has("teacher")):
            x.pop("attendance", None)
    return rows


@router.post("/online-classes")
async def create_online(body: OnlineClassIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    ok = p.has("institution_admin", "principal") or await r.find_one("assignments", {"section_id": body.section_id, "subject_id": body.subject_id, "teacher_id": p.user_id})
    if not ok:
        raise HTTPException(403, "Only the assigned subject teacher or an admin can schedule this class")
    if not body.meeting_link.startswith("https://"):
        raise HTTPException(400, "Meeting link must start with https://")
    doc = await r.insert("online_classes", {**body.model_dump(), "teacher_id": p.user_id, "teacher": p.name, "attendance": [],
                                           "recording_status": "Not available", "recording_url": ""})
    for s in await r.find("students", {"current.section_id": body.section_id, "status": "Active"}):
        await notify(p.tenant_id, "online_class.scheduled", f"Online class \"{body.title}\" on {body.start_at.replace('T', ' ')} ({body.provider}). Join from the portal. Regards [SCHOOL_CODE]", student=s, channels=("in_app",))
    await audit(p, "online_class.create", "online_class", doc["id"], body.title)
    return doc


@router.patch("/online-classes/{cid}")
async def update_online(cid: str, body: dict, p: Principal = Depends(current_principal)):
    r = Repo(p)
    c = await r.get("online_classes", cid)
    if not (p.has("institution_admin", "principal") or c["teacher_id"] == p.user_id):
        raise HTTPException(403, "Not allowed")
    upd = {k: body[k] for k in ("recording_url", "recording_status") if k in body}
    if upd.get("recording_url") and not str(upd["recording_url"]).startswith("https://"):
        raise HTTPException(400, "Recording link must start with https://")
    if upd.get("recording_status") and upd["recording_status"] not in ("Not available", "Processing", "Available"):
        raise HTTPException(400, "Invalid recording status")
    await r.update("online_classes", {"id": cid}, upd)
    return {"ok": True}


@router.post("/online-classes/{cid}/join")
async def join_online(cid: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    c = await r.find_one("online_classes", {"$and": [{"id": cid}, await _class_scope(r, p)]})
    if not c:
        raise HTTPException(404, "Class not found")
    kids = await r.find("students", {"user_id": p.user_id, "current.section_id": c["section_id"]})
    for k in kids:
        await db.online_classes.update_one({"id": cid, "tenant_id": p.tenant_id}, {"$addToSet": {"attendance": k["id"]}})
    return {"meeting_link": c["meeting_link"], "attendance_recorded": bool(kids)}


async def _audience_filter(r, p):
    ors = [{"audience": "all"}]
    if p.has("teacher", "institution_admin", "principal", "admission_staff"):
        ors.append({"audience": "staff"})
    kids = await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]})
    if p.has("parent"):
        ors.append({"audience": "parents"})
    if p.has("student"):
        ors.append({"audience": "students"})
    if kids:
        ors.append({"audience": "grade", "target_ids": {"$in": [(k.get("current") or {}).get("grade_id") for k in kids if (k.get("current") or {}).get("grade_id")]}})
        ors.append({"audience": "section", "target_ids": {"$in": [(k.get("current") or {}).get("section_id") for k in kids if (k.get("current") or {}).get("section_id")]}})
    if p.has("teacher"):
        secs = await r.find("sections", {"id": {"$in": await teacher_section_ids(r, p)}})
        ors.append({"audience": "section", "target_ids": {"$in": [s["id"] for s in secs]}})
        ors.append({"audience": "grade", "target_ids": {"$in": [s["grade_id"] for s in secs]}})
    return {} if p.has("institution_admin", "principal") else {"$or": ors}


@router.get("/principal-messages")
async def list_messages(p: Principal = Depends(current_principal)):
    r = Repo(p)
    return await r.find("principal_messages", await _audience_filter(r, p), sort=[("created_at", -1)], limit=50)


@router.post("/principal-messages")
async def publish_message(body: MessageIn, p: Principal = Depends(require("messages:publish"))):
    r = Repo(p)
    if body.audience not in ("all", "staff", "parents", "students", "grade", "section"):
        raise HTTPException(400, "Invalid audience")
    if body.audience in ("grade", "section") and not body.target_ids:
        raise HTTPException(400, "Choose at least one grade or section")
    for u in (body.audio_url, body.video_url):
        if u and not u.startswith("https://"):
            raise HTTPException(400, "Audio/video links must start with https://")
    doc = await r.insert("principal_messages", {**body.model_dump(), "author": p.name, "published_at": now_iso()})
    await audit(p, "principal_message.publish", "message", doc["id"], f"{body.audience}: {body.title}")
    return doc


@router.get("/export/students.csv")
async def export_students(include_contacts: bool = False, p: Principal = Depends(require("data:export"))):
    r = Repo(p)
    grades = {g["id"]: g["name"] for g in await r.find("grades")}
    secs = {s["id"]: s["name"] for s in await r.find("sections")}
    buf = io.StringIO()
    w = csv.writer(buf)
    cols = ["admission_no", "name", "gender", "dob", "class", "roll_no", "status", "admission_date"] + (["parent_name", "parent_mobile", "parent_email"] if include_contacts else [])
    w.writerow(cols)
    n = 0
    for s in await r.find("students", {"status": {"$ne": "Archived"}}, sort=[("admission_no", 1)]):
        c = s["current"]
        row = [s["admission_no"], s["name"], s.get("gender"), s.get("dob"), f"{grades.get(c['grade_id'], '')}-{secs.get(c['section_id'], '')}", c.get("roll_no"), s["status"], s.get("admission_date")]
        if include_contacts:
            row += [s.get("parent_name"), s.get("parent_mobile"), s.get("parent_email")]
        w.writerow(row)
        n += 1
    await audit(p, "student.export", "students", "", f"{n} rows; contacts={'yes' if include_contacts else 'no'}; medical/health excluded")
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=students_{today_str()}.csv"})
