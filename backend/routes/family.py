import re
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from core import now, current_principal, Principal, Repo, audit, visible_student, now_iso, today_str, db, notify, sms_configured, verify_password, new_id
from pdfgen import build_pdf, wrap

router = APIRouter(tags=["family"])

EVENT_CATS = ["Celebration", "Sports", "Cultural", "Inter-house", "School opening", "Monthly activity", "Holiday", "Vacation",
              "Examination", "Competitive exam", "Meeting", "Other"]
NOTIF_TYPES = [("fee", "Fee notifications"), ("event", "Events & activities"), ("exam", "Examinations & date sheets"),
               ("holiday", "Holidays"), ("announcement", "General announcements"), ("attendance", "Attendance alerts"),
               ("homework", "Homework & diary"), ("other", "Other school notifications")]
LINKS = [("fee", "/app/fees"), ("event", "/app/events"), ("holiday", "/app/events"), ("exam", "/app/datesheets"), ("datesheet", "/app/datesheets"),
         ("result", "/app/report-cards"), ("homework", "/app/homework"), ("diary", "/app/diary"), ("leave", "/app/leaves"),
         ("attendance", "/app/attendance-calendar"), ("health", "/app/health"), ("meals", "/app/meals/child"), ("circular", "/app/circulars"),
         ("announcement", "/app/circulars"), ("library", "/app/library"), ("timetable", "/app/timetable"), ("birthday", "/app/birthdays")]
SMS_CATS = [("fee.payment", "Fee payment"), ("fee", "Fee reminder"), ("activity", "Extracurricular payment"), ("announcement", "Announcement"),
            ("circular", "Announcement"), ("event", "Events & activities"), ("holiday", "Events & activities"), ("exam", "Examinations"),
            ("result", "Examinations"), ("attendance", "Attendance"), ("leave", "Attendance"), ("health", "Health")]


def _manager(p: Principal):
    return p.is_office or p.has("institution_admin", "principal", "vice_principal", "campus_admin")


async def _kids(r: Repo, p: Principal):
    return await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]})


def _link(event):
    return next((u for k, u in LINKS if event.startswith(k)), None)


def _sms_cat(event):
    return next((c for k, c in SMS_CATS if event.startswith(k)), "Other")


def _valid(d, what="date"):
    try:
        date.fromisoformat(d)
    except (TypeError, ValueError):
        raise HTTPException(400, f"Invalid {what}")


# ---------------- Events & school calendar ----------------

class EventIn(BaseModel):
    title: str = Field(min_length=2, max_length=140)
    category: str
    start_date: str
    end_date: str = ""
    start_time: str = ""
    end_time: str = ""
    venue: str = Field("", max_length=140)
    description: str = Field("", max_length=3000)
    grade_ids: List[str] = []
    notify: bool = False


def _check_event(b: EventIn):
    if b.category not in EVENT_CATS:
        raise HTTPException(400, "Unknown category")
    _valid(b.start_date, "start date")
    if b.end_date:
        _valid(b.end_date, "end date")
        if b.end_date < b.start_date:
            raise HTTPException(400, "End date cannot be before the start date")
    for t in (b.start_time, b.end_time):
        if t and not re.fullmatch(r"\d{2}:\d{2}", t):
            raise HTTPException(400, "Time must be HH:MM")


