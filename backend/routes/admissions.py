import re
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from core import require, Principal, Repo, audit, notify, clean, new_id, now_iso, today_str, next_seq, now, db
import ai

router = APIRouter(prefix="/admissions", tags=["admissions"])
A = require("admissions:manage")
STAGES = ["Enquiry", "Application", "Documents", "Verification", "Test/Interview", "Offer", "Accepted", "Enrolled"]
SIDE = ["Waitlisted", "Rejected", "Withdrawn"]
SOURCES = ["Walk-in", "Phone", "Website", "Social Media", "Open Day", "Staff Referral", "Biglyp Referral",
           "Partner Bank", "Feeder School", "Alumni Referral", "Google/Meta Ads", "Newspaper", "SMS/Email Campaign"]
FIELDS = ["student_name", "dob", "gender", "parent_name", "parent_mobile", "parent_email", "grade_id", "campus_id",
          "address", "previous_school", "sibling_info", "medical", "test_score", "interview_score", "transport_required",
          "hostel_required", "documents", "assigned_to"]
DEFAULT_DOCS = ["Birth Certificate", "Aadhaar (optional)", "Previous Report Card", "Transfer Certificate", "Photograph", "Address Proof"]


class LeadIn(BaseModel):
    student_name: str
    dob: str
    gender: str = ""
    parent_name: str
    parent_mobile: str
    parent_email: str = ""
    grade_id: str
    campus_id: str = ""
    source: str = "Walk-in"
    previous_school: dict = {}
    medical: str = ""


class StageIn(BaseModel):
    stage: str
    note: str = ""


class RemarkIn(BaseModel):
    text: str


class EnrolIn(BaseModel):
    section_id: Optional[str] = None


def composite(lead):
    t, i = lead.get("test_score"), lead.get("interview_score")
    if t is None and i is None:
        return None
    return round(0.6 * float(t or 0) + 0.4 * float(i or 0), 1)


@router.get("/meta")
async def meta(p: Principal = Depends(A)):
    return {"stages": STAGES, "side_stages": SIDE, "sources": SOURCES}


@router.get("/leads")
async def list_leads(stage: Optional[str] = None, q: Optional[str] = None, p: Principal = Depends(A)):
    f = {}
    if stage:
        f["stage"] = stage
    if q:
        q = re.escape(q)
        f["$or"] = [{"student_name": {"$regex": q, "$options": "i"}}, {"parent_mobile": {"$regex": q}}, {"ref": {"$regex": q, "$options": "i"}}]
    return await Repo(p).find("leads", f, sort=[("created_at", -1)])


@router.post("/leads")
async def create_lead(body: LeadIn, p: Principal = Depends(A)):
    r = Repo(p)
    dup = await r.find_one("leads", {"student_name": {"$regex": f"^{re.escape(body.student_name.strip())}$", "$options": "i"},
                                     "dob": body.dob, "parent_mobile": body.parent_mobile.strip()})
    if dup:
        raise HTTPException(409, f"Duplicate application detected: {dup['ref']} ({dup['student_name']}, stage {dup['stage']})")
    if body.source not in SOURCES:
        raise HTTPException(400, "Unknown lead source")
    n = await next_seq(r, "lead_ref", "leads")
    doc = body.model_dump()
    doc.update({"ref": f"APP-{today_str()[:4]}-{n:04d}", "stage": "Enquiry",
                "stage_history": [{"stage": "Enquiry", "at": now_iso(), "by": p.name, "note": "Lead created"}],
                "documents": [{"name": d, "status": "Pending"} for d in DEFAULT_DOCS], "remarks": [],
                "ai_score": None, "assigned_to": p.name})
    lead = await r.insert("leads", doc)
    await notify(p.tenant_id, "admission.enquiry",
                 f"Dear Parent, thank you for your enquiry for {body.student_name}. Ref: {lead['ref']}. Regards [SCHOOL_CODE]",
                 student={"name": body.student_name, "parent_mobile": body.parent_mobile, "parent_email": body.parent_email},
                 channels=("sms", "email"))
    await audit(p, "admission.create", "lead", lead["id"], lead["ref"])
    return lead


