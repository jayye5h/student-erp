"""Student health: allergies, check-ups, sick-room visits, vaccinations, medicines, growth.

Staff with health:manage (nurse / health officer, institution admin, principal) record everything.
Parents and students see their own child's records; parents may report allergies (Unverified until a nurse confirms).
"""
import asyncio
import logging
from datetime import date, timedelta
from html import escape
from typing import Optional, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core import (current_principal, require, Principal, Repo, audit, notify, now_iso, today_str, visible_student, db, new_id)
from mailer import send_email, EMAIL_FROM_NAME

router = APIRouter(tags=["health"])
_BG = set()  # keep references to background email tasks
log = logging.getLogger("biglyp.health")

ALLERGY_TYPES = ("Food", "Medicine", "Environmental", "Insect", "Other")
SEVERITY = ("Mild", "Moderate", "Severe")
CHECKUP_TYPES = ("Annual", "Dental", "Eye", "Hearing", "General", "Sports fitness")
OUTCOMES = ("Returned to class", "Rested & returned", "Sent home", "Picked up by parent", "Referred to hospital")
CONSENT = ("Yes - consent form on file", "Yes - by phone", "Not required (first aid)", "No consent")
VAX_STATUS = ("Given", "Due", "Overdue")


def _date_ok(d: str):
    try:
        date.fromisoformat(d)
    except (ValueError, TypeError):
        raise HTTPException(400, "Invalid date (use YYYY-MM-DD)")


class AllergyIn(BaseModel):
    allergen: str = Field(min_length=1, max_length=80)
    type: Literal[ALLERGY_TYPES] = "Food"
    severity: Literal[SEVERITY] = "Mild"
    reaction: str = Field("", max_length=200)
    action_plan: str = Field("", max_length=300)


class CheckupIn(BaseModel):
    date: str
    type: Literal[CHECKUP_TYPES] = "Annual"
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    vision_left: str = Field("", max_length=10)
    vision_right: str = Field("", max_length=10)
    dental: str = Field("", max_length=120)
    hearing: str = Field("", max_length=60)
    bp: str = Field("", max_length=15)
    pulse: Optional[int] = None
    doctor: str = Field("", max_length=80)
    findings: str = Field("", max_length=400)
    recommendations: str = Field("", max_length=400)


class VisitIn(BaseModel):
    date: str
    time_in: str = Field(pattern=r"^\d{2}:\d{2}$")
    time_out: str = Field("", pattern=r"^(\d{2}:\d{2})?$")
    complaint: str = Field(min_length=2, max_length=160)
    temperature_f: Optional[float] = None
    treatment: str = Field("", max_length=300)
    outcome: Literal[OUTCOMES] = "Returned to class"
    notes: str = Field("", max_length=300)
    notify_parent: bool = True


class VaccineIn(BaseModel):
    vaccine: str = Field(min_length=2, max_length=80)
    dose: str = Field("", max_length=30)
    date_given: str = ""
    due_date: str = ""
    status: Literal[VAX_STATUS] = "Given"
    given_at: str = Field("", max_length=120)
    notes: str = Field("", max_length=200)


class MedicineIn(BaseModel):
    date: str
    time: str = Field(pattern=r"^\d{2}:\d{2}$")
    medicine: str = Field(min_length=2, max_length=80)
    dose: str = Field(min_length=1, max_length=40)
    reason: str = Field("", max_length=160)
    parent_consent: Literal[CONSENT] = "Yes - consent form on file"
    visit_id: str = ""
    notes: str = Field("", max_length=200)


def _staff(p: Principal):
    return p.can("health:manage")


async def _student_for(p: Principal, sid: str):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    if not (_staff(p) or p.has("parent", "student")):
        raise HTTPException(403, "Health records are restricted to the school nurse, administrators and the child's family")
    return r, s


async def _health_ok(r: Repo, sid: str, coll: str, rid: str):
    doc = await r.find_one(coll, {"id": rid, "student_id": sid, "deleted": {"$ne": True}})
    if not doc:
        raise HTTPException(404, "Record not found")
    return doc


