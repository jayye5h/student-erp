import re
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from core import current_principal, Principal, Repo, audit, notify, today_str, next_seq, db
from routes.admissions import link_parent, MOBILE

router = APIRouter(prefix="/coaching", tags=["coaching"])
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
MANAGERS = ("institution_admin", "principal")
OFFICE = ("institution_admin", "principal", "admission_staff")


async def coaching(p: Principal = Depends(current_principal)):
    t = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0, "type": 1}) if p.tenant_id else None
    if not t or t.get("type") != "Coaching Institute":
        raise HTTPException(403, "Courses and batches are only available for coaching institutes")
    return p


def need(p, roles):
    if not p.has(*roles):
        raise HTTPException(403, "You do not have permission for this action")


class CourseIn(BaseModel):
    name: str
    duration_months: int = 12
    subjects: list[str] = []
    description: str = ""


class BatchIn(BaseModel):
    course_id: str
    name: str
    days: list[str]
    start_time: str
    end_time: str
    teacher_id: str
    capacity: int = 30
    start_date: str = ""


class EnrolIn(BaseModel):
    student_id: Optional[str] = None
    name: str = ""
    dob: str = ""
    parent_name: str = ""
    parent_mobile: str = ""
    parent_email: str = ""


class AttIn(BaseModel):
    date: str
    records: dict[str, str]


def _course(body: CourseIn):
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Course name is required")
    if not 1 <= body.duration_months <= 60:
        raise HTTPException(400, "Duration must be 1-60 months")
    return {"name": name[:80], "duration_months": body.duration_months, "description": body.description.strip()[:500],
            "subjects": [s.strip()[:40] for s in body.subjects if s.strip()][:20]}


@router.get("/courses")
async def list_courses(p: Principal = Depends(coaching)):
    r = Repo(p)
    out = await r.find("courses", sort=[("name", 1)])
    for c in out:
        c["batches"] = await r.count("batches", {"course_id": c["id"]})
    return out


@router.post("/courses")
async def create_course(body: CourseIn, p: Principal = Depends(coaching)):
    need(p, MANAGERS)
    r = Repo(p)
    doc = _course(body)
    if await r.find_one("courses", {"name": {"$regex": f"^{re.escape(doc['name'])}$", "$options": "i"}}):
        raise HTTPException(409, "A course with this name already exists")
    c = await r.insert("courses", doc)
    await audit(p, "coaching.course.create", "course", c["id"], c["name"])
    return c


@router.put("/courses/{cid}")
async def update_course(cid: str, body: CourseIn, p: Principal = Depends(coaching)):
    need(p, MANAGERS)
    r = Repo(p)
    await r.get("courses", cid)
    await r.update("courses", {"id": cid}, _course(body))
    await audit(p, "coaching.course.update", "course", cid)
    return await r.get("courses", cid)


@router.delete("/courses/{cid}")
async def delete_course(cid: str, p: Principal = Depends(coaching)):
    need(p, MANAGERS)
    r = Repo(p)
    await r.get("courses", cid)
    if await r.count("batches", {"course_id": cid}):
        raise HTTPException(400, "Course has batches; delete them first")
    await r.delete("courses", {"id": cid})
    await audit(p, "coaching.course.delete", "course", cid)
    return {"ok": True}


async def _batch_doc(r, body: BatchIn, bid=None):
    if not await r.find_one("courses", {"id": body.course_id}):
        raise HTTPException(400, "Choose a valid course")
    teacher = await r.find_one("users", {"user_id": body.teacher_id, "roles": "teacher"})
    if not teacher:
        raise HTTPException(400, "Choose a valid teacher")
    days = [d for d in DAYS if d in body.days]
    if not body.name.strip() or not days:
        raise HTTPException(400, "Batch name and at least one day are required")
    if not TIME.match(body.start_time) or not TIME.match(body.end_time) or body.end_time <= body.start_time:
        raise HTTPException(400, "End time must be after start time (HH:MM)")
    if not 1 <= body.capacity <= 500:
        raise HTTPException(400, "Seat limit must be 1-500")
    for b in await r.find("batches", {"teacher_id": body.teacher_id, "id": {"$ne": bid}}):
        if set(days) & set(b["days"]) and body.start_time < b["end_time"] and b["start_time"] < body.end_time:
            raise HTTPException(409, f"{teacher['name']} already teaches {b['name']} at that time")
    return {"course_id": body.course_id, "name": body.name.strip()[:60], "days": days, "start_time": body.start_time,
            "end_time": body.end_time, "teacher_id": body.teacher_id, "capacity": body.capacity, "start_date": body.start_date}