@router.get("/leads/{lid}")
async def get_lead(lid: str, p: Principal = Depends(A)):
    r = Repo(p)
    lead = await r.get("leads", lid)
    lead["composite_score"] = composite(lead)
    lead["communications"] = await r.find("notifications", {"to": {"$in": [lead["parent_mobile"], lead.get("parent_email") or "-"]}},
                                          sort=[("created_at", -1)], limit=50)
    lead["siblings"] = await r.find("students", {"parent_mobile": lead["parent_mobile"]}, proj={"id": 1, "name": 1, "admission_no": 1})
    return lead


@router.patch("/leads/{lid}")
async def update_lead(lid: str, body: dict, p: Principal = Depends(A)):
    r = Repo(p)
    await r.get("leads", lid)
    upd = clean(body, FIELDS)
    await r.update("leads", {"id": lid}, upd)
    await audit(p, "admission.update", "lead", lid, ", ".join(upd))
    return await get_lead(lid, p)


async def _set_stage(r, p, lead, stage, note=""):
    await r.update("leads", {"id": lead["id"]}, {"stage": stage},
                   push={"stage_history": {"stage": stage, "at": now_iso(), "by": p.name, "note": note}})
    stu = {"name": lead["student_name"], "parent_mobile": lead["parent_mobile"], "parent_email": lead.get("parent_email")}
    msgs = {"Application": f"Dear Parent, application {lead['ref']} for {lead['student_name']} has been received. Regards [SCHOOL_CODE]",
            "Offer": f"Dear Parent, we are pleased to offer admission to {lead['student_name']} (Ref {lead['ref']}). Please accept within 7 days. Regards [SCHOOL_CODE]",
            "Rejected": f"Dear Parent, we regret we cannot offer admission to {lead['student_name']} (Ref {lead['ref']}) this year. Regards [SCHOOL_CODE]",
            "Waitlisted": f"Dear Parent, {lead['student_name']} (Ref {lead['ref']}) has been waitlisted. We will contact you when a seat opens. Regards [SCHOOL_CODE]"}
    if stage in msgs:
        await notify(p.tenant_id, f"admission.{stage.lower()}", msgs[stage], student=stu, channels=("sms", "email"))


@router.post("/leads/{lid}/stage")
async def change_stage(lid: str, body: StageIn, p: Principal = Depends(A)):
    r = Repo(p)
    lead = await r.get("leads", lid)
    if body.stage not in STAGES + SIDE or body.stage == "Enrolled":
        raise HTTPException(400, "Invalid stage (use Enrol action to enrol)")
    if lead["stage"] == "Enrolled":
        raise HTTPException(400, "Applicant already enrolled")
    old = lead["stage"]
    await _set_stage(r, p, lead, body.stage, body.note)
    await audit(p, "admission.stage", "lead", lid, f"{old} -> {body.stage}")
    auto = None
    if body.stage == "Withdrawn" and old in ("Offer", "Accepted"):
        wl = await r.find("leads", {"stage": "Waitlisted", "grade_id": lead["grade_id"]})
        if wl:
            wl.sort(key=lambda x: -(composite(x) or x.get("ai_score") or 0))
            await _set_stage(r, p, wl[0], "Offer", "Auto-offer on seat release")
            auto = wl[0]["ref"]
    return {"ok": True, "auto_offered": auto}


@router.post("/leads/{lid}/remarks")
async def add_remark(lid: str, body: RemarkIn, p: Principal = Depends(A)):
    r = Repo(p)
    await r.get("leads", lid)
    await r.update("leads", {"id": lid}, push={"remarks": {"text": body.text, "by": p.name, "at": now_iso()}})
    return {"ok": True}


@router.post("/leads/{lid}/ai-score")
async def ai_score(lid: str, p: Principal = Depends(A)):
    r = Repo(p)
    lead = await r.get("leads", lid)
    docs_done = sum(1 for d in lead.get("documents", []) if d["status"] in ("Submitted", "Verified"))
    facts = {k: lead.get(k) for k in ("source", "stage", "test_score", "interview_score", "previous_school", "parent_email", "gender")}
    first = lead.get("stage_history", [{}])[0].get("at") or lead["created_at"]
    days = (now() - datetime.fromisoformat(first)).days
    facts.update({"documents_submitted": f"{docs_done}/{len(lead.get('documents', []))}", "days_in_pipeline": days,
                  "stages_completed": len(lead.get("stage_history", [])),
                  "has_sibling_in_school": bool(await r.count("students", {"parent_mobile": lead["parent_mobile"]}))})
    text = await ai.complete(
        "You are an admissions analyst for an Indian school ERP. Score how likely this lead converts to enrolment, 0-100. "
        "Reply ONLY with JSON: {\"score\": int, \"reason\": \"one or two short sentences\"}.", str(facts))
    data = ai.parse_json(text) or {"score": 50, "reason": text[:200]}
    score = max(0, min(100, int(data.get("score", 50))))
    await r.update("leads", {"id": lid}, {"ai_score": score, "ai_reason": data.get("reason", "")})
    await audit(p, "admission.ai_score", "lead", lid, str(score))
    return {"score": score, "reason": data.get("reason", "")}


