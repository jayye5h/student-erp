import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from core import (require, current_principal, Principal, Repo, audit, notify, clean, new_id, now_iso, today_str,
                  student_scope, visible_student, can_manage_section, db)
from routes.attendance import attendance_stats

router = APIRouter(prefix="/students", tags=["students"])
EDITABLE = ["name", "dob", "gender", "blood_group", "mother_tongue", "nationality", "address", "parent_name",
            "parent_mobile", "parent_email", "emergency_contact", "medical", "house", "status", "apaar_id",
            "authorised_pickup"]


class PrevRecordIn(BaseModel):
    school: str
    board: str = ""
    academic_year: str
    grade: str
    record_type: str = "Report card"
    source: str = "Manual entry"
    details: str = ""
    percentage: Optional[float] = None


class PromoteIn(BaseModel):
    section_id: str
    to_academic_year_id: str
    to_grade_id: str


def strip_restricted(s, p: Principal):
    if not p.has("institution_admin", "principal"):
        s.pop("medical", None)
    return s


@router.get("")
async def list_students(section_id: Optional[str] = None, grade_id: Optional[str] = None, q: Optional[str] = None,
                        status: Optional[str] = None, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    f = {"$and": [await student_scope(r, p)]}
    if section_id:
        f["$and"].append({"current.section_id": section_id})
    if grade_id:
        f["$and"].append({"current.grade_id": grade_id})
    if status:
        f["$and"].append({"status": status})
    if q:
        q = re.escape(q)
        f["$and"].append({"$or": [{"name": {"$regex": q, "$options": "i"}}, {"admission_no": {"$regex": q, "$options": "i"}}]})
    rows = await r.find("students", f, sort=[("current.roll_no", 1)],
                        proj={"id": 1, "name": 1, "admission_no": 1, "current": 1, "status": 1, "gender": 1, "parent_name": 1, "parent_mobile": 1, "promotion_flag": 1})
    return rows


@router.get("/{sid}")
async def get_student(sid: str, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    s = strip_restricted(await visible_student(r, p, sid), p)
    grades = {g["id"]: g["name"] for g in await r.find("grades")}
    sections = {x["id"]: x for x in await r.find("sections")}
    teachers = {u["user_id"]: u["name"] for u in await r.find("users", {"roles": "teacher"}, proj={"user_id": 1, "name": 1})}
    for e in s.get("enrolments", []):
        sec = sections.get(e["section_id"], {})
        e["grade_name"] = grades.get(e["grade_id"], "")
        e["section_name"] = sec.get("name", "")
        e["class_teacher"] = teachers.get(sec.get("class_teacher_id"), "")
        e["attendance"] = await attendance_stats(r, sid, e["academic_year_id"])
    rc_filter = {"student_id": sid}
    if not (p.is_office or p.has("teacher")):
        rc_filter["status"] = "Published"
    s["report_cards"] = await r.find("report_cards", rc_filter, sort=[("created_at", -1)], proj={"id": 1, "academic_year": 1, "status": 1, "overall": 1, "rank": 1, "format": 1})
    s["leaves"] = await r.find("leaves", {"student_id": sid}, sort=[("created_at", -1)])
    s["communications"] = await r.find("notifications", {"student_id": sid}, sort=[("created_at", -1)], limit=100)
    timeline = [{"at": s.get("admission_date") or s.get("created_at"), "type": "admission", "title": f"Admitted — {s.get('admission_no')}"}]
    for e in s.get("enrolments", []):
        timeline.append({"at": e.get("academic_year", ""), "type": "enrolment", "title": f"{e['academic_year']}: {e['grade_name']}-{e['section_name']} ({e.get('status')})"})
    for pr in s.get("previous_records", []):
        timeline.append({"at": pr.get("academic_year", ""), "type": "previous", "title": f"{pr.get('school')} — {pr.get('grade')} ({pr.get('verification')})"})
    for lv in s["leaves"]:
        timeline.append({"at": lv["from_date"], "type": "leave", "title": f"Leave {lv['status']}: {lv['reason']}"})
    for rc in s["report_cards"]:
        timeline.append({"at": rc.get("academic_year", ""), "type": "report", "title": f"Report card {rc['status']} — {rc.get('overall', {}).get('percentage', '')}%"})
    s["timeline"] = sorted(timeline, key=lambda x: str(x["at"]), reverse=True)
    await audit(p, "student.view", "student", sid)
    return s


@router.patch("/{sid}")
async def update_student(sid: str, body: dict, p: Principal = Depends(require("students:manage"))):
    r = Repo(p)
    await visible_student(r, p, sid)
    upd = clean(body, EDITABLE)
    if upd.get("apaar_id") and not re.fullmatch(r"\d{12}", str(upd["apaar_id"])):
        raise HTTPException(400, "APAAR ID must be 12 digits")
    if "status" in upd and upd["status"] not in ("Active", "Left", "Transferred", "Archived"):
        raise HTTPException(400, "Invalid status")
    await r.update("students", {"id": sid}, upd)
    await audit(p, "student.update", "student", sid, ", ".join(upd))
    return {"ok": True}


@router.post("/{sid}/previous-records")
async def add_prev(sid: str, body: PrevRecordIn, p: Principal = Depends(require("students:manage"))):
    r = Repo(p)
    await visible_student(r, p, sid)
    if body.source not in ("Manual entry", "Imported", "Uploaded document"):
        raise HTTPException(400, "Invalid source")
    rec = {"id": new_id(), **body.model_dump(), "verification": "Unverified", "at": now_iso(), "by": p.name}
    await r.update("students", {"id": sid}, push={"previous_records": rec})
    await audit(p, "student.previous_record.add", "student", sid, body.school)
    return rec


@router.post("/{sid}/previous-records/{rid}/verify")
async def verify_prev(sid: str, rid: str, p: Principal = Depends(require("students:manage"))):
    r = Repo(p)
    await visible_student(r, p, sid)
    res = await r.update("students", {"id": sid, "previous_records.id": rid},
                         {"previous_records.$.verification": "Verified", "previous_records.$.verified_by": p.name,
                          "previous_records.$.verified_at": now_iso()})
    if not res.matched_count:
        raise HTTPException(404, "Record not found")
    await audit(p, "student.previous_record.verify", "student", sid, rid)
    return {"ok": True}


@router.post("/{sid}/onboarding/{idx}")
async def toggle_onboarding(sid: str, idx: int, p: Principal = Depends(require("students:manage"))):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    items = s.get("onboarding", [])
    if idx < 0 or idx >= len(items):
        raise HTTPException(404, "Item not found")
    items[idx]["done"] = not items[idx]["done"]
    await r.update("students", {"id": sid}, {"onboarding": items})
    return items


@router.get("/{sid}/transfer-certificate")
async def tc(sid: str, p: Principal = Depends(require("students:manage"))):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    t = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0})
    grade = await r.find_one("grades", {"id": s["current"]["grade_id"]})
    n = await r.count("audit_logs", {"action": "student.tc"}) + 1
    await audit(p, "student.tc", "student", sid)
    return {"tc_no": f"TC/{today_str()[:4]}/{n:04d}", "issued_on": today_str(), "institution": t.get("name"), "board": t.get("board"),
            "address": t.get("address", t.get("city", "")), "student": s["name"], "admission_no": s["admission_no"], "dob": s["dob"],
            "parent_name": s["parent_name"], "admission_date": s.get("admission_date"), "last_class": grade["name"] if grade else "",
            "academic_year": s["current"].get("academic_year"), "conduct": "Good", "status": s["status"]}