async def _linked_students(r, p):
    return await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]})


async def _scope(r, p):
    if p.has(*OFFICE):
        return {}
    ors = []
    if p.has("teacher"):
        ors.append({"teacher_id": p.user_id})
    if p.has("parent", "student"):
        ids = {b for s in await _linked_students(r, p) for b in s.get("batch_ids", [])}
        ors.append({"id": {"$in": list(ids)}})
    return {"$or": ors} if ors else {"id": "__none__"}


async def _enrich(r, batches):
    courses = {c["id"]: c["name"] for c in await r.find("courses")}
    teachers = {u["user_id"]: u["name"] for u in await r.find("users", {"roles": "teacher"}, proj={"user_id": 1, "name": 1})}
    for b in batches:
        b["course_name"] = courses.get(b["course_id"], "")
        b["teacher_name"] = teachers.get(b["teacher_id"], "")
        b["enrolled"] = await r.count("students", {"batch_ids": b["id"], "status": "Active"})
    return batches


async def _batch(r, p, bid):
    b = await r.find_one("batches", {"$and": [{"id": bid}, await _scope(r, p)]})
    if not b:
        raise HTTPException(404, "Batch not found")
    return b


def can_mark(p, b):
    return p.has(*MANAGERS) or b["teacher_id"] == p.user_id


@router.get("/batches")
async def list_batches(p: Principal = Depends(coaching)):
    r = Repo(p)
    return await _enrich(r, await r.find("batches", await _scope(r, p), sort=[("start_time", 1)]))


@router.post("/batches")
async def create_batch(body: BatchIn, p: Principal = Depends(coaching)):
    need(p, MANAGERS)
    r = Repo(p)
    b = await r.insert("batches", await _batch_doc(r, body))
    await audit(p, "coaching.batch.create", "batch", b["id"], b["name"])
    return b


@router.put("/batches/{bid}")
async def update_batch(bid: str, body: BatchIn, p: Principal = Depends(coaching)):
    need(p, MANAGERS)
    r = Repo(p)
    old = await r.get("batches", bid)
    doc = await _batch_doc(r, body, bid)
    if doc["capacity"] < await r.count("students", {"batch_ids": bid, "status": "Active"}):
        raise HTTPException(400, "Seat limit is below the number of enrolled students")
    await r.update("batches", {"id": bid}, doc)
    await audit(p, "coaching.batch.update", "batch", bid, old["name"])
    return await r.get("batches", bid)


@router.delete("/batches/{bid}")
async def delete_batch(bid: str, p: Principal = Depends(coaching)):
    need(p, MANAGERS)
    r = Repo(p)
    await r.get("batches", bid)
    if await r.count("students", {"batch_ids": bid, "status": "Active"}):
        raise HTTPException(400, "Batch has enrolled students; remove them first")
    await r.delete("batches", {"id": bid})
    await db.batch_attendance.delete_many({"tenant_id": r.t, "batch_id": bid})
    await audit(p, "coaching.batch.delete", "batch", bid)
    return {"ok": True}


@router.get("/batches/{bid}")
async def get_batch(bid: str, p: Principal = Depends(coaching)):
    r = Repo(p)
    b = (await _enrich(r, [await _batch(r, p, bid)]))[0]
    q = {"batch_ids": bid, "status": "Active"}
    if not (p.has(*OFFICE) or b["teacher_id"] == p.user_id):
        q["id"] = {"$in": [s["id"] for s in await _linked_students(r, p)]}
    roster = await r.find("students", q, sort=[("name", 1)], proj={"id": 1, "name": 1, "admission_no": 1, "parent_name": 1, "parent_mobile": 1})
    days = await r.find("batch_attendance", {"batch_id": bid})
    for s in roster:
        marks = [d["records"][s["id"]] for d in days if s["id"] in d.get("records", {})]
        s["attendance_pct"] = round(100 * sum(1 for m in marks if m in ("P", "L")) / len(marks), 1) if marks else None
        s["classes"] = len(marks)
    b["roster"] = roster
    b["can_mark"] = can_mark(p, b)
    b["can_manage"] = p.has(*OFFICE)
    return b