@router.get("/events")
async def list_events(month: Optional[str] = None, scope: Optional[str] = None, category: Optional[str] = None,
                      student_id: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    q = {"is_deleted": False}
    if category:
        q["category"] = category
    if not _manager(p) and not p.has("teacher"):
        kids = [await visible_student(r, p, student_id)] if student_id else await _kids(r, p)
        gids = [k.get("current", {}).get("grade_id") for k in kids if k.get("current", {}).get("grade_id")]
        q["$or"] = [{"grade_ids": []}, {"grade_ids": {"$in": gids}}]
    t = today_str()
    if month:
        _valid(f"{month}-01", "month")
        q["start_date"] = {"$lte": f"{month}-31"}
        q["$and"] = [{"$or": [{"end_date": {"$gte": f"{month}-01"}}, {"start_date": {"$gte": f"{month}-01"}}]}]
    elif scope == "upcoming":
        q["$and"] = [{"$or": [{"start_date": {"$gte": t}}, {"end_date": {"$gte": t}}]}]
    elif scope == "past":
        q["start_date"] = {"$lt": t}
        q["$and"] = [{"$or": [{"end_date": ""}, {"end_date": {"$lt": t}}]}]
    rows = await r.find("events", q, sort=[("start_date", -1 if scope == "past" else 1), ("start_time", 1)], limit=500)
    grades = {g["id"]: g["name"] for g in await r.find("grades", {})}
    for e in rows:
        e["audience"] = ", ".join(grades.get(g, "") for g in e.get("grade_ids", [])) or "Whole school"
        e["is_past"] = (e.get("end_date") or e["start_date"]) < t
    return {"events": rows, "categories": EVENT_CATS, "can_manage": _manager(p), "today": t}


@router.post("/events")
async def add_event(body: EventIn, p: Principal = Depends(current_principal)):
    if not _manager(p):
        raise HTTPException(403, "Only admins can add events")
    _check_event(body)
    r = Repo(p)
    doc = await r.insert("events", {**body.model_dump(exclude={"notify"}), "created_by": p.name, "is_deleted": False})
    if body.notify:
        await _broadcast(r, p, "holiday" if body.category in ("Holiday", "Vacation") else "exam" if "xam" in body.category else "event",
                         f"{body.title} on {date.fromisoformat(body.start_date):%d %b %Y}{f' at {body.venue}' if body.venue else ''}. [SCHOOL_CODE]", body.grade_ids)
    await audit(p, "event.add", "event", doc["id"], body.title)
    return doc


@router.put("/events/{eid}")
async def edit_event(eid: str, body: EventIn, p: Principal = Depends(current_principal)):
    if not _manager(p):
        raise HTTPException(403, "Only admins can edit events")
    _check_event(body)
    r = Repo(p)
    await r.get("events", eid, {"is_deleted": False})
    await r.update("events", {"id": eid}, {**body.model_dump(exclude={"notify"}), "updated_at": now_iso(), "updated_by": p.name})
    await audit(p, "event.edit", "event", eid, body.title)
    return {"ok": True}


@router.delete("/events/{eid}")
async def remove_event(eid: str, p: Principal = Depends(current_principal)):
    if not _manager(p):
        raise HTTPException(403, "Only admins can remove events")
    r = Repo(p)
    await r.get("events", eid, {"is_deleted": False})
    await r.update("events", {"id": eid}, {"is_deleted": True, "deleted_at": now_iso(), "deleted_by": p.user_id})
    await audit(p, "event.remove", "event", eid)
    return {"ok": True}


# ---------------- Notifications: configuration + centre ----------------

async def _rules(r: Repo):
    have = {x["type"]: x for x in await r.find("notification_rules", {})}
    out = []
    for k, label in NOTIF_TYPES:
        out.append(have.get(k) or {"type": k, "label": label, "audience": "Parents & students", "channels": ["in_app"] + (["sms"] if k in ("fee", "holiday", "exam") else []),
                                    "active": True, "template": ""})
    return out


async def _broadcast(r: Repo, p: Principal, ntype, message, grade_ids=None):
    rule = next(x for x in await _rules(r) if x["type"] == ntype)
    if not rule["active"]:
        return 0
    msg = rule.get("template") or message
    n = 0
    if rule["audience"] in ("Staff", "Everyone"):
        staff = await db.users.find({"tenant_id": p.tenant_id, "active": {"$ne": False}, "roles": {"$nin": ["parent", "student"]}}, {"_id": 0, "user_id": 1, "name": 1}).to_list(2000)
        if staff:
            await db.notifications.insert_many([{"id": new_id(), "tenant_id": p.tenant_id, "channel": "in_app", "event": f"{ntype}.broadcast", "to": u["name"],
                                                 "user_id": u["user_id"], "student_id": None, "student_name": "Staff", "message": msg, "status": "Delivered", "created_at": now_iso()} for u in staff])
        n += len(staff)
    if rule["audience"] != "Staff":
        q = {"status": "Active"}
        if grade_ids:
            q["current.grade_id"] = {"$in": grade_ids}
        studs = await r.find("students", q)
        for s in studs:
            await notify(p.tenant_id, f"{ntype}.broadcast", msg, student=s, channels=tuple(rule["channels"]))
        n += len(studs)
    return n


@router.get("/notification-rules")
async def get_rules(p: Principal = Depends(current_principal)):
    if not _manager(p):
        raise HTTPException(403, "Only admins can configure notifications")
    return {"rules": await _rules(Repo(p)), "channels": ["in_app", "sms", "email", "whatsapp"],
            "audiences": ["Parents & students", "Parents only", "Staff", "Everyone"], "sms_ready": sms_configured()}


class RuleIn(BaseModel):
    label: str = Field(min_length=2, max_length=80)
    audience: str
    channels: List[str]
    active: bool
    template: str = Field("", max_length=500)


@router.put("/notification-rules/{ntype}")
async def put_rule(ntype: str, body: RuleIn, p: Principal = Depends(current_principal)):
    if not _manager(p):
        raise HTTPException(403, "Only admins can configure notifications")
    if ntype not in dict(NOTIF_TYPES):
        raise HTTPException(404, "Unknown notification type")
    if not body.channels or any(c not in ("in_app", "sms", "email", "whatsapp") for c in body.channels):
        raise HTTPException(400, "Pick at least one valid channel")
    r = Repo(p)
    if await r.find_one("notification_rules", {"type": ntype}):
        await r.update("notification_rules", {"type": ntype}, {**body.model_dump(), "updated_by": p.name, "updated_at": now_iso()})
    else:
        await r.insert("notification_rules", {"type": ntype, **body.model_dump(), "updated_by": p.name})
    await audit(p, "notification.rule", "notification_rule", ntype, f"{'on' if body.active else 'off'} {','.join(body.channels)}")
    return {"ok": True}


class SendIn(BaseModel):
    type: str
    message: str = Field(min_length=3, max_length=500)
    grade_ids: List[str] = []


@router.post("/notifications/send")
async def send_now(body: SendIn, p: Principal = Depends(current_principal)):
    if not _manager(p):
        raise HTTPException(403, "Only admins can send notifications")
    if body.type not in dict(NOTIF_TYPES):
        raise HTTPException(400, "Unknown type")
    n = await _broadcast(Repo(p), p, body.type, body.message, body.grade_ids)
    await audit(p, "notification.send", "notification_rule", body.type, f"{n} students")
    return {"ok": True, "students": n, "note": "" if n else "This notification type is switched off"}


@router.get("/notifications/centre")
async def centre(student_id: Optional[str] = None, unread: bool = False, p: Principal = Depends(current_principal)):
    r = Repo(p)
    kids = await _kids(r, p)
    ids = [k["id"] for k in kids]
    if student_id:
        if student_id not in ids:
            raise HTTPException(404, "Student not found")
        ids = [student_id]
    q = {"channel": "in_app", "$or": [{"student_id": {"$in": ids}}, {"user_id": p.user_id}]}
    if unread:
        q["read_by"] = {"$ne": p.user_id}
    rows = await r.find("notifications", q, sort=[("created_at", -1)], limit=300,
                        proj={"id": 1, "message": 1, "event": 1, "student_id": 1, "student_name": 1, "created_at": 1, "read_by": 1})
    for x in rows:
        x["read"] = p.user_id in (x.pop("read_by", None) or [])
        x["link"] = _link(x["event"])
        x["type"] = x["event"].split(".")[0]
    unread_n = await db.notifications.count_documents({"tenant_id": p.tenant_id, "channel": "in_app", "read_by": {"$ne": p.user_id},
                                                       "$or": [{"student_id": {"$in": ids}}, {"user_id": p.user_id}]})
    return {"notifications": rows, "unread": unread_n}


class ReadIn(BaseModel):
    ids: List[str] = []
    all: bool = False


@router.post("/notifications/read")
async def mark_read(body: ReadIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    ids = [k["id"] for k in await _kids(r, p)]
    q = {"tenant_id": p.tenant_id, "channel": "in_app", "$or": [{"student_id": {"$in": ids}}, {"user_id": p.user_id}]}
    if not body.all:
        q["id"] = {"$in": body.ids[:200]}
    res = await db.notifications.update_many(q, {"$addToSet": {"read_by": p.user_id}})
    return {"ok": True, "updated": res.modified_count}


# ---------------- SMS history ----------------

@router.get("/sms-history")
async def sms_history(student_id: Optional[str] = None, category: Optional[str] = None, date_from: Optional[str] = None,
                      date_to: Optional[str] = None, q: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if student_id:
        ids = [(await visible_student(r, p, student_id))["id"]]
    else:
        ids = [k["id"] for k in await _kids(r, p)]
    f = {"channel": "sms", "student_id": {"$in": ids}}
    for d in (date_from, date_to):
        if d:
            _valid(d)
    if date_from or date_to:
        f["created_at"] = {**({"$gte": date_from} if date_from else {}), **({"$lte": f"{date_to}T23:59:59"} if date_to else {})}
    if q:
        f["message"] = {"$regex": re.escape(q[:60]), "$options": "i"}
    rows = await r.find("notifications", f, sort=[("created_at", -1)], limit=500,
                        proj={"id": 1, "message": 1, "event": 1, "student_name": 1, "student_id": 1, "status": 1, "created_at": 1, "to": 1})
    for x in rows:
        x["category"] = _sms_cat(x["event"])
        s = x.get("status", "")
        x["delivery"] = "delivered" if s in ("Delivered", "Sent") else "failed" if s.startswith("Failed") or s == "Undelivered" else "pending" if s in ("Queued", "Sending", "Pending") else "not_sent"
    if category:
        rows = [x for x in rows if x["category"] == category]
    cats = sorted({c for _, c in SMS_CATS} | {"Other"})
    return {"messages": rows, "categories": cats, "sms_ready": sms_configured()}


# ---------------- Birthdays (month-wise, classmates) ----------------

@router.get("/birthdays/month")
async def birthdays_month(month: int = 0, student_id: Optional[str] = None, section_id: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    m = month or date.today().month
    if not 1 <= m <= 12:
        raise HTTPException(400, "Month must be 1-12")
    if _manager(p) or p.has("teacher"):
        secs = await r.find("sections", {} if _manager(p) else {"class_teacher_id": p.user_id})
        if p.has("teacher") and not _manager(p):
            taught = {a["section_id"] for a in await r.find("assignments", {"teacher_id": p.user_id})}
            secs = await r.find("sections", {"id": {"$in": list(taught | {s["id"] for s in secs})}})
        allowed = [s["id"] for s in secs]
        sec_ids = [section_id] if section_id in allowed else allowed[:1] if not section_id else []
        if section_id and section_id not in allowed:
            raise HTTPException(403, "Not your class")
        mine = set()
    else:
        kids = [await visible_student(r, p, student_id)] if student_id else (await _kids(r, p))[:1]
        sec_ids = [k["current"]["section_id"] for k in kids if k.get("current", {}).get("section_id")]
        mine = {k["id"] for k in kids}
        allowed = sec_ids
    grades = {g["id"]: g["name"] for g in await r.find("grades", {})}
    sections = [{"id": s["id"], "name": f"{grades.get(s['grade_id'], '')}-{s['name']}"} for s in await r.find("sections", {"id": {"$in": allowed}})]
    mates = await r.find("students", {"status": {"$in": ["Active", "Onboarding"]}, "current.section_id": {"$in": sec_ids}}, proj={"id": 1, "name": 1, "dob": 1, "photo": 1, "photo_url": 1})
    out = []
    for s in mates:
        try:
            d = date.fromisoformat(s.get("dob") or "")
        except ValueError:
            continue
        if d.month == m:
            out.append({"id": s["id"], "name": s["name"], "day": d.day, "label": f"{d:%d %B}", "photo": s.get("photo") or s.get("photo_url") or "", "is_mine": s["id"] in mine})
    out.sort(key=lambda x: (x["day"], x["name"]))
    return {"month": m, "birthdays": out, "sections": sections, "section_id": sec_ids[0] if sec_ids else None, "today": today_str()}


# ---------------- My teachers ----------------

@router.get("/my-teachers/{sid}")
async def my_teachers(sid: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    sec_id = s.get("current", {}).get("section_id")
    sec = await r.find_one("sections", {"id": sec_id}) or {}
    grade = await r.find_one("grades", {"id": sec.get("grade_id")}) or {}
    label = f"{grade.get('name', '')}-{sec.get('name', '')}" if sec else ""
    subs = {x["id"]: x["name"] for x in await r.find("subjects", {})}
    rows = await r.find("assignments", {"section_id": sec_id}) if sec_id else []
    if not rows and sec_id:
        seen = {}
        for t in await r.find("timetable_slots", {"section_id": sec_id, "teacher_id": {"$nin": [None, ""]}}):
            seen.setdefault((t["teacher_id"], t.get("subject_id")), t)
        rows = [{"teacher_id": a, "subject_id": b} for a, b in seen]
    tids = {x["teacher_id"] for x in rows} | ({sec["class_teacher_id"]} if sec.get("class_teacher_id") else set())
    users = {u["user_id"]: u for u in await db.users.find({"tenant_id": p.tenant_id, "user_id": {"$in": list(tids)}},
                                                          {"_id": 0, "user_id": 1, "name": 1, "picture": 1, "photo": 1, "designation": 1, "email": 1}).to_list(100)}

    def card(tid, subjects):
        u = users.get(tid, {})
        return {"id": tid, "name": u.get("name", "Teacher"), "photo": u.get("photo") or u.get("picture") or "", "email": u.get("email", ""),
                "designation": u.get("designation") or ("Class Teacher" if tid == sec.get("class_teacher_id") else "Subject Teacher"),
                "subjects": sorted(subjects), "class": label}
    by = {}
    for x in rows:
        by.setdefault(x["teacher_id"], set()).add(subs.get(x.get("subject_id"), ""))
    ct = card(sec["class_teacher_id"], by.get(sec["class_teacher_id"], set()) - {""}) if sec.get("class_teacher_id") else None
    return {"student": {"id": s["id"], "name": s["name"], "class": label}, "class_teacher": ct,
            "subject_teachers": sorted([card(t, v - {""}) for t, v in by.items()], key=lambda x: x["subjects"][:1] or [""])}


# ---------------- Student profile & account ----------------

PROFILE_FIELDS = ["admission_no", "name", "dob", "blood_group", "address", "city", "state", "pincode", "gender", "house",
                  "father_name", "mother_name", "father_mobile", "mother_mobile", "parent_email"]


@router.get("/student-profile/{sid}")
async def student_profile(sid: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    cur = s.get("current") or {}
    sec = await r.find_one("sections", {"id": cur.get("section_id")}) or {}
    grade = await r.find_one("grades", {"id": cur.get("grade_id")}) or {}
    out = {k: s.get(k, "") for k in PROFILE_FIELDS}
    out.update({"id": s["id"], "photo": s.get("photo") or s.get("photo_url") or "", "class": grade.get("name", ""), "section": sec.get("name", ""),
                "roll_no": cur.get("roll_no", ""), "academic_year": cur.get("academic_year", ""), "status": s.get("status", "")})
    if not out["father_name"] and s.get("guardian_relation", "Father") == "Father":
        out["father_name"] = s.get("parent_name", "")
    if not out["father_mobile"]:
        out["father_mobile"] = s.get("parent_mobile", "")
    return out


class LinkIn(BaseModel):
    admission_no: str = Field(min_length=3, max_length=40)
    dob: str


@router.post("/family/link-child")
async def link_child(body: LinkIn, p: Principal = Depends(current_principal)):
    if not p.has("parent") or _manager(p) or p.has("teacher"):
        raise HTTPException(403, "Sign in with the parent account to add a profile")
    _valid(body.dob, "date of birth")
    r = Repo(p)
    s = await r.find_one("students", {"admission_no": {"$regex": f"^{re.escape(body.admission_no.strip())}$", "$options": "i"}, "dob": body.dob})
    if not s:
        raise HTTPException(404, "No student found with that admission number and date of birth")
    if p.user_id in (s.get("parent_user_ids") or []):
        raise HTTPException(400, f"{s['name']} is already linked to your account")
    await db.students.update_one({"tenant_id": p.tenant_id, "id": s["id"]}, {"$addToSet": {"parent_user_ids": p.user_id}})
    await db.users.update_one({"user_id": p.user_id}, {"$addToSet": {"roles": "parent"}})
    await audit(p, "family.link_child", "student", s["id"], s["name"])
    return {"ok": True, "student": {"id": s["id"], "name": s["name"]}}


class MergeIn(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=200)


@router.post("/family/merge-account")
async def merge_account(body: MergeIn, request: Request, p: Principal = Depends(current_principal)):
    if not p.has("parent") or _manager(p) or p.has("teacher"):
        raise HTTPException(403, "Sign in with the parent account to merge a student login into it")
    other = await db.users.find_one({"tenant_id": p.tenant_id, "email": body.email.strip().lower()}, {"_id": 0})
    if not other or other["user_id"] == p.user_id or not verify_password(body.password, other.get("password_hash", "")):
        raise HTTPException(400, "Email or password is incorrect")
    if other.get("merged_into"):
        raise HTTPException(400, "That account is already merged")
    if set(other.get("roles", [])) - {"student", "parent"}:
        raise HTTPException(400, "Only student or parent logins can be merged into a parent account")
    kids = await db.students.find({"tenant_id": p.tenant_id, "$or": [{"user_id": other["user_id"]}, {"parent_user_ids": other["user_id"]}]}, {"_id": 0, "id": 1, "name": 1}).to_list(20)
    if not kids:
        raise HTTPException(400, "That account has no linked student to merge")
    ids = [k["id"] for k in kids]
    await db.students.update_many({"tenant_id": p.tenant_id, "id": {"$in": ids}}, {"$addToSet": {"parent_user_ids": p.user_id}})
    await db.students.update_many({"tenant_id": p.tenant_id, "id": {"$in": ids}, "user_id": other["user_id"]}, {"$set": {"user_id": None, "merged_login": other["user_id"]}})
    await db.students.update_many({"tenant_id": p.tenant_id, "id": {"$in": ids}}, {"$pull": {"parent_user_ids": other["user_id"]}})
    await db.users.update_one({"user_id": other["user_id"]}, {"$set": {"active": False, "merged_into": p.user_id, "merged_at": now_iso()}})
    await db.user_sessions.update_many({"user_id": other["user_id"]}, {"$set": {"expires_at": now()}})
    await audit(p, "family.merge_account", "user", other["user_id"], ", ".join(k["name"] for k in kids))
    return {"ok": True, "merged": [k["name"] for k in kids]}


# ---------------- Date sheet PDF (mobile download) ----------------

@router.get("/datesheets/{eid}/pdf")
async def datesheet_pdf(eid: str, student_id: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    ex = await r.get("exams", eid)
    student = None
    if student_id:
        student = await visible_student(r, p, student_id)
        if student.get("current", {}).get("grade_id") != ex["grade_id"]:
            raise HTTPException(400, "This student is not in the exam's class")
    elif not (_manager(p) or p.has("teacher")):
        kids = [k for k in await _kids(r, p) if k.get("current", {}).get("grade_id") == ex["grade_id"]]
        if not kids:
            raise HTTPException(404, "Exam not found")
        student = kids[0]
    tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0, "name": 1}) or {}
    grade = await r.find_one("grades", {"id": ex["grade_id"]}) or {}
    subs = {s["id"]: s["name"] for s in await r.find("subjects", {})}
    lines = [("F2", 16, tenant.get("name", "")), ("F2", 13, f"Date sheet - {ex['name']}"),
             ("F1", 10, grade.get("name", "") + (f"  |  {student['name']}  |  Adm. no. {student.get('admission_no', '')}" if student else "")),
             ("F1", 10, "-" * 110), ("F2", 10, "Date", 48, 1), ("F2", 10, "Day", 140, 1), ("F2", 10, "Subject", 200, 1), ("F2", 10, "Time", 390, 1), ("F2", 10, "Room", 470)]
    for e in sorted(ex.get("datesheet") or [], key=lambda x: (x["date"], x.get("time", ""))):
        d = date.fromisoformat(e["date"])
        dur = int(e.get("duration_min") or 0)
        lines += [("F1", 10, f"{d:%d %b %Y}", 48, 1), ("F1", 10, f"{d:%a}", 140, 1), ("F1", 10, subs.get(e["subject_id"], "-")[:34], 200, 1),
                  ("F1", 10, f"{e.get('time', '')}{f' ({dur} min)' if dur else ''}", 390, 1), ("F1", 10, (e.get("room") or "-")[:22], 470)]
    lines += [("F1", 8, ""), *[("F3", 9, w) for w in wrap("Students must report 15 minutes before the exam with their admit card. Electronic devices are not allowed in the exam hall.", 110)]]
    pdf = build_pdf(lines)
    name = re.sub(r"[^A-Za-z0-9]+", "-", f"Datesheet {ex['name']} {grade.get('name', '')}").strip("-")
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})