@router.get("/health/{sid}/profile")
async def health_profile(sid: str, p: Principal = Depends(current_principal)):
    r, s = await _student_for(p, sid)
    q = {"student_id": sid}
    out = {
        "student": {k: s.get(k) for k in ("id", "name", "admission_no", "blood_group", "dob", "gender", "emergency_contact", "parent_name", "parent_mobile")},
        "allergies": await r.find("health_allergies", {**q, "deleted": {"$ne": True}}, sort=[("severity_rank", -1), ("created_at", 1)]),
        "checkups": await r.find("health_checkups", {**q, "deleted": {"$ne": True}}, sort=[("date", -1)]),
        "visits": await r.find("health_visits", {**q, "deleted": {"$ne": True}}, sort=[("date", -1), ("time_in", -1)]),
        "vaccinations": await r.find("health_vaccinations", {**q, "deleted": {"$ne": True}}, sort=[("status", 1), ("due_date", 1), ("date_given", -1)]),
        "medicines": await r.find("health_medicines", {**q, "deleted": {"$ne": True}}, sort=[("date", -1), ("time", -1)]),
        "growth": await r.find("health_records", {**q, "deleted": {"$ne": True}}, sort=[("date", 1)]),
        "can_edit": _staff(p),
        "can_report": p.has("parent") and not _staff(p),
        "options": {"allergy_types": ALLERGY_TYPES, "severity": SEVERITY, "checkup_types": CHECKUP_TYPES, "outcomes": OUTCOMES,
                    "consent": CONSENT, "vaccine_status": VAX_STATUS},
    }
    if _staff(p):
        out["medical"] = s.get("medical", "")
    await audit(p, "health.view", "student", sid)
    return out


@router.post("/health/{sid}/allergies")
async def add_allergy(sid: str, body: AllergyIn, p: Principal = Depends(current_principal)):
    r, s = await _student_for(p, sid)
    if not (_staff(p) or p.has("parent")):
        raise HTTPException(403, "Only parents or health staff can add allergies")
    staff = _staff(p)
    doc = await r.insert("health_allergies", {**body.model_dump(), "student_id": sid, "severity_rank": SEVERITY.index(body.severity),
                                              "status": "Verified" if staff else "Unverified", "reported_by": p.name, "reported_by_user_id": p.user_id,
                                              "reported_by_role": "staff" if staff else "parent",
                                              **({"verified_by": p.name, "verified_at": now_iso()} if staff else {})})
    if not staff:
        await notify(p.tenant_id, "health.allergy_reported", f"{p.name} reported a {body.severity.lower()} {body.allergen} allergy for {s['name']} — awaiting nurse verification.",
                     s, channels=("in_app",), to="Health room")
    await audit(p, "health.allergy.add", "student", sid, f"{body.allergen} ({body.severity})")
    return doc


@router.post("/health/{sid}/allergies/{aid}/verify")
async def verify_allergy(sid: str, aid: str, p: Principal = Depends(require("health:manage"))):
    r, s = await _student_for(p, sid)
    await _health_ok(r, sid, "health_allergies", aid)
    await r.update("health_allergies", {"id": aid}, {"status": "Verified", "verified_by": p.name, "verified_at": now_iso()})
    await audit(p, "health.allergy.verify", "student", sid, aid)
    return {"ok": True}


@router.delete("/health/{sid}/allergies/{aid}")
async def delete_allergy(sid: str, aid: str, p: Principal = Depends(current_principal)):
    r, s = await _student_for(p, sid)
    doc = await _health_ok(r, sid, "health_allergies", aid)
    if not (_staff(p) or (p.has("parent") and doc.get("status") == "Unverified" and doc.get("reported_by_user_id") == p.user_id)):
        raise HTTPException(403, "Only health staff can remove a verified allergy")
    await r.update("health_allergies", {"id": aid}, {"deleted": True, "removed_by": p.name, "removed_at": now_iso()})
    await audit(p, "health.allergy.delete", "student", sid, doc["allergen"])
    return {"ok": True}