@router.post("/readmit/{sid}")
async def readmit(sid: str, p: Principal = Depends(A)):
    r = Repo(p)
    s = await r.get("students", sid)
    if s["status"] == "Active":
        raise HTTPException(400, "Student is already active")
    if await r.find_one("leads", {"readmission_student_id": sid, "stage": {"$nin": ["Enrolled", "Rejected", "Withdrawn"]}}):
        raise HTTPException(409, "A re-admission application is already open for this student")
    n = await next_seq(r, "lead_ref", "leads")
    lead = await r.insert("leads", {"ref": f"APP-{today_str()[:4]}-{n:04d}", "student_name": s["name"], "dob": s["dob"], "gender": s.get("gender", ""),
                                   "parent_name": s["parent_name"], "parent_mobile": s["parent_mobile"], "parent_email": s.get("parent_email", ""),
                                   "grade_id": s["current"]["grade_id"], "campus_id": "", "source": "Walk-in", "previous_school": {}, "medical": s.get("medical", ""),
                                   "stage": "Application", "readmission_student_id": sid, "remarks": [], "ai_score": None, "assigned_to": p.name,
                                   "stage_history": [{"stage": "Application", "at": now_iso(), "by": p.name, "note": f"Re-admission of {s['admission_no']}"}],
                                   "documents": [{"name": d, "status": "Verified" if d != "Transfer Certificate" else "Pending"} for d in DEFAULT_DOCS]})
    await audit(p, "admission.readmit", "student", sid, lead["ref"])
    return lead


