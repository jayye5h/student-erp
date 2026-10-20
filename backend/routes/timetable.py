import re
from datetime import date, timedelta
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import (require, Principal, Repo, audit, notify, new_id, now_iso, student_scope, sms_configured, visible_student, db)

router = APIRouter(prefix="/timetable", tags=["timetable"])
DAY_KEYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DEFAULT = {
    "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
    "periods": [
        {"id": "p1", "name": "Period 1", "start": "08:00", "end": "08:40", "type": "class"},
        {"id": "p2", "name": "Period 2", "start": "08:40", "end": "09:20", "type": "class"},
        {"id": "p3", "name": "Period 3", "start": "09:20", "end": "10:00", "type": "class"},
        {"id": "b1", "name": "Short break", "start": "10:00", "end": "10:15", "type": "break"},
        {"id": "p4", "name": "Period 4", "start": "10:15", "end": "10:55", "type": "class"},
        {"id": "p5", "name": "Period 5", "start": "10:55", "end": "11:35", "type": "class"},
        {"id": "b2", "name": "Lunch", "start": "11:35", "end": "12:10", "type": "break"},
        {"id": "p6", "name": "Period 6", "start": "12:10", "end": "12:50", "type": "class"},
        {"id": "p7", "name": "Period 7", "start": "12:50", "end": "13:30", "type": "class"},
        {"id": "p8", "name": "Period 8", "start": "13:30", "end": "14:10", "type": "class"},
    ],
}


class Period(BaseModel):
    id: Optional[str] = None
    name: str
    start: str
    end: str
    type: str = "class"


class StructureIn(BaseModel):
    days: List[str]
    periods: List[Period]


class SlotIn(BaseModel):
    day: str
    period_id: str
    subject_id: Optional[str] = None
    teacher_id: Optional[str] = None
    label: Optional[str] = None
    room: str = ""


class SubIn(BaseModel):
    date: str
    section_id: str
    period_id: str
    substitute_teacher_id: str
    reason: str = ""


async def get_structure(tid):
    t = await db.tenants.find_one({"id": tid}, {"_id": 0, "timetable": 1})
    return (t or {}).get("timetable") or DEFAULT


def _d(d: str):
    try:
        return date.fromisoformat(d)
    except (TypeError, ValueError):
        raise HTTPException(400, "Invalid date, use YYYY-MM-DD")


def week_bounds(d: str):
    dt = _d(d) if d else date.today()
    mon = dt - timedelta(days=dt.weekday())
    return mon, mon + timedelta(days=6)


def day_key(d: str):
    return DAY_KEYS[_d(d).weekday()]


async def _can_view_section(r: Repo, p: Principal, section_id):
    if p.is_office or p.has("teacher"):
        return True
    return bool(await r.find_one("students", {"$and": [{"current.section_id": section_id}, await student_scope(r, p)]}))


async def _names(r):
    subjects = {s["id"]: s["name"] for s in await r.find("subjects")}
    teachers = {u["user_id"]: u["name"] for u in await r.find("users", {"roles": "teacher"}, proj={"user_id": 1, "name": 1})}
    return subjects, teachers


@router.get("/structure")
async def structure(p: Principal = Depends(require("timetable:view"))):
    return await get_structure(p.tenant_id)