@router.post("/batches/{bid}/enrol")
async def enrol(bid: str, body: EnrolIn, p: Principal = Depends(coaching)):
    need(p, OFFICE)
    r = Repo(p)
    b = await r.get("batches", bid)
    if await r.count("students", {"batch_ids": bid, "status": "Active"}) >= b["capacity"]:
        raise HTTPException(400, "Batch is full")
    if body.student_id:
        s = await r.get("students", body.student_id)
        if bid in s.get("batch_ids", []):
            raise HTTPException(409, "Student is already in this batch")
        await db.students.update_one({"tenant_id": r.t, "id": s["id"]}, {"$addToSet": {"batch_ids": bid}})
    else:
        name, parent = body.name.strip(), body.parent_name.strip()
        if not name or not parent:
            raise HTTPException(400, "Student and parent names are required")
        if not MOBILE.match(body.parent_mobile.strip()):
            raise HTTPException(400, "Enter a valid parent mobile number")
        try:
            date.fromisoformat(body.dob)
        except ValueError:
            raise HTTPException(400, "Enter a valid date of birth")
        if await r.find_one("students", {"name": {"$regex": f"^{re.escape(name)}$", "$options": "i"}, "dob": body.dob, "parent_mobile": body.parent_mobile.strip()}):
            raise HTTPException(409, "This student already exists; pick them from the list instead")
        from routes.institution import next_number
        tenant = await db.tenants.find_one({"id": r.t}, {"_id": 0})
        s = await r.insert("students", {
            "admission_no": await next_number(r, tenant, "admission_no", "students"),
            "student_code": await next_number(r, tenant, "student_id", "students"), "name": name, "dob": body.dob,
            "parent_name": parent, "parent_mobile": body.parent_mobile.strip(), "parent_email": body.parent_email.strip().lower(),
            "parent_user_ids": await link_parent(p, body.parent_email, parent), "status": "Active", "admission_date": today_str(),
            "batch_ids": [bid], "current": {}, "enrolments": []})
    await notify(p.tenant_id, "coaching.enrolled", f"Dear Parent, {s['name']} is enrolled in batch {b['name']} ({', '.join(b['days'])} {b['start_time']}-{b['end_time']}). Regards [SCHOOL_CODE]",
                 student=s, channels=("sms", "in_app"))
    await audit(p, "coaching.enrol", "student", s["id"], b["name"])
    return {"ok": True, "student_id": s["id"]}


@router.post("/batches/{bid}/remove/{sid}")
async def remove(bid: str, sid: str, p: Principal = Depends(coaching)):
    need(p, OFFICE)
    r = Repo(p)
    await r.get("batches", bid)
    await r.get("students", sid)
    await db.students.update_one({"tenant_id": r.t, "id": sid}, {"$pull": {"batch_ids": bid}})
    await audit(p, "coaching.unenrol", "student", sid, bid)
    return {"ok": True}


@router.get("/batches/{bid}/attendance")
async def get_att(bid: str, date_: str = "", p: Principal = Depends(coaching)):
    r = Repo(p)
    b = await _batch(r, p, bid)
    if not can_mark(p, b):
        raise HTTPException(403, "Only the batch teacher can view this register")
    d = date_ or today_str()
    doc = await r.find_one("batch_attendance", {"batch_id": bid, "date": d})
    return {"date": d, "records": (doc or {}).get("records", {}), "saved": bool(doc)}


@router.put("/batches/{bid}/attendance")
async def put_att(bid: str, body: AttIn, p: Principal = Depends(coaching)):
    r = Repo(p)
    b = await _batch(r, p, bid)
    if not can_mark(p, b):
        raise HTTPException(403, "Only the batch teacher can mark attendance")
    try:
        d = date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(400, "Invalid date")
    if d > date.today():
        raise HTTPException(400, "Cannot mark attendance for a future date")
    roster = {s["id"]: s for s in await r.find("students", {"batch_ids": bid, "status": "Active"})}
    if any(k not in roster or v not in ("P", "A", "L") for k, v in body.records.items()):
        raise HTTPException(400, "Unknown student or status")
    old = (await r.find_one("batch_attendance", {"batch_id": bid, "date": body.date}) or {}).get("records", {})
    await r.update("batch_attendance", {"batch_id": bid, "date": body.date}, {"records": body.records, "marked_by": p.name}, upsert=True)
    for sid, v in body.records.items():
        if v == "A" and old.get(sid) != "A":
            await notify(p.tenant_id, "coaching.absent", f"Dear Parent, {roster[sid]['name']} was absent from {b['name']} on {body.date}. Regards [SCHOOL_CODE]",
                         student=roster[sid], channels=("sms", "in_app"))
    await audit(p, "coaching.attendance", "batch", bid, body.date)
    return {"ok": True}