@router.post("/promote")
async def promote(body: PromoteIn, p: Principal = Depends(require("students:manage"))):
    r = Repo(p)
    section = await r.get("sections", body.section_id)
    to_ay = await r.get("academic_years", body.to_academic_year_id)
    to_grade = await r.get("grades", body.to_grade_id)
    target = await r.find_one("sections", {"grade_id": to_grade["id"], "name": section["name"]})
    if not target:
        target = await r.insert("sections", {"grade_id": to_grade["id"], "name": section["name"], "campus_id": section.get("campus_id"), "capacity": section.get("capacity", 40)})
    tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0})
    threshold = (tenant.get("settings") or {}).get("attendance_threshold", 75)
    students = await r.find("students", {"current.section_id": section["id"], "status": "Active"}, sort=[("current.roll_no", 1)])
    result = {"promoted": [], "compartment": [], "detained": [], "skipped": []}
    roll = await r.count("students", {"current.section_id": target["id"]})
    for s in students:
        if s["current"]["academic_year_id"] == to_ay["id"]:
            result["skipped"].append(s["name"])
            continue
        rc = await r.find_one("report_cards", {"student_id": s["id"], "academic_year_id": s["current"]["academic_year_id"]})
        if not rc:
            result["skipped"].append(f"{s['name']} (no report card)")
            continue
        failed = [x["subject"] for x in (rc or {}).get("subjects", []) if x["grade"] == "E"]
        att = (await attendance_stats(r, s["id"], s["current"]["academic_year_id"]))["percentage"]
        enr = list(s.get("enrolments", []))
        if len(failed) > 2 or (att is not None and att < threshold - 15):
            enr[-1] = {**enr[-1], "status": "Detained"}
            await r.update("students", {"id": s["id"]}, {"enrolments": enr, "promotion_flag": "Detained"})
            result["detained"].append(s["name"])
        elif failed:
            enr[-1] = {**enr[-1], "status": "Compartment", "compartment_subjects": failed}
            await r.update("students", {"id": s["id"]}, {"enrolments": enr, "promotion_flag": f"Compartment: {', '.join(failed)}"})
            result["compartment"].append(s["name"])
        else:
            roll += 1
            enr[-1] = {**enr[-1], "status": "Promoted"}
            new = {"academic_year_id": to_ay["id"], "academic_year": to_ay["name"], "grade_id": to_grade["id"],
                   "section_id": target["id"], "roll_no": roll, "status": "Active"}
            await r.update("students", {"id": s["id"]}, {"enrolments": enr + [new], "current": new, "promotion_flag": None})
            result["promoted"].append(s["name"])
    await audit(p, "student.promote", "section", section["id"], f"{len(result['promoted'])} promoted")
    return result