@router.post("/health/{sid}/checkups")
async def add_checkup(sid: str, body: CheckupIn, p: Principal = Depends(require("health:manage"))):
    r, s = await _student_for(p, sid)
    _date_ok(body.date)
    bmi = None
    if body.height_cm is not None or body.weight_kg is not None:
        if body.height_cm is None or body.weight_kg is None or not (30 <= body.height_cm <= 230 and 5 <= body.weight_kg <= 200):
            raise HTTPException(400, "Enter both height (30-230 cm) and weight (5-200 kg)")
        bmi = round(body.weight_kg / ((body.height_cm / 100) ** 2), 1)
    ay = await r.find_one("academic_years", {"is_current": True})
    doc = await r.insert("health_checkups", {**body.model_dump(), "student_id": sid, "bmi": bmi, "academic_year": (ay or {}).get("name", ""), "recorded_by": p.name})
    if bmi:
        await r.insert("health_records", {"student_id": sid, "date": body.date, "height_cm": body.height_cm, "weight_kg": body.weight_kg, "bmi": bmi,
                                          "vision": "/".join(x for x in (body.vision_left, body.vision_right) if x), "notes": f"{body.type} check-up",
                                          "academic_year": (ay or {}).get("name", ""), "recorded_by": p.name, "checkup_id": doc["id"]})
    await notify(p.tenant_id, "health.checkup", f"{body.type} health check-up recorded for {s['name']} on {body.date}. See the Health section in the parent portal.",
                 s, channels=("in_app",))
    await audit(p, "health.checkup.add", "student", sid, f"{body.type} {body.date}")
    return doc


def _visit_email(s, v, school):
    rows = [("Date", v["date"]), ("Time in", v["time_in"]), ("Complaint", v["complaint"]),
            ("Temperature", f"{v['temperature_f']} °F" if v.get("temperature_f") else "—"), ("Care given", v.get("treatment") or "—"),
            ("Outcome", v["outcome"]), ("Attended by", v["recorded_by"])]
    tr = "".join(f'<tr><td style="padding:6px 10px;color:#64748b;font-size:13px;width:120px">{escape(k)}</td>'
                 f'<td style="padding:6px 10px;color:#0f172a;font-size:13px">{escape(str(val))}</td></tr>' for k, val in rows)
    urgent = v["outcome"] in ("Sent home", "Picked up by parent", "Referred to hospital")
    head = "Please contact the school health room." if urgent else "No action is needed from you right now."
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f5f5ff"><tr><td style="padding:24px">'
            f'<table role="presentation" width="100%" style="max-width:560px;margin:auto;background:#ffffff;border-radius:12px;border:1px solid #e0e7ff">'
            f'<tr><td style="padding:20px 24px;background:#1e1b4b;color:#ffffff;font-family:Arial,sans-serif;border-radius:12px 12px 0 0">'
            f'<div style="font-size:12px;letter-spacing:2px;color:#c7d2fe">{escape(school)}</div>'
            f'<div style="font-size:18px;font-weight:bold;margin-top:4px">Health room visit — {escape(s["name"])}</div></td></tr>'
            f'<tr><td style="padding:20px 24px;font-family:Arial,sans-serif">'
            f'<p style="font-size:14px;color:#0f172a;margin:0 0 12px">Dear {escape(s.get("parent_name") or "Parent")},</p>'
            f'<p style="font-size:14px;color:#0f172a;margin:0 0 12px">{escape(s["name"])} visited the school health room today. {escape(head)}</p>'
            f'<table role="presentation" width="100%" style="border:1px solid #e2e8f0;border-radius:8px">{tr}</table>'
            f'<p style="font-size:13px;color:#475569;margin:16px 0 0">You can see the full health record in the parent portal under Health.</p>'
            f'<p style="font-size:11px;color:#94a3b8;margin:20px 0 0">Sent by {escape(EMAIL_FROM_NAME)} on behalf of {escape(school)}. '
            f'We never ask for passwords or payment details by email.</p></td></tr></table></td></tr></table>')