@router.post("/leads/{lid}/enrol")
async def enrol(lid: str, body: EnrolIn, p: Principal = Depends(A)):
    r = Repo(p)
    lead = await r.get("leads", lid)
    if lead["stage"] not in ("Offer", "Accepted"):
        raise HTTPException(400, "Only applicants with an Offer or Accepted status can be enrolled")
    ay = await r.find_one("academic_years", {"is_current": True})
    if not ay:
        raise HTTPException(400, "No current academic year configured")
    sections = await r.find("sections", {"grade_id": lead["grade_id"]}, sort=[("name", 1)])
    if body.section_id:
        sections = [s for s in sections if s["id"] == body.section_id]
    chosen = None
    for s in sections:
        filled = await r.count("students", {"current.section_id": s["id"], "status": "Active"})
        if filled < int(s.get("capacity") or 40):
            chosen = s
            last = await r.find("students", {"current.section_id": s["id"]}, sort=[("current.roll_no", -1)], limit=1)
            roll = (last[0]["current"].get("roll_no") or 0) + 1 if last else 1
            break
    if not chosen:
        raise HTTPException(400, "No seat available in this grade")
    year = ay["name"][:4]
    if lead.get("readmission_student_id"):
        s = await r.get("students", lead["readmission_student_id"])
        enr = {"academic_year_id": ay["id"], "academic_year": ay["name"], "grade_id": lead["grade_id"], "section_id": chosen["id"], "roll_no": roll, "status": "Active"}
        old_enr = [{**e, "status": "Left"} if e.get("status") == "Active" else e for e in s.get("enrolments", [])]
        await r.update("students", {"id": s["id"]}, {"status": "Active", "current": enr, "readmitted_on": today_str(), "enrolments": old_enr + [{**enr, "note": "Re-admission"}]})
        await r.update("leads", {"id": lid}, {"stage": "Enrolled", "student_id": s["id"]}, push={"stage_history": {"stage": "Enrolled", "at": now_iso(), "by": p.name, "note": f"Re-admitted {s['admission_no']}"}})
        await notify(p.tenant_id, "admission.readmitted", f"Dear Parent, {s['name']} is re-admitted with the same admission no. {s['admission_no']}. Regards [SCHOOL_CODE]", student=s, channels=("sms", "in_app"))
        await audit(p, "admission.readmit.enrol", "student", s["id"], s["admission_no"])
        return await r.get("students", s["id"])
    n = await next_seq(r, "admission_no", "students")
    tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0})
    adm = f"{tenant.get('code', 'ADM')}/{year}/{n:04d}"
    parent_ids = []
    if lead.get("parent_email"):
        pe = lead["parent_email"].lower()
        pu = await db.users.find_one({"email": pe}, {"_id": 0})
        if pu and pu.get("tenant_id") not in (None, p.tenant_id):
            pu = None
        if pu:
            await db.users.update_one({"user_id": pu["user_id"]}, {"$addToSet": {"roles": "parent"}})
            parent_ids.append(pu["user_id"])
        else:
            uid = new_id("user_")
            await db.users.insert_one({"user_id": uid, "email": pe, "name": lead["parent_name"], "tenant_id": p.tenant_id,
                                       "roles": ["parent"], "active": True, "created_at": now_iso()})
            parent_ids.append(uid)
    enrolment = {"academic_year_id": ay["id"], "academic_year": ay["name"], "grade_id": lead["grade_id"],
                 "section_id": chosen["id"], "roll_no": roll, "status": "Active"}
    prev = lead.get("previous_school") or {}
    student = await r.insert("students", {
        "admission_no": adm, "name": lead["student_name"], "dob": lead["dob"], "gender": lead.get("gender", ""),
        "parent_name": lead["parent_name"], "parent_mobile": lead["parent_mobile"], "parent_email": lead.get("parent_email", ""),
        "parent_user_ids": parent_ids, "medical": lead.get("medical", ""), "status": "Active",
        "admission_date": today_str(), "lead_id": lid, "current": enrolment, "enrolments": [enrolment],
        "previous_records": ([{"id": new_id(), "school": prev.get("school"), "board": prev.get("board", ""),
                               "academic_year": prev.get("year", ""), "grade": prev.get("last_class", ""),
                               "record_type": "Admission declaration", "source": "Manual entry", "verification": "Unverified",
                               "details": prev.get("reason", ""), "at": now_iso()}] if prev.get("school") else []),
        "onboarding": [{"item": i, "done": False} for i in ["Pending document uploads", "Health declaration & emergency contact",
                       "Transport opt-in", "Uniform & book list", "Parent portal activation", "Code of conduct acknowledgement"]],
    })
    await r.update("leads", {"id": lid}, {"stage": "Enrolled", "student_id": student["id"]},
                   push={"stage_history": {"stage": "Enrolled", "at": now_iso(), "by": p.name, "note": adm}})
    await notify(p.tenant_id, "admission.enrolled",
                 f"Dear Parent, {student['name']} is enrolled. Admission No: {adm}. Section: {chosen['name']}. Regards [SCHOOL_CODE]",
                 student=student, channels=("sms", "email", "in_app"))
    await audit(p, "admission.enrol", "student", student["id"], adm)
    return student


@router.get("/stats")
async def stats(p: Principal = Depends(A)):
    r = Repo(p)
    by_stage = {x["_id"]: x["n"] for x in await r.aggregate("leads", [{"$group": {"_id": "$stage", "n": {"$sum": 1}}}])}
    by_source = [{"source": x["_id"], "leads": x["n"], "enrolled": x["e"]} for x in await r.aggregate(
        "leads", [{"$group": {"_id": "$source", "n": {"$sum": 1}, "e": {"$sum": {"$cond": [{"$eq": ["$stage", "Enrolled"]}, 1, 0]}}}}])]
    grades = {g["id"]: g["name"] for g in await r.find("grades")}
    seats = []
    for s in await r.find("sections", sort=[("name", 1)]):
        filled = await r.count("students", {"current.section_id": s["id"], "status": "Active"})
        cap = int(s.get("capacity") or 40)
        seats.append({"section": f"{grades.get(s['grade_id'], '')}-{s['name']}", "grade_id": s["grade_id"], "capacity": cap,
                      "filled": filled, "available": max(0, cap - filled)})
    waitlisted = {x["_id"]: x["n"] for x in await r.aggregate("leads", [{"$match": {"stage": "Waitlisted"}}, {"$group": {"_id": "$grade_id", "n": {"$sum": 1}}}])}
    for s in seats:
        s["waitlisted"] = waitlisted.get(s["grade_id"], 0)
    return {"by_stage": by_stage, "by_source": by_source, "seats": seats, "total": sum(by_stage.values())}
