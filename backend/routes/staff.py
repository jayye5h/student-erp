from datetime import date, timedelta, datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from core import Principal, Repo, audit, now_iso, today_str, current_principal, db

router = APIRouter(prefix="/staff", tags=["staff"])
ATT_STATUSES = ["Present", "Absent", "Half-Day", "On Leave", "Holiday", "Week Off"]
LEAVE_TYPES = ["Casual", "Sick", "Earned", "Maternity/Paternity", "Unpaid", "Duty"]
NON_STAFF = {"parent", "student", "alumni"}
MANAGE = {"institution_admin", "principal", "hr_staff", "campus_admin"}


def is_staff(p: Principal):
    return bool(p.roles) and bool(p.roles - NON_STAFF)


def can_manage(p: Principal):
    return bool(p.roles & MANAGE)


class StaffMarkRec(BaseModel):
    user_id: str
    status: str
    note: str = ""


class StaffMarkIn(BaseModel):
    date: str
    records: List[StaffMarkRec]


class StaffLeaveIn(BaseModel):
    from_date: str
    to_date: str
    type: str = "Casual"
    reason: str


class StaffLeaveDecide(BaseModel):
    status: str
    remarks: str = ""


async def _staff_list(r: Repo):
    users = await r.find("users", {"roles": {"$nin": list(NON_STAFF)}, "active": True},
                         proj={"user_id": 1, "name": 1, "email": 1, "roles": 1})
    return [u for u in users if set(u.get("roles") or []) - NON_STAFF]


@router.get("/roster")
async def roster(p: Principal = Depends(current_principal)):
    if not can_manage(p):
        raise HTTPException(403, "Not allowed")
    return await _staff_list(Repo(p))


@router.get("/attendance")
async def get_attendance(date: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if not can_manage(p):
        raise HTTPException(403, "Not allowed")
    staff = await _staff_list(r)
    marks = {a["user_id"]: a for a in await r.find("staff_attendance", {"date": date})}
    for s in staff:
        a = marks.get(s["user_id"])
        s["status"] = a["status"] if a else None
        s["note"] = a.get("note", "") if a else ""
    return {"date": date, "marked": bool(marks), "staff": staff}


@router.post("/attendance")
async def mark_attendance(body: StaffMarkIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if not can_manage(p):
        raise HTTPException(403, "Not allowed")
    valid = {s["user_id"]: s for s in await _staff_list(r)}
    n = 0
    for rec in body.records:
        if rec.user_id not in valid or rec.status not in ATT_STATUSES:
            raise HTTPException(400, f"Invalid record for {rec.user_id}")
        await r.update("staff_attendance", {"user_id": rec.user_id, "date": body.date},
                       {"status": rec.status, "note": rec.note, "name": valid[rec.user_id]["name"],
                        "marked_by": p.name, "marked_at": now_iso()}, upsert=True)
        n += 1
    await audit(p, "staff.attendance.mark", "staff", "", f"{body.date}: {n} records")
    return {"ok": True, "marked": n}


@router.get("/attendance/summary")
async def attendance_summary(month: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if not can_manage(p):
        raise HTTPException(403, "Not allowed")
    rows = await r.aggregate("staff_attendance", [
        {"$match": {"date": {"$regex": f"^{month}"}}},
        {"$group": {"_id": {"user_id": "$user_id", "status": "$status"}, "n": {"$sum": 1}}}])
    out = {}
    for x in rows:
        uid = x["_id"]["user_id"]
        out.setdefault(uid, {}).update({x["_id"]["status"]: x["n"]})
    staff = await _staff_list(r)
    return {"month": month, "staff": [{**s, "counts": out.get(s["user_id"], {})} for s in staff]}


@router.get("/leaves")
async def list_leaves(status: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    f = {} if can_manage(p) else {"user_id": p.user_id}
    if status:
        f["status"] = status
    return await r.find("staff_leaves", f, sort=[("created_at", -1)])


@router.post("/leaves")
async def apply_leave(body: StaffLeaveIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if not is_staff(p):
        raise HTTPException(403, "Only staff can apply for leave")
    if body.type not in LEAVE_TYPES:
        raise HTTPException(400, "Invalid leave type")
    try:
        start, end = date.fromisoformat(body.from_date), date.fromisoformat(body.to_date)
    except ValueError:
        raise HTTPException(400, "Invalid date; use YYYY-MM-DD")
    if end < start:
        raise HTTPException(400, "End date is before start date")
    days = (end - start).days + 1
    lv = await r.insert("staff_leaves", {"user_id": p.user_id, "name": p.name, "from_date": body.from_date,
                                         "to_date": body.to_date, "days": days, "type": body.type, "reason": body.reason,
                                         "status": "Pending", "applied_at": now_iso()})
    await audit(p, "staff.leave.apply", "staff_leave", lv["id"])
    return lv


@router.post("/leaves/{lid}/decide")
async def decide_leave(lid: str, body: StaffLeaveDecide, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if not can_manage(p):
        raise HTTPException(403, "Not allowed")
    lv = await r.get("staff_leaves", lid)
    if lv["user_id"] == p.user_id:
        raise HTTPException(400, "You cannot decide your own leave request")
    if body.status not in ("Approved", "Rejected"):
        raise HTTPException(400, "Invalid decision")
    if lv["status"] != "Pending":
        raise HTTPException(400, "Leave already decided")
    await r.update("staff_leaves", {"id": lid}, {"status": body.status, "decided_by": p.name,
                                                 "remarks": body.remarks, "decided_at": now_iso()})
    if body.status == "Approved":
        d, end = date.fromisoformat(lv["from_date"]), date.fromisoformat(lv["to_date"])
        while d <= end:
            if d.weekday() != 6:
                await r.update("staff_attendance", {"user_id": lv["user_id"], "date": d.isoformat()},
                               {"status": "On Leave", "name": lv["name"], "note": f"{lv['type']} leave",
                                "marked_by": p.name, "marked_at": now_iso()}, upsert=True)
            d += timedelta(days=1)
    await audit(p, f"staff.leave.{body.status.lower()}", "staff_leave", lid)
    return {"ok": True}