async def _email_parent(tenant_id, s, visit, school):
    to = (s.get("parent_email") or "").strip()
    doc = {"id": new_id(), "tenant_id": tenant_id, "channel": "email", "event": "health.visit", "to": to, "student_id": s["id"],
           "student_name": s["name"], "message": f"Health room visit: {visit['complaint']} — {visit['outcome']}", "created_at": now_iso()}
    if not to:
        await db.notifications.insert_one({**doc, "status": "Failed", "error": "No parent email on file"})
        return "No parent email on file"
    if to.lower().endswith((".demo", "@example.com", ".example")):
        await db.notifications.insert_one({**doc, "status": "Skipped", "error": "Demo address — add a real parent email to receive it"})
        return "Skipped (demo email address)"
    await db.notifications.insert_one({**doc, "status": "Sending"})
    try:
        status, detail = await send_email(to=to, subject=f"{s['name']} visited the health room — {school}", html=_visit_email(s, visit, school))
    except ValueError as e:
        status, detail = "failed", str(e)
    upd = {"status": "Sent", "provider_id": detail, "sent_at": now_iso()} if status == "sent" else {"status": "Failed", "error": "Address looks undeliverable" if detail == "http_422" else detail}
    await db.notifications.update_one({"id": doc["id"]}, {"$set": upd})
    return upd["status"]


@router.post("/health/{sid}/visits")
async def add_visit(sid: str, body: VisitIn, p: Principal = Depends(require("health:manage"))):
    r, s = await _student_for(p, sid)
    _date_ok(body.date)
    if body.temperature_f is not None and not (90 <= body.temperature_f <= 110):
        raise HTTPException(400, "Temperature should be between 90 and 110 °F")
    data = body.model_dump()
    notify_parent = data.pop("notify_parent")
    doc = await r.insert("health_visits", {**data, "student_id": sid, "student_name": s["name"], "section_id": (s.get("current") or {}).get("section_id"),
                                           "recorded_by": p.name, "parent_notified": notify_parent})
    if notify_parent:
        tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0, "name": 1}) or {}
        msg = (f"Health room: {s['name']} visited the school nurse at {body.time_in} on {body.date} for {body.complaint}. "
               f"Outcome: {body.outcome}.{' Please contact the school.' if body.outcome in ('Sent home', 'Picked up by parent', 'Referred to hospital') else ''}")
        await notify(p.tenant_id, "health.visit", msg, s, channels=("in_app", "sms"))
        task = asyncio.create_task(_email_parent(p.tenant_id, s, doc, tenant.get("name", "School")))
        _BG.add(task)
        task.add_done_callback(_BG.discard)
    await audit(p, "health.visit.add", "student", sid, f"{body.complaint} → {body.outcome}")
    return doc


@router.post("/health/{sid}/vaccinations")
async def add_vaccination(sid: str, body: VaccineIn, p: Principal = Depends(require("health:manage"))):
    r, s = await _student_for(p, sid)
    if body.status == "Given":
        if not body.date_given:
            raise HTTPException(400, "Date given is required")
        _date_ok(body.date_given)
    else:
        if not body.due_date:
            raise HTTPException(400, "Due date is required")
        _date_ok(body.due_date)
    doc = await r.insert("health_vaccinations", {**body.model_dump(), "student_id": sid, "recorded_by": p.name})
    await audit(p, "health.vaccine.add", "student", sid, f"{body.vaccine} {body.dose} {body.status}")
    return doc


@router.post("/health/{sid}/vaccinations/{vid}/given")
async def mark_vaccine_given(sid: str, vid: str, p: Principal = Depends(require("health:manage"))):
    r, s = await _student_for(p, sid)
    await _health_ok(r, sid, "health_vaccinations", vid)
    await r.update("health_vaccinations", {"id": vid}, {"status": "Given", "date_given": today_str(), "recorded_by": p.name})
    await audit(p, "health.vaccine.given", "student", sid, vid)
    return {"ok": True}


KINDS = {"visits": "health_visits", "checkups": "health_checkups", "vaccinations": "health_vaccinations", "medicines": "health_medicines"}