@router.put("/structure")
async def save_structure(body: StructureIn, p: Principal = Depends(require("timetable:manage"))):
    if not body.days or any(d not in DAY_KEYS for d in body.days):
        raise HTTPException(400, "Days must be among Mon..Sun")
    if not body.periods:
        raise HTTPException(400, "Add at least one period")
    periods = []
    seen = set()
    for x in body.periods:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x.start or "") or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x.end or ""):
            raise HTTPException(400, f"Times for {x.name or '(unnamed)'} must be HH:MM")
        if x.id and x.id in seen:
            raise HTTPException(400, "Duplicate period id")
        seen.add(x.id)
        if x.type not in ("class", "break") or not x.name.strip() or x.start >= x.end:
            raise HTTPException(400, f"Invalid period: {x.name or '(unnamed)'} — check name, type and times")
        periods.append({**x.model_dump(), "id": x.id or new_id("p")})
    periods.sort(key=lambda x: x["start"])
    for a, b in zip(periods, periods[1:]):
        if b["start"] < a["end"]:
            raise HTTPException(400, f"{a['name']} overlaps {b['name']}")
    days = [d for d in DAY_KEYS if d in body.days]
    await db.tenants.update_one({"id": p.tenant_id}, {"$set": {"timetable": {"days": days, "periods": periods}}})
    valid = {x["id"] for x in periods if x["type"] == "class"}
    removed = await db.timetable_slots.delete_many({"tenant_id": p.tenant_id, "$or": [{"period_id": {"$nin": list(valid)}}, {"day": {"$nin": days}}]})
    await audit(p, "timetable.structure", "tenant", p.tenant_id, f"{len(days)} days, {len(periods)} periods, {removed.deleted_count} slots cleared")
    return {"days": days, "periods": periods, "cleared_slots": removed.deleted_count}


@router.get("/section/{section_id}")
async def section_week(section_id: str, date: Optional[str] = None, p: Principal = Depends(require("timetable:view"))):
    r = Repo(p)
    await r.get("sections", section_id)
    if not await _can_view_section(r, p, section_id):
        raise HTTPException(404, "Section not found")
    subjects, teachers = await _names(r)
    mon, sun = week_bounds(date)
    slots = await r.find("timetable_slots", {"section_id": section_id})
    subs = await r.find("substitutions", {"section_id": section_id, "date": {"$gte": mon.isoformat(), "$lte": sun.isoformat()}})
    for s in slots:
        s["subject"] = subjects.get(s.get("subject_id")) or s.get("label") or ""
        s["teacher"] = teachers.get(s.get("teacher_id"), "")
    for s in subs:
        s["substitute"] = teachers.get(s["substitute_teacher_id"], "")
        s["original"] = teachers.get(s.get("original_teacher_id"), "")
    return {"structure": await get_structure(p.tenant_id), "slots": slots, "substitutions": subs, "week_start": mon.isoformat(),
            "dates": {DAY_KEYS[i]: (mon + timedelta(days=i)).isoformat() for i in range(7)}}


@router.put("/section/{section_id}/slot")
async def set_slot(section_id: str, body: SlotIn, p: Principal = Depends(require("timetable:manage"))):
    r = Repo(p)
    await r.get("sections", section_id)
    st = await get_structure(p.tenant_id)
    if body.day not in st["days"] or body.period_id not in {x["id"] for x in st["periods"] if x["type"] == "class"}:
        raise HTTPException(400, "Invalid day or period")
    key = {"section_id": section_id, "day": body.day, "period_id": body.period_id}
    if not body.subject_id and not body.label:
        await r.delete("timetable_slots", key)
        return {"ok": True, "cleared": True}
    if body.subject_id:
        await r.get("subjects", body.subject_id)
    if body.teacher_id:
        if not await r.find_one("users", {"user_id": body.teacher_id, "roles": "teacher"}):
            raise HTTPException(400, "Teacher not found")
        clash = await r.find_one("timetable_slots", {"teacher_id": body.teacher_id, "day": body.day, "period_id": body.period_id, "section_id": {"$ne": section_id}})
        if clash:
            sec = await r.find_one("sections", {"id": clash["section_id"]})
            grade = await r.find_one("grades", {"id": (sec or {}).get("grade_id")})
            raise HTTPException(409, f"Teacher already teaches {(grade or {}).get('name', '')}-{(sec or {}).get('name', '')} in this period")
    await r.update("timetable_slots", key, {"subject_id": body.subject_id, "teacher_id": body.teacher_id, "label": body.label, "room": body.room,
                                            "updated_by": p.name, "updated_at": now_iso()}, upsert=True)
    await audit(p, "timetable.slot", "section", section_id, f"{body.day} {body.period_id}")
    return {"ok": True}


