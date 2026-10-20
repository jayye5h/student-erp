from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from core import (require, Principal, Repo, audit, notify, now_iso, today_str, student_scope, visible_student,
                  can_manage_section, teacher_section_ids, db)

router = APIRouter(tags=["attendance"])
STATUSES = ["Present", "Absent", "Late", "Half-Day", "Leave", "Excused"]


class MarkRec(BaseModel):
    student_id: str
    status: str
    note: str = ""


class MarkIn(BaseModel):
    section_id: str
    date: str
    records: List[MarkRec]


class LeaveIn(BaseModel):
    student_id: str
    from_date: str
    to_date: str
    type: str = "Casual"
    reason: str


class DecideIn(BaseModel):
    status: str
    remarks: str = ""


async def attendance_stats(r: Repo, sid, ay_id):
    rows = await r.aggregate("attendance", [{"$match": {"student_id": sid, "academic_year_id": ay_id}},
                                            {"$group": {"_id": "$status", "n": {"$sum": 1}}}])
    c = {x["_id"]: x["n"] for x in rows}
    total = sum(c.values())
    attended = c.get("Present", 0) + c.get("Late", 0) + 0.5 * c.get("Half-Day", 0)
    eligible = total - c.get("Leave", 0) - c.get("Excused", 0)
    return {"counts": c, "total": total, "percentage": round(100 * attended / eligible, 1) if eligible else None}


async def current_ay(r: Repo):
    ay = await r.find_one("academic_years", {"is_current": True})
    if not ay:
        raise HTTPException(400, "No current academic year configured")
    return ay


@router.get("/attendance/sheet")
async def sheet(section_id: str, date: str, p: Principal = Depends(require("attendance:mark"))):
    r = Repo(p)
    if not await can_manage_section(r, p, section_id):
        raise HTTPException(404, "Section not found")
    students = await r.find("students", {"current.section_id": section_id, "status": "Active"}, sort=[("current.roll_no", 1)],
                            proj={"id": 1, "name": 1, "admission_no": 1, "current": 1})
    ids = [s["id"] for s in students]
    marks = {a["student_id"]: a for a in await r.find("attendance", {"student_id": {"$in": ids}, "date": date})}
    leaves = await r.find("leaves", {"student_id": {"$in": ids}, "status": "Approved", "from_date": {"$lte": date}, "to_date": {"$gte": date}})
    on_leave = {lv["student_id"] for lv in leaves}
    for s in students:
        a = marks.get(s["id"])
        s["status"] = a["status"] if a else None
        s["on_leave"] = s["id"] in on_leave
    return {"date": date, "marked": bool(marks), "students": students}


@router.post("/attendance/mark")
async def mark(body: MarkIn, p: Principal = Depends(require("attendance:mark"))):
    r = Repo(p)
    if not await can_manage_section(r, p, body.section_id):
        raise HTTPException(404, "Section not found")
    ay = await current_ay(r)
    valid = {s["id"]: s for s in await r.find("students", {"current.section_id": body.section_id, "status": "Active"})}
    leaves = await r.find("leaves", {"student_id": {"$in": list(valid)}, "status": "Approved", "from_date": {"$lte": body.date}, "to_date": {"$gte": body.date}})
    on_leave = {lv["student_id"] for lv in leaves}
    absent = 0
    for rec in body.records:
        if rec.student_id not in valid or rec.status not in STATUSES:
            raise HTTPException(400, f"Invalid record for {rec.student_id}")
        status = "Leave" if rec.student_id in on_leave else rec.status
        prev = await r.find_one("attendance", {"student_id": rec.student_id, "date": body.date})
        await r.update("attendance", {"student_id": rec.student_id, "date": body.date},
                       {"status": status, "section_id": body.section_id, "academic_year_id": ay["id"], "note": rec.note,
                        "marked_by": p.name, "marked_at": now_iso()}, upsert=True)
        if status in ("Absent", "Late") and (not prev or prev["status"] != status):
            absent += 1
            s = valid[rec.student_id]
            word = "absent" if status == "Absent" else "late"
            await notify(p.tenant_id, f"attendance.{word}",
                         f"Dear Parent, your ward {s['name']} was marked {word} on {body.date}. Regards [SCHOOL_CODE]", student=s)
    await audit(p, "attendance.mark", "section", body.section_id, f"{body.date}: {len(body.records)} records")
    return {"ok": True, "notifications": absent}


@router.get("/attendance/summary")
async def summary(section_id: str, p: Principal = Depends(require("attendance:read"))):
    r = Repo(p)
    if not (p.is_office or await can_manage_section(r, p, section_id)):
        raise HTTPException(404, "Section not found")
    ay = await current_ay(r)
    tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0})
    th = (tenant.get("settings") or {}).get("attendance_threshold", 75)
    out = []
    for s in await r.find("students", {"current.section_id": section_id, "status": "Active"}, sort=[("current.roll_no", 1)]):
        st = await attendance_stats(r, s["id"], ay["id"])
        out.append({"id": s["id"], "name": s["name"], "roll_no": s["current"]["roll_no"], **st,
                    "chronic": st["percentage"] is not None and st["percentage"] < th})
    return {"threshold": th, "students": out}