@router.delete("/health/{sid}/{kind}/{rid}")
async def remove_entry(sid: str, kind: str, rid: str, p: Principal = Depends(require("health:manage"))):
    """Soft-remove a mistaken visit / check-up / vaccination / medicine entry (kept for audit)."""
    if kind not in KINDS:
        raise HTTPException(404, "Not found")
    r, s = await _student_for(p, sid)
    doc = await _health_ok(r, sid, KINDS[kind], rid)
    await r.update(KINDS[kind], {"id": rid}, {"deleted": True, "removed_by": p.name, "removed_at": now_iso()})
    if kind == "checkups":
        await r.update("health_records", {"checkup_id": rid}, {"deleted": True})
    await audit(p, f"health.{kind}.remove", "student", sid, rid)
    return {"ok": True, "id": doc["id"]}


@router.post("/health/{sid}/medicines")
async def add_medicine(sid: str, body: MedicineIn, p: Principal = Depends(require("health:manage"))):
    r, s = await _student_for(p, sid)
    _date_ok(body.date)
    if body.parent_consent == "No consent":
        raise HTTPException(400, "Medicine can't be given without parent consent — call the parent first")
    if body.visit_id:
        await _health_ok(r, sid, "health_visits", body.visit_id)
    doc = await r.insert("health_medicines", {**body.model_dump(), "student_id": sid, "given_by": p.name})
    await notify(p.tenant_id, "health.medicine", f"{s['name']} was given {body.medicine} ({body.dose}) at {body.time} on {body.date} by the school nurse.",
                 s, channels=("in_app",))
    await audit(p, "health.medicine.add", "student", sid, f"{body.medicine} {body.dose}")
    return doc


# ---------- Health room (staff overview) ----------

@router.get("/health-room/overview")
async def health_overview(p: Principal = Depends(require("health:manage"))):
    r = Repo(p)
    t = date.today()
    week = (t - timedelta(days=6)).isoformat()
    visits = await r.find("health_visits", {"deleted": {"$ne": True}, "date": {"$gte": (t - timedelta(days=30)).isoformat()}}, sort=[("date", -1), ("time_in", -1)], limit=300)
    allergies = await r.find("health_allergies", {"deleted": {"$ne": True}}, sort=[("severity_rank", -1)], limit=1000)
    vax = await r.find("health_vaccinations", {"deleted": {"$ne": True}, "status": {"$in": ["Due", "Overdue"]}}, sort=[("due_date", 1)], limit=500)
    meds = await r.find("health_medicines", {"deleted": {"$ne": True}, "date": {"$gte": week}}, sort=[("date", -1), ("time", -1)], limit=200)
    ids = {x["student_id"] for x in allergies + vax + meds + visits}
    studs = {s["id"]: s for s in await r.find("students", {"id": {"$in": list(ids)}}, proj={"id": 1, "name": 1, "admission_no": 1, "current": 1})}
    secs = {x["id"]: x for x in await r.find("sections", {})}
    grades = {g["id"]: g["name"] for g in await r.find("grades", {})}

    def cls(sid):
        st = studs.get(sid) or {}
        sec = secs.get((st.get("current") or {}).get("section_id"))
        return f"{grades.get(sec['grade_id'], '')}-{sec['name']}" if sec else ""

    for coll in (visits, allergies, vax, meds):
        for x in coll:
            st = studs.get(x["student_id"]) or {}
            x["student_name"], x["admission_no"], x["class"] = st.get("name", "—"), st.get("admission_no", ""), cls(x["student_id"])
    today = t.isoformat()
    return {
        "stats": {"visits_today": sum(1 for v in visits if v["date"] == today), "visits_week": sum(1 for v in visits if v["date"] >= week),
                  "sent_home_week": sum(1 for v in visits if v["date"] >= week and v["outcome"] in ("Sent home", "Picked up by parent", "Referred to hospital")),
                  "severe_allergies": sum(1 for a in allergies if a["severity"] == "Severe"),
                  "unverified_allergies": sum(1 for a in allergies if a["status"] == "Unverified"),
                  "vaccines_due": len(vax), "medicines_week": len(meds)},
        "visits": visits, "allergies": allergies, "vaccinations_due": vax, "medicines": meds,
        "options": {"outcomes": OUTCOMES, "consent": CONSENT},
    }