@router.get("/teacher/me")
async def my_week(date: Optional[str] = None, p: Principal = Depends(require("timetable:view"))):
    if not p.has("teacher"):
        raise HTTPException(403, "Teachers only")
    r = Repo(p)
    subjects, teachers = await _names(r)
    grades = {g["id"]: g["name"] for g in await r.find("grades")}
    secs = {s["id"]: f"{grades.get(s['grade_id'], '')}-{s['name']}" for s in await r.find("sections")}
    mon, sun = week_bounds(date)
    rng = {"$gte": mon.isoformat(), "$lte": sun.isoformat()}
    slots = await r.find("timetable_slots", {"teacher_id": p.user_id})
    covered = {(s["date"], s["section_id"], s["period_id"]) for s in await r.find("substitutions", {"original_teacher_id": p.user_id, "date": rng})}
    for s in slots:
        s["subject"] = subjects.get(s.get("subject_id")) or s.get("label") or ""
        s["section"] = secs.get(s["section_id"], "")
    duties = await r.find("substitutions", {"substitute_teacher_id": p.user_id, "date": rng})
    for d in duties:
        d["section"] = secs.get(d["section_id"], "")
        d["original"] = teachers.get(d.get("original_teacher_id"), "")
    return {"structure": await get_structure(p.tenant_id), "slots": slots, "duties": duties, "covered": [list(c) for c in covered],
            "week_start": mon.isoformat(), "dates": {DAY_KEYS[i]: (mon + timedelta(days=i)).isoformat() for i in range(7)}}


@router.get("/day")
async def day_overview(date: str, teacher_id: Optional[str] = None, p: Principal = Depends(require("timetable:manage"))):
    """Periods of a teacher on a date with free-teacher suggestions, for arranging substitutions."""
    r = Repo(p)
    dk = day_key(date)
    subjects, teachers = await _names(r)
    grades = {g["id"]: g["name"] for g in await r.find("grades")}
    secs = {s["id"]: f"{grades.get(s['grade_id'], '')}-{s['name']}" for s in await r.find("sections")}
    day_slots = await r.find("timetable_slots", {"day": dk})
    day_subs = await r.find("substitutions", {"date": date})
    busy = {}
    for s in day_slots:
        if s.get("teacher_id"):
            busy.setdefault(s["period_id"], set()).add(s["teacher_id"])
    for s in day_subs:
        busy.setdefault(s["period_id"], set()).add(s["substitute_teacher_id"])
    periods = []
    if teacher_id:
        for s in sorted([x for x in day_slots if x.get("teacher_id") == teacher_id], key=lambda x: x["period_id"]):
            sub = next((x for x in day_subs if x["section_id"] == s["section_id"] and x["period_id"] == s["period_id"]), None)
            free = [{"user_id": u, "name": n} for u, n in teachers.items() if u != teacher_id and u not in busy.get(s["period_id"], set())]
            periods.append({"period_id": s["period_id"], "section_id": s["section_id"], "section": secs.get(s["section_id"], ""),
                            "subject": subjects.get(s.get("subject_id")) or s.get("label") or "", "free_teachers": free,
                            "substitution": {**sub, "substitute": teachers.get(sub["substitute_teacher_id"], "")} if sub else None})
    subs_out = [{**s, "section": secs.get(s["section_id"], ""), "substitute": teachers.get(s["substitute_teacher_id"], ""),
                 "original": teachers.get(s.get("original_teacher_id"), "")} for s in day_subs]
    return {"day": dk, "structure": await get_structure(p.tenant_id), "periods": periods, "substitutions": subs_out,
            "teachers": [{"user_id": u, "name": n} for u, n in teachers.items()]}