@router.get("/attendance/alerts")
async def alerts(p: Principal = Depends(require("attendance:read"))):
    r = Repo(p)
    ay = await current_ay(r)
    tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0})
    th = (tenant.get("settings") or {}).get("attendance_threshold", 75)
    out = []
    for s in await r.find("students", {"$and": [await student_scope(r, p), {"status": "Active"}]}):
        st = await attendance_stats(r, s["id"], ay["id"])
        if st["percentage"] is not None and st["percentage"] < th:
            recent = await r.find("attendance", {"student_id": s["id"]}, sort=[("date", -1)], limit=10)
            streak = 0
            for a in recent:
                if a["status"] != "Absent":
                    break
                streak += 1
            out.append({"id": s["id"], "name": s["name"], "section_id": s["current"]["section_id"], "percentage": st["percentage"],
                        "recent_absences": sum(1 for a in recent if a["status"] == "Absent"), "streak": streak})
    return {"threshold": th, "students": sorted(out, key=lambda x: x["percentage"])}


@router.get("/attendance/student/{sid}")
async def student_attendance(sid: str, academic_year_id: Optional[str] = None, p: Principal = Depends(require("attendance:read"))):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    ay_id = academic_year_id or s["current"]["academic_year_id"]
    recs = await r.find("attendance", {"student_id": sid, "academic_year_id": ay_id}, sort=[("date", -1)], proj={"date": 1, "status": 1, "note": 1})
    months = {}
    for a in recs:
        m = months.setdefault(a["date"][:7], {"month": a["date"][:7]})
        m[a["status"]] = m.get(a["status"], 0) + 1
    return {"records": recs, "months": sorted(months.values(), key=lambda x: x["month"]), **await attendance_stats(r, sid, ay_id)}


@router.get("/leaves")
async def list_leaves(status: Optional[str] = None, p: Principal = Depends(require("attendance:read"))):
    r = Repo(p)
    ids = [s["id"] for s in await r.find("students", await student_scope(r, p), proj={"id": 1})]
    f = {"student_id": {"$in": ids}}
    if status:
        f["status"] = status
    return await r.find("leaves", f, sort=[("created_at", -1)])


@router.post("/leaves")
async def apply_leave(body: LeaveIn, p: Principal = Depends(require("leave:apply"))):
    r = Repo(p)
    s = await r.find_one("students", {"id": body.student_id, "parent_user_ids": p.user_id})
    if not s:
        raise HTTPException(404, "Student not found")
    if body.to_date < body.from_date:
        raise HTTPException(400, "End date is before start date")
    lv = await r.insert("leaves", {**body.model_dump(), "student_name": s["name"], "section_id": s["current"]["section_id"],
                                   "status": "Pending", "applied_by": p.name, "applied_by_id": p.user_id})
    await notify(p.tenant_id, "leave.applied", f"Dear Parent, leave for {s['name']} from {body.from_date} to {body.to_date} has been submitted. Regards [SCHOOL_CODE]",
                 student=s, channels=("in_app",))
    await audit(p, "leave.apply", "leave", lv["id"])
    return lv


@router.post("/leaves/{lid}/decide")
async def decide(lid: str, body: DecideIn, p: Principal = Depends(require("leave:approve"))):
    r = Repo(p)
    lv = await r.get("leaves", lid)
    if not (p.is_office or lv["section_id"] in await teacher_section_ids(r, p)):
        raise HTTPException(404, "Not found")
    if body.status not in ("Approved", "Rejected"):
        raise HTTPException(400, "Invalid decision")
    if lv["status"] != "Pending":
        raise HTTPException(400, "Leave already decided")
    await r.update("leaves", {"id": lid}, {"status": body.status, "decided_by": p.name, "remarks": body.remarks, "decided_at": now_iso()})
    s = await r.find_one("students", {"id": lv["student_id"]})
    if body.status == "Approved":
        ay = await current_ay(r)
        d, end = date.fromisoformat(lv["from_date"]), date.fromisoformat(lv["to_date"])
        while d <= end:
            if d.weekday() != 6:
                await r.update("attendance", {"student_id": lv["student_id"], "date": d.isoformat()},
                               {"status": "Leave", "section_id": lv["section_id"], "academic_year_id": ay["id"], "marked_by": p.name,
                                "marked_at": now_iso(), "note": "Approved leave"}, upsert=True)
            d += timedelta(days=1)
    await notify(p.tenant_id, f"leave.{body.status.lower()}",
                 f"Dear Parent, leave for {s['name']} ({lv['from_date']} to {lv['to_date']}) has been {body.status.lower()}. Regards [SCHOOL_CODE]", student=s)
    await audit(p, f"leave.{body.status.lower()}", "leave", lid)
    return {"ok": True}