@router.post("/substitutions")
async def add_sub(body: SubIn, p: Principal = Depends(require("timetable:manage"))):
    r = Repo(p)
    dk = day_key(body.date)
    slot = await r.find_one("timetable_slots", {"section_id": body.section_id, "day": dk, "period_id": body.period_id})
    if not slot or not slot.get("teacher_id"):
        raise HTTPException(400, "No scheduled teacher in that period")
    if body.substitute_teacher_id == slot["teacher_id"]:
        raise HTTPException(400, "Substitute must be a different teacher")
    sub_user = await r.find_one("users", {"user_id": body.substitute_teacher_id, "roles": "teacher"})
    if not sub_user:
        raise HTTPException(400, "Substitute teacher not found")
    if await r.find_one("timetable_slots", {"teacher_id": body.substitute_teacher_id, "day": dk, "period_id": body.period_id}) or \
            await r.find_one("substitutions", {"substitute_teacher_id": body.substitute_teacher_id, "date": body.date, "period_id": body.period_id}):
        raise HTTPException(409, "Substitute is busy in that period")
    await r.delete("substitutions", {"section_id": body.section_id, "date": body.date, "period_id": body.period_id})
    doc = await r.insert("substitutions", {**body.model_dump(), "original_teacher_id": slot["teacher_id"], "subject_id": slot.get("subject_id"),
                                          "created_by": p.name})
    st = await get_structure(p.tenant_id)
    period = next((x for x in st["periods"] if x["id"] == body.period_id), {})
    sec = await r.find_one("sections", {"id": body.section_id})
    grade = await r.find_one("grades", {"id": sec["grade_id"]})
    await notify(p.tenant_id, "timetable.substitution",
                 f"Substitution: please take {grade['name']}-{sec['name']} on {body.date}, {period.get('name', '')} ({period.get('start', '')}-{period.get('end', '')}). Regards [SCHOOL_CODE]",
                 channels=("in_app",), to=sub_user["name"])
    for stu in await r.find("students", {"current.section_id": body.section_id, "status": "Active"}):
        await notify(p.tenant_id, "timetable.substitution.class", f"{body.date}, {period.get('name', '')}: {sub_user['name']} will take this class as substitute. Regards [SCHOOL_CODE]", student=stu, channels=("in_app",))
    await audit(p, "timetable.substitution", "section", body.section_id, f"{body.date} {body.period_id} -> {sub_user['name']}")
    return doc


@router.delete("/substitutions/{sid}")
async def del_sub(sid: str, p: Principal = Depends(require("timetable:manage"))):
    r = Repo(p)
    await r.get("substitutions", sid)
    await r.delete("substitutions", {"id": sid})
    await audit(p, "timetable.substitution.cancel", "substitution", sid)
    return {"ok": True}


class PARec(BaseModel):
    student_id: str
    status: str


class PAIn(BaseModel):
    section_id: str
    date: str
    period_id: str
    records: List[PARec]


@router.post("/section/{section_id}/auto-generate")
async def auto_generate(section_id: str, overwrite: bool = False, p: Principal = Depends(require("timetable:manage"))):
    r = Repo(p)
    await r.get("sections", section_id)
    st = await get_structure(p.tenant_id)
    pids = [x["id"] for x in st["periods"] if x["type"] == "class"]
    if overwrite:
        await db.timetable_slots.delete_many({"tenant_id": p.tenant_id, "section_id": section_id})
    existing = {(s["day"], s["period_id"]) for s in await r.find("timetable_slots", {"section_id": section_id})}
    assigns = await r.find("assignments", {"section_id": section_id})
    if not assigns:
        raise HTTPException(400, "Map subject teachers for this section first (Setup > Teacher mapping)")
    busy, load = set(), {}
    for s in await r.find("timetable_slots", {"teacher_id": {"$ne": None}}):
        if s["section_id"] != section_id:
            busy.add((s["teacher_id"], s["day"], s["period_id"]))
        load[(s["teacher_id"], s["day"])] = load.get((s["teacher_id"], s["day"]), 0) + 1
    count = {a["subject_id"]: 0 for a in assigns}
    placed = unfilled = 0
    for d in st["days"]:
        used = set()
        for pid in pids:
            if (d, pid) in existing:
                continue
            opts = sorted(assigns, key=lambda a: (a["subject_id"] in used, count[a["subject_id"]]))
            pick = next((a for a in opts if (a["teacher_id"], d, pid) not in busy and load.get((a["teacher_id"], d), 0) < 7), None)
            if not pick:
                unfilled += 1
                continue
            await r.update("timetable_slots", {"section_id": section_id, "day": d, "period_id": pid},
                           {"subject_id": pick["subject_id"], "teacher_id": pick["teacher_id"], "label": None, "room": "", "updated_by": p.name, "updated_at": now_iso()}, upsert=True)
            busy.add((pick["teacher_id"], d, pid))
            load[(pick["teacher_id"], d)] = load.get((pick["teacher_id"], d), 0) + 1
            count[pick["subject_id"]] += 1
            used.add(pick["subject_id"])
            placed += 1
    await audit(p, "timetable.auto_generate", "section", section_id, f"{placed} placed, {unfilled} unfilled")
    return {"placed": placed, "unfilled": unfilled}


async def _pa_slot(r, p, section_id, d, period_id):
    slot = await r.find_one("timetable_slots", {"section_id": section_id, "day": day_key(d), "period_id": period_id}) or {}
    if p.has("institution_admin", "principal"):
        return slot
    sub = await r.find_one("substitutions", {"section_id": section_id, "date": d, "period_id": period_id})
    if (sub and sub["substitute_teacher_id"] == p.user_id) or (not sub and slot.get("teacher_id") == p.user_id):
        return slot
    raise HTTPException(403, "Only the teacher taking this period can mark it")


@router.get("/period-attendance")
async def get_pa(section_id: str, date: str, period_id: str, p: Principal = Depends(require("attendance:mark"))):
    r = Repo(p)
    slot = await _pa_slot(r, p, section_id, date, period_id)
    marks = {m["student_id"]: m["status"] for m in await r.find("period_attendance", {"section_id": section_id, "date": date, "period_id": period_id})}
    studs = await r.find("students", {"current.section_id": section_id, "status": "Active"}, sort=[("current.roll_no", 1)], proj={"id": 1, "name": 1, "current": 1})
    subjects, _ = await _names(r)
    return {"subject": subjects.get(slot.get("subject_id")) or slot.get("label") or "", "students": [{**s, "status": marks.get(s["id"])} for s in studs]}


@router.post("/period-attendance")
async def save_pa(body: PAIn, p: Principal = Depends(require("attendance:mark"))):
    r = Repo(p)
    slot = await _pa_slot(r, p, body.section_id, body.date, body.period_id)
    for rec in body.records:
        if rec.status not in ("Present", "Absent", "Late"):
            raise HTTPException(400, "Invalid status")
        await r.update("period_attendance", {"student_id": rec.student_id, "date": body.date, "period_id": body.period_id},
                       {"status": rec.status, "section_id": body.section_id, "subject_id": slot.get("subject_id"), "marked_by": p.name, "marked_at": now_iso()}, upsert=True)
    await audit(p, "attendance.period", "section", body.section_id, f"{body.date} {body.period_id}")
    return {"ok": True}


@router.get("/period-attendance/student/{sid}")
async def pa_student(sid: str, p: Principal = Depends(require("attendance:read"))):
    r = Repo(p)
    await visible_student(r, p, sid)
    subjects, _ = await _names(r)
    rows = await r.aggregate("period_attendance", [{"$match": {"student_id": sid}}, {"$group": {"_id": {"s": "$subject_id", "st": "$status"}, "n": {"$sum": 1}}}])
    out = {}
    for x in rows:
        k = subjects.get(x["_id"]["s"], "Activity")
        o = out.setdefault(k, {"subject": k, "Present": 0, "Absent": 0, "Late": 0})
        o[x["_id"]["st"]] += x["n"]
    for o in out.values():
        tot = o["Present"] + o["Absent"] + o["Late"]
        o["percentage"] = round(100 * (o["Present"] + o["Late"]) / tot, 1) if tot else None
    return sorted(out.values(), key=lambda o: o["subject"])


msg_router = APIRouter(tags=["messaging"])


@msg_router.get("/messaging/status")
async def messaging_status(p: Principal = Depends(require("logs:read"))):
    return {"sms": "live" if sms_configured() else "not_configured", "email": "not_configured"}
