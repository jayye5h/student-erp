"""Admission CRM (Part A): lead forms, counsellor assignment, applicant 360, 12-stage workflow, documents, interviews,
offer letters, payment → Student Master creation (→ Part B adoption), timeline/SLA alerts, analytics. Plus a simple Fee setup.

An applicant stays in the CRM until payment is Completed; only then is a Student Master record created.
"""
import csv
import hashlib
import hmac
import io
import os
import re
import secrets
from datetime import datetime, timedelta, timezone, date
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from core import (current_principal, require, Principal, Repo, audit, notify, now_iso, today_str, db, new_id, logger)
from mailer import send_email

router = APIRouter(tags=["crm"])

STAGES = [("enquiry", "Enquiry", 2), ("assigned", "Counsellor Assigned", 1), ("application", "Application Submitted", 3),
          ("docs", "Docs Uploaded", 5), ("interview_scheduled", "Interview Scheduled", 5), ("interview_done", "Interview Done", 2),
          ("offer_generated", "Offer Generated", 1), ("offer_sent", "Offer Sent", 7), ("offer_accepted", "Offer Accepted", 1),
          ("payment_link", "Payment Link Sent", 5), ("payment_received", "Payment Received", 1), ("student_created", "Student Created", 0)]
STAGE_KEYS = [s[0] for s in STAGES]
CLOSED = {"waitlisted": "Waitlisted", "not_selected": "Not Selected", "declined": "Offer Declined", "withdrawn": "Withdrawn", "lost": "Lost"}
FIELD_TYPES = ["text", "number", "dropdown", "multi-select", "date", "file", "checkbox", "textarea"]
DEFAULT_SOURCES = ["Website", "Walk-in", "Phone", "Referral", "Partner", "Social Media", "Google Ads", "Education Fair", "CSV Import"]
DEFAULT_DOCS = ["Birth certificate", "Transfer certificate", "Aadhaar card", "Previous report cards", "Medical certificate",
                "Caste / EWS certificate", "Passport photos", "Address proof"]
OPTIONAL_DOCS = {"Caste / EWS certificate", "Medical certificate"}
FIXED_FIELDS = [{"key": "student_name", "label": "Student name", "type": "text"}, {"key": "dob", "label": "Date of birth", "type": "date"},
                {"key": "grade_id", "label": "Grade applying for", "type": "dropdown"}, {"key": "parent_name", "label": "Parent name", "type": "text"},
                {"key": "phone", "label": "Phone", "type": "text"}, {"key": "email", "label": "Email", "type": "text"}]
PAY_STATUSES = ["Pending", "Partial", "Completed", "Failed", "Expired"]

CRM_FULL, CRM_LEADS, CRM_DOCS, CRM_FEES = "crm:full", "crm:leads", "crm:docs", "crm:fees"


def can(p: Principal, *perms):
    return any(p.can(x) for x in (CRM_FULL,) + perms)


def need(*perms):
    async def dep(p: Principal = Depends(current_principal)):
        if not can(p, *perms):
            raise HTTPException(403, "Not allowed for your role")
        return p
    return dep


ANY_CRM = need(CRM_LEADS, CRM_DOCS, CRM_FEES)


def _ts():
    return datetime.now(timezone.utc)


def _days_since(iso):
    try:
        return (_ts() - datetime.fromisoformat(iso)).total_seconds() / 86400
    except (TypeError, ValueError):
        return 0


async def settings(tid):
    s = await db.crm_settings.find_one({"tenant_id": tid}, {"_id": 0})
    if s:
        return s
    s = {"tenant_id": tid, "sources": DEFAULT_SOURCES, "stages": [{"key": k, "label": l, "sla_days": d, "auto_notify": True} for k, l, d in STAGES],
         "assignment": {"mode": "round_robin", "grade_rules": {}, "source_rules": {}, "capacity": {}}, "doc_checklist": {"default": DEFAULT_DOCS},
         "eval_forms": {"default": ["Communication", "Reasoning", "Reading / writing", "Confidence", "Parent interaction"]},
         "offer": {"expiry_days": 7, "remind_after_days": 3, "auto_withdraw": True}, "escalation": {"stuck_days": 7, "escalate_to": "Admission Head"},
         "seats": {}, "bank": {"account_name": "", "account_no": "", "ifsc": "", "bank": ""},
         "templates": {"ack": "Dear {parent}, thank you for your interest in {school}. Your enquiry no. is {app_no}. Our counsellor will call you shortly.",
                       "docs": "Dear {parent}, please upload {student}'s documents here: {link}",
                       "interview": "Dear {parent}, {student}'s interaction is scheduled on {date} at {time} ({mode}: {venue}).",
                       "offer": "Dear {parent}, we are delighted to offer {student} admission to {grade}. View & accept: {link}",
                       "payment": "Dear {parent}, please complete the admission fee of Rs {amount} here: {link}",
                       "created": "Welcome to {school}! {student}'s admission no. is {admission_no}.",
                       "followup": "Reminder: follow up with {parent} about {student}."},
         "created_at": now_iso()}
    await db.crm_settings.insert_one(dict(s))
    return s


async def event(tid, app_id, kind, text, by="System"):
    await db.applicant_events.insert_one({"id": new_id(), "tenant_id": tid, "applicant_id": app_id, "type": kind, "text": text, "by": by, "at": now_iso()})


def _fill(tpl, a, school, **kw):
    vals = {"parent": a.get("parent_name", "Parent"), "student": a["student"]["name"], "school": school, "app_no": a.get("app_no", ""),
            "grade": a.get("grade_name", ""), **{k: str(v) for k, v in kw.items()}}
    return re.sub(r"\{(\w+)\}", lambda m: vals.get(m.group(1), m.group(0)), tpl or "")


async def message(tid, a, key, by="System", **kw):
    """Send SMS (Twilio when configured), WhatsApp (logged) and email (SMTP when configured) to the applicant's parent."""
    st = await settings(tid)
    t = await db.tenants.find_one({"id": tid}, {"_id": 0, "name": 1}) or {}
    text = _fill(st["templates"].get(key), a, t.get("name", "School"), **kw)
    who = {"id": None, "name": a["student"]["name"], "parent_name": a.get("parent_name"), "parent_mobile": a.get("phone"), "parent_email": a.get("email")}
    await notify(tid, f"crm.{key}", text, student=who, channels=("sms", "whatsapp"))
    email = (a.get("email") or "").strip()
    status = "Skipped (demo address)"
    if email and not email.lower().endswith((".demo", "@example.com", ".example")):
        try:
            res, _ = await send_email(to=email, subject=f"{t.get('name', 'School')} — admissions update",
                                      html=f"<p style='font-family:Arial;font-size:14px'>{text.replace('<', '&lt;')}</p>")
            status = "Sent" if res == "sent" else "Failed"
        except ValueError:
            status = "Failed"
    await db.notifications.insert_one({"id": new_id(), "tenant_id": tid, "channel": "email", "event": f"crm.{key}", "to": email, "message": text,
                                       "status": status, "applicant_id": a["id"], "created_at": now_iso()})
    await event(tid, a["id"], "message", f"{key.title()} message sent (SMS, WhatsApp, email {status.lower()}): {text[:120]}", by)


def _public_url(request: Request, path):
    base = os.environ.get("PUBLIC_APP_URL") or (request.headers.get("origin") or "").rstrip("/")
    return f"{base}{path}"


# ------------------------------------------------------------------ settings & fees

class SettingsIn(BaseModel):
    sources: Optional[List[str]] = None
    assignment: Optional[dict] = None
    doc_checklist: Optional[dict] = None
    eval_forms: Optional[dict] = None
    offer: Optional[dict] = None
    escalation: Optional[dict] = None
    seats: Optional[dict] = None
    bank: Optional[dict] = None
    templates: Optional[dict] = None


@router.get("/crm/settings")
async def get_settings(p: Principal = Depends(ANY_CRM)):
    s = await settings(p.tenant_id)
    s["workflow_editable"] = bool(p.platform_role)
    s["razorpay"] = bool(os.environ.get("RAZORPAY_KEY_ID") and os.environ.get("RAZORPAY_KEY_SECRET"))
    return s


@router.put("/crm/settings")
async def put_settings(body: SettingsIn, p: Principal = Depends(need())):
    upd = {k: v for k, v in body.model_dump().items() if v is not None}
    await settings(p.tenant_id)
    await db.crm_settings.update_one({"tenant_id": p.tenant_id}, {"$set": upd})
    await audit(p, "crm.settings", "crm", p.tenant_id, ",".join(upd))
    return await settings(p.tenant_id)


class StageCfg(BaseModel):
    key: str
    label: str
    sla_days: int = Field(ge=0, le=60)
    auto_notify: bool = True


@router.put("/platform/tenants/{tid}/admission-workflow")
async def put_workflow(tid: str, stages: List[StageCfg], p: Principal = Depends(require("platform:manage"))):
    """Biglyp Ops only: the admission workflow (stage labels, SLA days, notifications) is configured at setup."""
    if [s.key for s in stages] != STAGE_KEYS:
        raise HTTPException(400, "All 12 stages must be present in order")
    await settings(tid)
    await db.crm_settings.update_one({"tenant_id": tid}, {"$set": {"stages": [s.model_dump() for s in stages]}})
    await audit(p, "crm.workflow", "tenant", tid)
    return {"ok": True}


@router.get("/platform/tenants/{tid}/admission-workflow")
async def get_workflow(tid: str, p: Principal = Depends(require("platform:manage"))):
    return (await settings(tid))["stages"]


class FeeIn(BaseModel):
    grade_id: str
    heads: List[dict]  # {name, amount, type: one_time|annual}
    plans: List[str] = ["Annual", "Semester", "Quarterly", "Monthly"]


PLAN_N = {"Annual": 1, "Semester": 2, "Quarterly": 4, "Monthly": 10}


def fee_totals(fs):
    one = sum(float(h.get("amount") or 0) for h in fs.get("heads", []) if h.get("type") == "one_time")
    annual = sum(float(h.get("amount") or 0) for h in fs.get("heads", []) if h.get("type") != "one_time")
    return one, annual


def fee_schedule(fs, plan, start=None):
    one, annual = fee_totals(fs)
    n = PLAN_N.get(plan, 1)
    start = start or date.today()
    step = 12 // n if n != 10 else 1
    rows = [{"no": 0, "label": "Admission (one-time)", "due_date": start.isoformat(), "amount": round(one)}] if one else []
    for i in range(n):
        m = (start.month - 1 + i * step) % 12 + 1
        y = start.year + (start.month - 1 + i * step) // 12
        rows.append({"no": i + 1, "label": f"{plan} instalment {i + 1}" if n > 1 else "Annual fee", "due_date": date(y, m, 10).isoformat(), "amount": round(annual / n)})
    return rows


@router.get("/fees/structures")
async def list_fees(p: Principal = Depends(current_principal)):
    r = Repo(p)
    out = await r.find("fee_structures", {}, sort=[("grade_name", 1)])
    for f in out:
        f["one_time"], f["annual"] = fee_totals(f)
    return out


@router.put("/fees/structures")
async def put_fee(body: FeeIn, p: Principal = Depends(need(CRM_FEES))):
    r = Repo(p)
    g = await r.find_one("grades", {"id": body.grade_id})
    if not g:
        raise HTTPException(404, "Grade not found")
    for h in body.heads:
        if not h.get("name") or float(h.get("amount") or 0) < 0:
            raise HTTPException(400, "Each fee head needs a name and a non-negative amount")
    if any(x not in PLAN_N for x in body.plans):
        raise HTTPException(400, "Unknown plan")
    ex = await r.find_one("fee_structures", {"grade_id": body.grade_id})
    data = {"grade_id": body.grade_id, "grade_name": g["name"], "heads": body.heads, "plans": body.plans}
    if ex:
        await r.update("fee_structures", {"id": ex["id"]}, data)
    else:
        await r.insert("fee_structures", data)
    await audit(p, "fees.structure", "grade", body.grade_id)
    doc = await r.find_one("fee_structures", {"grade_id": body.grade_id})
    doc.pop("_id", None)
    return doc


@router.get("/fees/schedule")
async def preview_schedule(grade_id: str, plan: str = "Annual", p: Principal = Depends(current_principal)):
    fs = await Repo(p).find_one("fee_structures", {"grade_id": grade_id})
    if not fs:
        raise HTTPException(404, "No fee structure for this grade")
    return fee_schedule(fs, plan)


# ------------------------------------------------------------------ lead forms

class FormIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    label: str = Field("", max_length=120)
    source: str = "Website"
    active: bool = True
    grade_ids: List[str] = []
    fields: List[dict] = []  # {key,label,type,options,required}


def _clean_fields(fields):
    out, seen = [], set()
    for f in fields:
        k = re.sub(r"[^a-z0-9_]", "_", (f.get("key") or f.get("label") or "").lower())[:40] or f"field_{len(out)}"
        if k in seen or k in {x["key"] for x in FIXED_FIELDS}:
            k = f"{k}_{len(out)}"
        seen.add(k)
        if f.get("type") not in FIELD_TYPES:
            raise HTTPException(400, f"Unknown field type {f.get('type')}")
        out.append({"key": k, "label": (f.get("label") or k)[:80], "type": f["type"], "options": [str(o)[:60] for o in (f.get("options") or [])][:30],
                    "required": bool(f.get("required"))})
    return out


@router.get("/crm/forms")
async def list_forms(p: Principal = Depends(ANY_CRM)):
    r = Repo(p)
    forms = await r.find("lead_forms", {"deleted": {"$ne": True}}, sort=[("created_at", 1)])
    for f in forms:
        f["submissions"] = await db.applicants.count_documents({"tenant_id": p.tenant_id, "form_id": f["id"]})
    return {"forms": forms, "fixed_fields": FIXED_FIELDS, "field_types": FIELD_TYPES}


@router.post("/crm/forms")
async def create_form(body: FormIn, p: Principal = Depends(need())):
    doc = await Repo(p).insert("lead_forms", {**body.model_dump(), "fields": _clean_fields(body.fields), "slug": secrets.token_urlsafe(6), "created_by": p.name})
    await audit(p, "crm.form.create", "lead_form", doc["id"], body.name)
    return doc


@router.put("/crm/forms/{fid}")
async def update_form(fid: str, body: FormIn, p: Principal = Depends(need())):
    r = Repo(p)
    if not await r.find_one("lead_forms", {"id": fid}):
        raise HTTPException(404, "Form not found")
    await r.update("lead_forms", {"id": fid}, {**body.model_dump(), "fields": _clean_fields(body.fields)})
    await audit(p, "crm.form.update", "lead_form", fid)
    doc = await r.find_one("lead_forms", {"id": fid})
    doc.pop("_id", None)
    return doc


@router.delete("/crm/forms/{fid}")
async def delete_form(fid: str, p: Principal = Depends(need())):
    await Repo(p).update("lead_forms", {"id": fid}, {"deleted": True, "active": False})
    return {"ok": True}


@router.get("/public/crm/forms/{slug}")
async def public_form(slug: str):
    f = await db.lead_forms.find_one({"slug": slug, "deleted": {"$ne": True}}, {"_id": 0})
    if not f or not f.get("active"):
        raise HTTPException(404, "This form is not accepting responses")
    t = await db.tenants.find_one({"id": f["tenant_id"]}, {"_id": 0, "name": 1, "city": 1, "logo_url": 1, "motto": 1})
    q = {"tenant_id": f["tenant_id"]}
    if f.get("grade_ids"):
        q["id"] = {"$in": f["grade_ids"]}
    grades = await db.grades.find(q, {"_id": 0, "id": 1, "name": 1, "order": 1}).sort("order", 1).to_list(50)
    return {"form": {k: f[k] for k in ("name", "label", "fields")}, "fixed_fields": FIXED_FIELDS, "institution": t, "grades": grades}


class SubmitIn(BaseModel):
    student_name: str = Field(min_length=2, max_length=80)
    dob: str
    grade_id: str
    parent_name: str = Field(min_length=2, max_length=80)
    phone: str = Field(min_length=8, max_length=20)
    email: str = Field(min_length=5, max_length=120)
    custom: dict = {}
    website: str = ""  # honeypot


def _norm_phone(ph):
    d = re.sub(r"\D", "", ph or "")
    return d[-10:]


async def create_applicant(tid, data, source, by="Public form", form_id=None, custom=None):
    """Shared by public forms, walk-in, CSV and referral. Deduplicates on phone + student name."""
    ph = _norm_phone(data["phone"])
    dup = await db.applicants.find_one({"tenant_id": tid, "phone_norm": ph, "student.name": {"$regex": f"^{re.escape(data['student_name'].strip())}$", "$options": "i"}}, {"_id": 0})
    if dup:
        await event(tid, dup["id"], "duplicate", f"Duplicate enquiry received via {source} — merged into this applicant", by)
        await db.applicants.update_one({"id": dup["id"]}, {"$addToSet": {"sources_seen": source}, "$set": {"updated_at": now_iso()}})
        return dup, True
    g = await db.grades.find_one({"tenant_id": tid, "id": data["grade_id"]}, {"_id": 0}) or {}
    n = (await db.counters.find_one_and_update({"_id": f"{tid}:app_no"}, {"$inc": {"n": 1}}, upsert=True, return_document=True))["n"]
    st = await settings(tid)
    docs = [{"name": d, "mandatory": d not in OPTIONAL_DOCS, "status": "Pending", "file_url": "", "remarks": ""}
            for d in st["doc_checklist"].get(data["grade_id"]) or st["doc_checklist"].get("default", DEFAULT_DOCS)]
    a = {"id": new_id("app_"), "tenant_id": tid, "app_no": f"APP-{date.today().year}-{n:04d}", "student": {"name": data["student_name"].strip(), "dob": data.get("dob", ""),
         "gender": data.get("gender", ""), "grade_id": data["grade_id"], "photo_url": ""}, "grade_id": data["grade_id"], "grade_name": g.get("name", ""),
         "parent_name": data["parent_name"].strip(), "phone": data["phone"].strip(), "phone_norm": ph, "email": (data.get("email") or "").strip().lower(),
         "parents": [{"relation": data.get("relation", "Parent"), "name": data["parent_name"].strip(), "phone": data["phone"].strip(), "email": (data.get("email") or "").strip().lower(), "occupation": ""}],
         "siblings": [], "prev_school": data.get("prev_school") or {}, "academic_history": [], "source": source, "sources_seen": [source], "form_id": form_id,
         "referred_by": data.get("referred_by", ""), "custom": custom or {}, "tags": [], "notes": [], "followups": [], "counsellor_id": None, "counsellor": "",
         "stage": "enquiry", "status": "open", "stage_entered_at": now_iso(), "stage_history": [{"stage": "enquiry", "at": now_iso(), "by": by}],
         "documents": docs, "doc_token": secrets.token_urlsafe(16), "interview": None, "offer": None, "payment": None, "student_id": None,
         "created_at": now_iso(), "updated_at": now_iso()}
    sib = await db.students.find({"tenant_id": tid, "parent_mobile": {"$regex": f"{ph}$"}}, {"_id": 0, "id": 1, "name": 1, "admission_no": 1}).to_list(5) if ph else []
    a["siblings"] = [{"name": x["name"], "student_id": x["id"], "admission_no": x.get("admission_no")} for x in sib]
    await db.applicants.insert_one(dict(a))
    await event(tid, a["id"], "created", f"Lead created via {source}", by)
    await auto_assign(tid, a)
    await message(tid, a, "ack")
    return await db.applicants.find_one({"id": a["id"]}, {"_id": 0}), False


@router.post("/public/crm/forms/{slug}/submit")
async def public_submit(slug: str, body: SubmitIn):
    f = await db.lead_forms.find_one({"slug": slug, "active": True, "deleted": {"$ne": True}}, {"_id": 0})
    if not f:
        raise HTTPException(404, "This form is not accepting responses")
    if body.website:
        return {"ok": True}
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", body.email):
        raise HTTPException(400, "Enter a valid email")
    if not await db.grades.find_one({"tenant_id": f["tenant_id"], "id": body.grade_id}):
        raise HTTPException(400, "Choose a grade")
    custom = {}
    for fld in f.get("fields", []):
        v = body.custom.get(fld["key"])
        if fld["required"] and (v is None or v == "" or v == []):
            raise HTTPException(400, f"{fld['label']} is required")
        if v not in (None, ""):
            custom[fld["key"]] = v if isinstance(v, (list, bool, int, float)) else str(v)[:500]
    a, dup = await create_applicant(f["tenant_id"], body.model_dump(), f.get("source") or "Website", form_id=f["id"], custom=custom)
    return {"ok": True, "app_no": a["app_no"], "duplicate": dup}


# ------------------------------------------------------------------ assignment

async def counsellors(tid):
    return await db.users.find({"tenant_id": tid, "active": {"$ne": False}, "roles": {"$in": ["counsellor", "admission_staff", "admission_head"]}},
                               {"_id": 0, "user_id": 1, "name": 1, "roles": 1}).to_list(100)


async def auto_assign(tid, a, by="Auto-assign"):
    st = await settings(tid)
    cs = await counsellors(tid)
    cs = [c for c in cs if "admission_head" not in c["roles"]] or cs
    if not cs:
        return
    rule = st.get("assignment") or {}
    pick = None
    uid = (rule.get("grade_rules") or {}).get(a["grade_id"]) if rule.get("mode") == "grade" else (rule.get("source_rules") or {}).get(a["source"]) if rule.get("mode") == "source" else None
    pick = next((c for c in cs if c["user_id"] == uid), None)
    if not pick:
        loads = {c["user_id"]: await db.applicants.count_documents({"tenant_id": tid, "counsellor_id": c["user_id"], "status": "open"}) for c in cs}
        cap = rule.get("capacity") or {}
        free = [c for c in cs if not cap.get(c["user_id"]) or loads[c["user_id"]] < int(cap[c["user_id"]])] or cs
        if rule.get("mode") == "round_robin":
            n = (await db.counters.find_one_and_update({"_id": f"{tid}:rr"}, {"$inc": {"n": 1}}, upsert=True, return_document=True))["n"]
            pick = free[n % len(free)]
        else:
            pick = min(free, key=lambda c: loads[c["user_id"]])
    await _set_counsellor(tid, a, pick, by, "Auto-assigned")


async def _set_counsellor(tid, a, c, by, reason):
    upd = {"counsellor_id": c["user_id"], "counsellor": c["name"], "updated_at": now_iso()}
    if a["stage"] == "enquiry":
        upd.update(stage="assigned", stage_entered_at=now_iso())
    await db.applicants.update_one({"id": a["id"]}, {"$set": upd, **({"$push": {"stage_history": {"stage": "assigned", "at": now_iso(), "by": by}}} if a["stage"] == "enquiry" else {})})
    await event(tid, a["id"], "assigned", f"Assigned to {c['name']} — {reason}", by)


# ------------------------------------------------------------------ applicants

async def _get(p, aid):
    a = await db.applicants.find_one({"tenant_id": p.tenant_id, "id": aid}, {"_id": 0})
    if not a:
        raise HTTPException(404, "Applicant not found")
    if not can(p, CRM_DOCS, CRM_FEES) and p.can(CRM_LEADS) and a.get("counsellor_id") not in (None, p.user_id) and "admission_staff" not in p.roles:
        raise HTTPException(404, "Applicant not found")
    return a


def _sla(a, st):
    sla = next((s["sla_days"] for s in st["stages"] if s["key"] == a["stage"]), 0)
    age = _days_since(a.get("stage_entered_at"))
    return {"days_in_stage": round(age, 1), "sla_days": sla, "breached": bool(sla) and a["status"] == "open" and age > sla,
            "stuck": a["status"] == "open" and _days_since(a.get("updated_at")) > (st.get("escalation") or {}).get("stuck_days", 7)}


@router.get("/crm/applicants")
async def list_applicants(stage: str = "", grade_id: str = "", source: str = "", counsellor_id: str = "", status: str = "", q: str = "",
                          date_from: str = "", date_to: str = "", p: Principal = Depends(ANY_CRM)):
    f = {"tenant_id": p.tenant_id}
    for k, v in (("stage", stage), ("grade_id", grade_id), ("source", source), ("counsellor_id", counsellor_id), ("status", status)):
        if v:
            f[k] = v
    if p.can(CRM_LEADS) and not can(p, CRM_DOCS, CRM_FEES) and "admission_staff" not in p.roles:
        f["counsellor_id"] = p.user_id
    if q:
        f["$or"] = [{"student.name": {"$regex": re.escape(q), "$options": "i"}}, {"app_no": {"$regex": re.escape(q), "$options": "i"}}, {"phone": {"$regex": re.escape(q)}}]
    if date_from or date_to:
        f["created_at"] = {**({"$gte": date_from} if date_from else {}), **({"$lte": date_to + "T23:59:59"} if date_to else {})}
    st = await settings(p.tenant_id)
    rows = await db.applicants.find(f, {"_id": 0, "doc_token": 0}).sort("updated_at", -1).to_list(2000)
    for a in rows:
        a["sla"] = _sla(a, st)
        a["docs_done"] = sum(1 for d in a["documents"] if d["status"] == "Verified")
    return {"applicants": rows, "stages": st["stages"], "closed": CLOSED, "sources": st["sources"]}


class ApplicantIn(BaseModel):
    student_name: str = Field(min_length=2, max_length=80)
    dob: str = ""
    gender: str = ""
    grade_id: str
    parent_name: str = Field(min_length=2, max_length=80)
    phone: str = Field(min_length=8, max_length=20)
    email: str = ""
    source: str = "Walk-in"
    referred_by: str = ""
    prev_school: dict = {}


@router.post("/crm/applicants")
async def add_applicant(body: ApplicantIn, p: Principal = Depends(need(CRM_LEADS))):
    a, dup = await create_applicant(p.tenant_id, body.model_dump(), body.source, by=p.name)
    await audit(p, "crm.applicant.create", "applicant", a["id"], a["app_no"])
    return {**a, "duplicate": dup}


@router.post("/crm/applicants/import")
async def import_csv(file: UploadFile = File(...), p: Principal = Depends(need(CRM_LEADS))):
    raw = (await file.read()).decode("utf-8-sig", errors="ignore")
    grades = {g["name"].lower(): g["id"] for g in await Repo(p).find("grades", {})}
    made, dups, errors = 0, 0, []
    for i, row in enumerate(csv.DictReader(io.StringIO(raw)), start=2):
        row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        gid = grades.get((row.get("grade") or "").lower())
        if not (row.get("student_name") and row.get("parent_name") and row.get("phone") and gid):
            errors.append(f"Row {i}: needs student_name, parent_name, phone and a valid grade")
            continue
        _, dup = await create_applicant(p.tenant_id, {**row, "grade_id": gid}, row.get("source") or "CSV Import", by=p.name)
        dups += dup
        made += not dup
        if i > 1001:
            break
    await audit(p, "crm.applicant.import", "applicant", "", f"{made} new, {dups} duplicates")
    return {"created": made, "duplicates": dups, "errors": errors[:20]}


@router.get("/crm/applicants/{aid}")
async def applicant_360(aid: str, p: Principal = Depends(ANY_CRM)):
    a = await _get(p, aid)
    st = await settings(p.tenant_id)
    a["sla"] = _sla(a, st)
    a["timeline"] = await db.applicant_events.find({"tenant_id": p.tenant_id, "applicant_id": aid}, {"_id": 0}).sort("at", -1).to_list(300)
    a["messages"] = await db.notifications.find({"tenant_id": p.tenant_id, "$or": [{"applicant_id": aid}, {"to": {"$in": [a["phone"], a["email"]]}, "event": {"$regex": "^crm\\."}}]},
                                                {"_id": 0}).sort("created_at", -1).to_list(100)
    a["stages"], a["closed_labels"] = st["stages"], CLOSED
    a["eval_criteria"] = st["eval_forms"].get(a["grade_id"]) or st["eval_forms"]["default"]
    fs = await db.fee_structures.find_one({"tenant_id": p.tenant_id, "grade_id": a["grade_id"]}, {"_id": 0})
    a["fee_structure"] = fs and {**fs, "one_time": fee_totals(fs)[0], "annual": fee_totals(fs)[1]}
    a["counsellors"] = await counsellors(p.tenant_id)
    a["can"] = {"full": can(p), "leads": can(p, CRM_LEADS), "docs": can(p, CRM_DOCS), "fees": can(p, CRM_FEES)}
    a["doc_link_path"] = f"/admission-docs/{a['doc_token']}"
    await audit(p, "crm.applicant.view", "applicant", aid)
    return a


class PatchIn(BaseModel):
    student: Optional[dict] = None
    parents: Optional[List[dict]] = None
    siblings: Optional[List[dict]] = None
    prev_school: Optional[dict] = None
    academic_history: Optional[List[dict]] = None
    tags: Optional[List[str]] = None
    phone: Optional[str] = None
    email: Optional[str] = None


@router.patch("/crm/applicants/{aid}")
async def patch_applicant(aid: str, body: PatchIn, p: Principal = Depends(need(CRM_LEADS, CRM_DOCS))):
    a = await _get(p, aid)
    upd = {k: v for k, v in body.model_dump().items() if v is not None}
    if "student" in upd:
        upd["student"] = {**a["student"], **{k: v for k, v in upd["student"].items() if k in ("name", "dob", "gender", "photo_url", "blood_group", "nationality", "religion", "mother_tongue")}}
    if "phone" in upd:
        upd["phone_norm"] = _norm_phone(upd["phone"])
    if upd.get("parents"):
        upd["parent_name"] = upd["parents"][0].get("name") or a["parent_name"]
    upd["updated_at"] = now_iso()
    await db.applicants.update_one({"id": aid}, {"$set": upd})
    await event(p.tenant_id, aid, "profile", f"Profile updated: {', '.join(k for k in upd if k != 'updated_at')}", p.name)
    return await db.applicants.find_one({"id": aid}, {"_id": 0})


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


@router.post("/crm/applicants/{aid}/notes")
async def add_note(aid: str, body: NoteIn, p: Principal = Depends(ANY_CRM)):
    await _get(p, aid)
    await db.applicants.update_one({"id": aid}, {"$push": {"notes": {"id": new_id(), "text": body.text, "by": p.name, "at": now_iso()}}, "$set": {"updated_at": now_iso()}})
    await event(p.tenant_id, aid, "note", body.text[:200], p.name)
    return {"ok": True}


class FollowIn(BaseModel):
    due_at: str
    note: str = Field(min_length=2, max_length=300)
    channel: str = "Call"


@router.post("/crm/applicants/{aid}/followups")
async def add_followup(aid: str, body: FollowIn, p: Principal = Depends(need(CRM_LEADS))):
    a = await _get(p, aid)
    _valid_date(body.due_at, "follow-up time")
    fu = {"id": new_id(), "due_at": body.due_at, "note": body.note, "channel": body.channel, "done": False, "by": p.name, "owner_id": a.get("counsellor_id") or p.user_id}
    await db.applicants.update_one({"id": aid}, {"$push": {"followups": fu}, "$set": {"updated_at": now_iso()}})
    await event(p.tenant_id, aid, "followup", f"Follow-up scheduled for {body.due_at}: {body.note}", p.name)
    return fu


@router.post("/crm/applicants/{aid}/followups/{fid}/done")
async def done_followup(aid: str, fid: str, body: NoteIn, p: Principal = Depends(need(CRM_LEADS))):
    await _get(p, aid)
    await db.applicants.update_one({"id": aid, "followups.id": fid}, {"$set": {"followups.$.done": True, "followups.$.outcome": body.text, "followups.$.done_at": now_iso(), "updated_at": now_iso()}})
    await event(p.tenant_id, aid, "followup", f"Follow-up done: {body.text}", p.name)
    return {"ok": True}


class AssignIn(BaseModel):
    user_id: str
    reason: str = Field(min_length=3, max_length=200)


@router.post("/crm/applicants/{aid}/assign")
async def reassign(aid: str, body: AssignIn, p: Principal = Depends(need())):
    a = await _get(p, aid)
    c = next((x for x in await counsellors(p.tenant_id) if x["user_id"] == body.user_id), None)
    if not c:
        raise HTTPException(400, "Choose a counsellor")
    await _set_counsellor(p.tenant_id, a, c, p.name, f"Reassigned: {body.reason}")
    await audit(p, "crm.assign", "applicant", aid, c["name"])
    return {"ok": True}


async def move(tid, a, to, by, note=""):
    await db.applicants.update_one({"id": a["id"]}, {"$set": {"stage": to, "stage_entered_at": now_iso(), "updated_at": now_iso(),
                                                              "status": "closed" if to in CLOSED else ("won" if to == "student_created" else "open")},
                                                     "$push": {"stage_history": {"stage": to, "at": now_iso(), "by": by, "note": note}}})
    if to in CLOSED and (a.get("offer") or {}).get("status") in ("Draft", "Sent"):
        await db.applicants.update_one({"id": a["id"]}, {"$set": {"offer.status": "Withdrawn"}})
    if to in CLOSED and (a.get("payment") or {}).get("status") in ("Pending", "Failed"):
        await db.applicants.update_one({"id": a["id"]}, {"$set": {"payment.status": "Cancelled"}})
    label = dict((k, l) for k, l, _ in STAGES).get(to) or CLOSED.get(to, to)
    await event(tid, a["id"], "stage", f"Moved to {label}{f' — {note}' if note else ''}", by)
    a["stage"] = to


def _open(a):
    if a.get("status") != "open" or a.get("stage") == "student_created":
        raise HTTPException(400, "This applicant is closed or already a student")


def _valid_date(d, what="date"):
    try:
        return date.fromisoformat(d[:10])
    except (TypeError, ValueError):
        raise HTTPException(400, f"Invalid {what}")


def _entry_ok(a, to):
    docs_ok = all(d["status"] in ("Received", "Verified") for d in a["documents"] if d["mandatory"])
    rules = {"assigned": (bool(a.get("counsellor_id")), "Assign a counsellor first"),
             "docs": (docs_ok, "All mandatory documents must be received"),
             "interview_scheduled": (bool(a.get("interview")), "Schedule the interview first"),
             "interview_done": (bool((a.get("interview") or {}).get("result")), "Record the interview result first"),
             "offer_generated": ((a.get("interview") or {}).get("result") == "Selected", "Only selected applicants get an offer"),
             "offer_sent": (bool(a.get("offer")), "Generate the offer letter first"),
             "offer_accepted": ((a.get("offer") or {}).get("status") == "Accepted", "The parent must accept the offer"),
             "payment_link": (bool(a.get("payment")), "Create the payment link first"),
             "payment_received": (False, "Payment is confirmed automatically when it completes"),
             "student_created": (False, "The student is created automatically after payment")}
    return rules.get(to, (True, ""))


class StageIn(BaseModel):
    to: str
    note: str = ""


@router.post("/crm/applicants/{aid}/stage")
async def change_stage(aid: str, body: StageIn, p: Principal = Depends(need(CRM_LEADS, CRM_DOCS))):
    a = await _get(p, aid)
    if a["stage"] == "student_created":
        raise HTTPException(400, "This applicant is already a student")
    if body.to in CLOSED:
        if body.to in ("lost", "withdrawn") and not body.note:
            raise HTTPException(400, "Give a reason")
        await move(p.tenant_id, a, body.to, p.name, body.note)
        return {"ok": True}
    if body.to not in STAGE_KEYS:
        raise HTTPException(400, "Unknown stage")
    ok, why = _entry_ok(a, body.to)
    if not ok:
        raise HTTPException(400, why)
    await move(p.tenant_id, a, body.to, p.name, body.note)
    await audit(p, "crm.stage", "applicant", aid, body.to)
    return {"ok": True}


# ------------------------------------------------------------------ documents

class DocStatusIn(BaseModel):
    name: str
    status: str
    remarks: str = ""


@router.post("/crm/applicants/{aid}/documents")
async def set_doc(aid: str, body: DocStatusIn, p: Principal = Depends(need(CRM_DOCS, CRM_LEADS))):
    a = await _get(p, aid)
    if body.status not in ("Pending", "Received", "Verified", "Rejected"):
        raise HTTPException(400, "Bad status")
    if body.status == "Rejected" and not body.remarks:
        raise HTTPException(400, "Add a remark explaining the rejection")
    if not any(d["name"] == body.name for d in a["documents"]):
        await db.applicants.update_one({"id": aid}, {"$push": {"documents": {"name": body.name, "mandatory": False, "status": "Pending", "file_url": "", "remarks": ""}}})
    await db.applicants.update_one({"id": aid, "documents.name": body.name}, {"$set": {"documents.$.status": body.status, "documents.$.remarks": body.remarks,
                                                                                      "documents.$.by": p.name, "documents.$.at": now_iso(), "updated_at": now_iso()}})
    await event(p.tenant_id, aid, "document", f"{body.name}: {body.status}{f' ({body.remarks})' if body.remarks else ''}", p.name)
    a = await db.applicants.find_one({"id": aid}, {"_id": 0})
    if a["stage"] in ("assigned", "application") and all(d["status"] in ("Received", "Verified") for d in a["documents"] if d["mandatory"]):
        await move(p.tenant_id, a, "docs", "System", "All mandatory documents received")
    return {"ok": True}


@router.post("/crm/applicants/{aid}/documents/remind")
async def remind_docs(aid: str, request: Request, p: Principal = Depends(need(CRM_DOCS, CRM_LEADS))):
    a = await _get(p, aid)
    await message(p.tenant_id, a, "docs", p.name, link=_public_url(request, f"/admission-docs/{a['doc_token']}"))
    return {"ok": True}


@router.get("/public/crm/docs/{token}")
async def public_docs(token: str):
    a = await db.applicants.find_one({"doc_token": token}, {"_id": 0})
    if not a or a["status"] != "open":
        raise HTTPException(404, "This link is no longer active")
    t = await db.tenants.find_one({"id": a["tenant_id"]}, {"_id": 0, "name": 1})
    return {"institution": t, "student": a["student"]["name"], "app_no": a["app_no"], "grade": a["grade_name"],
            "documents": [{k: d.get(k) for k in ("name", "mandatory", "status", "remarks")} | {"uploaded": bool(d.get("file_url"))} for d in a["documents"]]}


@router.post("/public/crm/docs/{token}/upload")
async def public_upload(token: str, name: str, file: UploadFile = File(...)):
    from routes.uploads import UPLOAD_EXT, MAX_SIZE
    from storage import put_object
    a = await db.applicants.find_one({"doc_token": token}, {"_id": 0})
    if not a or a["status"] != "open":
        raise HTTPException(404, "This link is no longer active")
    if not any(d["name"] == name for d in a["documents"]):
        raise HTTPException(400, "Unknown document")
    ct = (file.content_type or "").lower()
    if ct not in UPLOAD_EXT:
        raise HTTPException(400, "Upload a PDF or image")
    data = await file.read()
    if len(data) > MAX_SIZE:
        raise HTTPException(400, "File must be under 5 MB")
    path = await put_object(a["tenant_id"], data, UPLOAD_EXT[ct], ct)
    fid = new_id()
    await db.files.insert_one({"id": fid, "tenant_id": a["tenant_id"], "path": path, "content_type": ct, "ext": UPLOAD_EXT[ct], "kind": "admission_doc",
                               "is_deleted": False, "size": len(data), "name": (file.filename or name)[:120], "uploaded_by": "parent-link", "created_at": now_iso()})
    await db.applicants.update_one({"id": a["id"], "documents.name": name}, {"$set": {"documents.$.file_url": f"/api/files/{fid}", "documents.$.status": "Received",
                                                                                      "documents.$.at": now_iso(), "updated_at": now_iso()}})
    await event(a["tenant_id"], a["id"], "document", f"Parent uploaded {name}", a["parent_name"])
    a = await db.applicants.find_one({"id": a["id"]}, {"_id": 0})
    if a["stage"] in ("assigned", "application") and all(d["status"] in ("Received", "Verified") for d in a["documents"] if d["mandatory"]):
        await move(a["tenant_id"], a, "docs", "System", "All mandatory documents received")
    return {"ok": True}


# ------------------------------------------------------------------ interview

class InterviewIn(BaseModel):
    date: str
    time: str = Field(pattern=r"^\d{2}:\d{2}$")
    panel: List[str] = []
    mode: str = "In person"
    venue: str = ""


@router.post("/crm/applicants/{aid}/interview")
async def schedule_interview(aid: str, body: InterviewIn, p: Principal = Depends(need(CRM_LEADS))):
    a = await _get(p, aid)
    _open(a)
    _valid_date(body.date)
    iv = {**(a.get("interview") or {}), **body.model_dump(), "scheduled_by": p.name, "scheduled_at": now_iso()}
    await db.applicants.update_one({"id": aid}, {"$set": {"interview": iv, "updated_at": now_iso()}})
    await event(p.tenant_id, aid, "interview", f"Interview scheduled {body.date} {body.time} ({body.mode}) — panel: {', '.join(body.panel) or '—'}", p.name)
    a["interview"] = iv
    if a["stage"] in ("assigned", "application", "docs"):
        await move(p.tenant_id, a, "interview_scheduled", "System")
    await message(p.tenant_id, a, "interview", p.name, date=body.date, time=body.time, mode=body.mode, venue=body.venue or "school campus")
    return iv


class ResultIn(BaseModel):
    scores: dict = {}
    result: str
    remarks: str = ""


@router.post("/crm/applicants/{aid}/interview/result")
async def interview_result(aid: str, body: ResultIn, p: Principal = Depends(need(CRM_LEADS))):
    a = await _get(p, aid)
    _open(a)
    if not a.get("interview"):
        raise HTTPException(400, "Schedule the interview first")
    if body.result not in ("Selected", "Waitlisted", "Not Selected"):
        raise HTTPException(400, "Result must be Selected, Waitlisted or Not Selected")
    iv = {**a["interview"], "scores": {k: max(0, min(10, int(v))) for k, v in body.scores.items()}, "result": body.result, "remarks": body.remarks, "evaluated_by": p.name}
    if body.result == "Waitlisted":
        iv["waitlist_pos"] = await db.applicants.count_documents({"tenant_id": p.tenant_id, "grade_id": a["grade_id"], "stage": "waitlisted"}) + 1
    await db.applicants.update_one({"id": aid}, {"$set": {"interview": iv, "updated_at": now_iso()}})
    await event(p.tenant_id, aid, "interview", f"Interview result: {body.result}" + (f" (waitlist #{iv.get('waitlist_pos')})" if body.result == "Waitlisted" else ""), p.name)
    a["interview"] = iv
    await move(p.tenant_id, a, {"Selected": "interview_done", "Waitlisted": "waitlisted", "Not Selected": "not_selected"}[body.result], p.name, body.remarks)
    return iv


@router.get("/crm/interviews")
async def interview_calendar(start: str = "", days: int = 14, p: Principal = Depends(ANY_CRM)):
    s = _valid_date(start).isoformat() if start else (date.today() - timedelta(days=date.today().weekday())).isoformat()
    e = (date.fromisoformat(s) + timedelta(days=days)).isoformat()
    rows = await db.applicants.find({"tenant_id": p.tenant_id, "interview.date": {"$gte": s, "$lt": e}},
                                    {"_id": 0, "id": 1, "app_no": 1, "student": 1, "grade_name": 1, "parent_name": 1, "interview": 1, "stage": 1, "counsellor": 1}).to_list(500)
    return {"start": s, "end": e, "interviews": sorted(rows, key=lambda x: (x["interview"]["date"], x["interview"]["time"]))}


async def _seat_free(tid, grade_id):
    cap = int(((await settings(tid)).get("seats") or {}).get(grade_id) or 0)
    if not cap:
        return False
    used = await db.students.count_documents({"tenant_id": tid, "status": {"$in": ["Active", "Onboarding"]}, "current.grade_id": grade_id})
    held = await db.applicants.count_documents({"tenant_id": tid, "grade_id": grade_id, "stage": {"$in": ["offer_generated", "offer_sent", "offer_accepted", "payment_link", "payment_received"]}})
    return used + held < cap


async def promote_waitlist(tid, grade_id, request_base=""):
    """Vacancy → auto-offer to the top waitlisted applicant."""
    if not await _seat_free(tid, grade_id):
        return None
    top = await db.applicants.find({"tenant_id": tid, "grade_id": grade_id, "stage": "waitlisted"}, {"_id": 0}).sort("interview.waitlist_pos", 1).to_list(1)
    if not top:
        return None
    a = top[0]
    a["interview"]["result"] = "Selected"
    await db.applicants.update_one({"id": a["id"]}, {"$set": {"interview.result": "Selected"}})
    await event(tid, a["id"], "waitlist", "Seat became vacant — promoted from the waitlist", "System")
    await move(tid, a, "interview_done", "System", "Promoted from waitlist")
    await _make_offer(tid, a, "System")
    return a["id"]


# ------------------------------------------------------------------ offer

async def _make_offer(tid, a, by):
    st = await settings(tid)
    fs = await db.fee_structures.find_one({"tenant_id": tid, "grade_id": a["grade_id"]}, {"_id": 0}) or {}
    one, annual = fee_totals(fs) if fs else (0, 0)
    ay = await db.academic_years.find_one({"tenant_id": tid, "is_current": True}, {"_id": 0}) or {}
    exp = (date.today() + timedelta(days=int(st["offer"].get("expiry_days", 7)))).isoformat()
    offer = {"token": secrets.token_urlsafe(16), "status": "Draft", "academic_year": ay.get("name", ""), "grade": a["grade_name"],
             "fee_heads": fs.get("heads", []), "admission_fee": one, "annual_fee": annual, "expires_on": exp, "generated_at": now_iso(), "generated_by": by}
    await db.applicants.update_one({"id": a["id"]}, {"$set": {"offer": offer, "updated_at": now_iso()}})
    a["offer"] = offer
    await event(tid, a["id"], "offer", f"Offer letter generated (expires {exp})", by)
    if a["stage"] == "interview_done":
        await move(tid, a, "offer_generated", "System")
    return offer


@router.post("/crm/applicants/{aid}/offer")
async def generate_offer(aid: str, p: Principal = Depends(need(CRM_LEADS))):
    a = await _get(p, aid)
    _open(a)
    if (a.get("offer") or {}).get("status") == "Accepted":
        raise HTTPException(400, "The offer is already accepted")
    if (a.get("interview") or {}).get("result") != "Selected":
        raise HTTPException(400, "Only selected applicants can get an offer")
    return await _make_offer(p.tenant_id, a, p.name)


@router.post("/crm/applicants/{aid}/offer/send")
async def send_offer(aid: str, request: Request, p: Principal = Depends(need(CRM_LEADS))):
    a = await _get(p, aid)
    _open(a)
    if not a.get("offer"):
        raise HTTPException(400, "Generate the offer first")
    await db.applicants.update_one({"id": aid}, {"$set": {"offer.status": "Sent", "offer.sent_at": now_iso(), "updated_at": now_iso()}})
    a["offer"]["status"] = "Sent"
    if a["stage"] == "offer_generated":
        await move(p.tenant_id, a, "offer_sent", "System")
    await message(p.tenant_id, a, "offer", p.name, link=_public_url(request, f"/admission-offer/{a['offer']['token']}"))
    return {"ok": True}


async def _expire_offers(tid):
    for a in await db.applicants.find({"tenant_id": tid, "offer.status": "Sent", "offer.expires_on": {"$lt": today_str()}}, {"_id": 0}).to_list(200):
        await db.applicants.update_one({"id": a["id"]}, {"$set": {"offer.status": "Expired"}})
        if (await settings(tid))["offer"].get("auto_withdraw", True):
            await move(tid, a, "withdrawn", "System", "Offer expired without response")
            await promote_waitlist(tid, a["grade_id"])


@router.get("/public/crm/offer/{token}")
async def public_offer(token: str):
    a = await db.applicants.find_one({"offer.token": token}, {"_id": 0})
    if not a:
        raise HTTPException(404, "Offer not found")
    await _expire_offers(a["tenant_id"])
    a = await db.applicants.find_one({"offer.token": token}, {"_id": 0})
    t = await db.tenants.find_one({"id": a["tenant_id"]}, {"_id": 0, "name": 1, "address": 1, "city": 1, "motto": 1, "logo_url": 1, "phone": 1, "email": 1})
    return {"institution": t, "app_no": a["app_no"], "student": a["student"], "parent_name": a["parent_name"], "offer": a["offer"],
            "payment_token": (a.get("payment") or {}).get("token")}


class DecisionIn(BaseModel):
    accept: bool
    reason: str = ""


@router.post("/public/crm/offer/{token}/respond")
async def respond_offer(token: str, body: DecisionIn):
    a = await db.applicants.find_one({"offer.token": token}, {"_id": 0})
    if not a or a["offer"]["status"] not in ("Sent", "Draft") or a.get("status") != "open":
        raise HTTPException(400, "This offer can no longer be answered")
    if a["offer"]["expires_on"] < today_str():
        raise HTTPException(400, "This offer has expired")
    tid = a["tenant_id"]
    if body.accept:
        await db.applicants.update_one({"id": a["id"]}, {"$set": {"offer.status": "Accepted", "offer.accepted_at": now_iso(), "updated_at": now_iso()}})
        a["offer"]["status"] = "Accepted"
        await event(tid, a["id"], "offer", f"Offer accepted by {a['parent_name']}", a["parent_name"])
        await move(tid, a, "offer_accepted", "System")
        pay = await _make_payment(tid, a, a["offer"].get("admission_fee") or 0, "System")
        return {"ok": True, "payment_token": pay["token"]}
    if not body.reason:
        raise HTTPException(400, "Please tell us why you are declining")
    await db.applicants.update_one({"id": a["id"]}, {"$set": {"offer.status": "Declined", "offer.declined_at": now_iso(), "offer.decline_reason": body.reason}})
    await event(tid, a["id"], "offer", f"Offer declined: {body.reason}", a["parent_name"])
    await move(tid, a, "declined", "System", body.reason)
    await promote_waitlist(tid, a["grade_id"])
    return {"ok": True}


# ------------------------------------------------------------------ payment → Student Master → Part B

async def _make_payment(tid, a, amount, by):
    pay = a.get("payment") or {}
    if pay.get("status") == "Completed":
        return pay
    pay = {"token": pay.get("token") or secrets.token_urlsafe(16), "amount": round(float(amount)), "paid": pay.get("paid", 0), "status": pay.get("status") or "Pending",
           "txns": pay.get("txns", []), "created_at": pay.get("created_at") or now_iso(), "expires_on": (date.today() + timedelta(days=10)).isoformat()}
    await db.applicants.update_one({"id": a["id"]}, {"$set": {"payment": pay, "updated_at": now_iso()}})
    a["payment"] = pay
    if a["stage"] == "offer_accepted":
        await move(tid, a, "payment_link", "System")
    await event(tid, a["id"], "payment", f"Payment link created for Rs {pay['amount']}", by)
    return pay


class PayLinkIn(BaseModel):
    amount: float = Field(gt=0)


@router.post("/crm/applicants/{aid}/payment")
async def payment_link(aid: str, body: PayLinkIn, request: Request, p: Principal = Depends(need(CRM_FEES, CRM_LEADS))):
    a = await _get(p, aid)
    _open(a)
    if (a.get("offer") or {}).get("status") != "Accepted":
        raise HTTPException(400, "The offer must be accepted first")
    pay = await _make_payment(p.tenant_id, a, body.amount, p.name)
    await message(p.tenant_id, a, "payment", p.name, amount=pay["amount"], link=_public_url(request, f"/admission-pay/{pay['token']}"))
    return pay


class ManualPayIn(BaseModel):
    mode: str  # Bank transfer | Cheque/DD | Cash
    amount: float = Field(gt=0)
    reference: str = Field(min_length=3, max_length=60)  # UTR / cheque no.
    date: str = ""
    bank: str = ""
    status: str = "Cleared"  # Cleared | Bounced


async def _record_txn(tid, a, txn, by):
    pay = a["payment"]
    pay["txns"].append(txn)
    pay["paid"] = round(sum(t["amount"] for t in pay["txns"] if t["status"] in ("Captured", "Cleared")))
    pay["status"] = "Completed" if pay["paid"] >= pay["amount"] else ("Partial" if pay["paid"] > 0 else ("Failed" if txn["status"] in ("Failed", "Bounced") else "Pending"))
    await db.applicants.update_one({"id": a["id"]}, {"$set": {"payment": pay, "updated_at": now_iso()}})
    await event(tid, a["id"], "payment", f"{txn['mode']} Rs {txn['amount']} ({txn.get('reference', '')}) — {txn['status']}; payment {pay['status']}", by)
    if pay["status"] == "Completed" and a.get("status") != "open":
        await event(tid, a["id"], "escalation", "Payment completed on a closed applicant — held for review, no student created", "System")
    elif pay["status"] == "Completed" and not a.get("student_id"):
        await move(tid, a, "payment_received", "System", f"Rs {pay['paid']} received")
        await create_student(tid, a, by)
    return pay


@router.post("/crm/applicants/{aid}/payment/manual")
async def manual_payment(aid: str, body: ManualPayIn, p: Principal = Depends(need(CRM_FEES))):
    a = await _get(p, aid)
    _open(a)
    if not a.get("payment"):
        raise HTTPException(400, "Create the payment link first")
    if body.mode not in ("Bank transfer", "Cheque/DD", "Cash"):
        raise HTTPException(400, "Mode must be Bank transfer, Cheque/DD or Cash")
    if a["payment"]["status"] == "Completed":
        raise HTTPException(400, "Payment is already complete")
    if await db.applicants.find_one({"tenant_id": p.tenant_id, "payment.txns.reference": body.reference}):
        raise HTTPException(400, "This UTR / cheque number is already recorded")
    if body.date:
        _valid_date(body.date)
    txn = {"id": new_id(), "mode": body.mode, "amount": round(body.amount), "reference": body.reference, "date": body.date or today_str(), "bank": body.bank,
           "status": "Bounced" if body.status == "Bounced" else "Cleared", "by": p.name, "at": now_iso()}
    pay = await _record_txn(p.tenant_id, a, txn, p.name)
    await audit(p, "crm.payment.manual", "applicant", aid, f"{body.mode} {body.amount} {body.reference}")
    return pay


def _rzp():
    kid, sec = os.environ.get("RAZORPAY_KEY_ID"), os.environ.get("RAZORPAY_KEY_SECRET")
    if not (kid and sec):
        return None
    import razorpay
    return razorpay.Client(auth=(kid, sec))


@router.get("/public/crm/pay/{token}")
async def public_pay(token: str):
    a = await db.applicants.find_one({"payment.token": token}, {"_id": 0})
    if not a:
        raise HTTPException(404, "Payment link not found")
    pay = a["payment"]
    if pay["status"] in ("Pending", "Failed") and pay.get("expires_on", "9") < today_str():
        pay["status"] = "Expired"
        await db.applicants.update_one({"id": a["id"]}, {"$set": {"payment.status": "Expired"}})
    t = await db.tenants.find_one({"id": a["tenant_id"]}, {"_id": 0, "name": 1})
    bank = (await settings(a["tenant_id"])).get("bank") or {}
    return {"institution": t, "app_no": a["app_no"], "student": a["student"]["name"], "grade": a["grade_name"], "amount": pay["amount"], "paid": pay["paid"],
            "due": max(0, pay["amount"] - pay["paid"]), "status": pay["status"], "online": bool(_rzp()), "bank": bank, "admission_no": a.get("admission_no")}


@router.post("/public/crm/pay/{token}/order")
async def create_order(token: str):
    a = await db.applicants.find_one({"payment.token": token}, {"_id": 0})
    if not a or a["payment"]["status"] in ("Completed", "Expired", "Cancelled") or a.get("status") != "open":
        raise HTTPException(400, "This payment link is not payable")
    c = _rzp()
    if not c:
        raise HTTPException(400, "Online payment is not enabled yet — please use bank transfer or cheque")
    due = max(0, a["payment"]["amount"] - a["payment"]["paid"])
    order = c.order.create({"amount": int(due * 100), "currency": "INR", "receipt": a["app_no"][:40], "notes": {"applicant_id": a["id"], "tenant_id": a["tenant_id"]}})
    await db.applicants.update_one({"id": a["id"]}, {"$set": {"payment.order_id": order["id"]}})
    t = await db.tenants.find_one({"id": a["tenant_id"]}, {"_id": 0, "name": 1})
    return {"key_id": os.environ["RAZORPAY_KEY_ID"], "order_id": order["id"], "amount": order["amount"], "currency": "INR", "name": (t or {}).get("name"),
            "description": f"Admission fee — {a['app_no']}", "prefill": {"name": a["parent_name"], "email": a["email"], "contact": a["phone"]}}


class VerifyIn(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


@router.post("/public/crm/pay/{token}/verify")
async def verify_payment(token: str, body: VerifyIn):
    a = await db.applicants.find_one({"payment.token": token}, {"_id": 0})
    if not a or a["payment"].get("order_id") != body.razorpay_order_id:
        raise HTTPException(400, "Order mismatch")
    sec = os.environ.get("RAZORPAY_KEY_SECRET", "")
    expected = hmac.new(sec.encode(), f"{body.razorpay_order_id}|{body.razorpay_payment_id}".encode(), hashlib.sha256).hexdigest()
    if not sec or not hmac.compare_digest(expected, body.razorpay_signature):
        txn = {"id": new_id(), "mode": "Online (Razorpay)", "amount": 0, "reference": body.razorpay_payment_id, "status": "Failed", "by": "Gateway", "at": now_iso()}
        await _record_txn(a["tenant_id"], a, txn, "Gateway")
        raise HTTPException(400, "Payment could not be verified")
    if any(t.get("reference") == body.razorpay_payment_id for t in a["payment"]["txns"]):
        return a["payment"]
    due = max(0, a["payment"]["amount"] - a["payment"]["paid"])
    txn = {"id": new_id(), "mode": "Online (Razorpay)", "amount": due, "reference": body.razorpay_payment_id, "order_id": body.razorpay_order_id, "status": "Captured", "by": "Gateway", "at": now_iso()}
    pay = await _record_txn(a["tenant_id"], a, txn, "Gateway")
    a = await db.applicants.find_one({"id": a["id"]}, {"_id": 0})
    return {**pay, "admission_no": a.get("admission_no")}


@router.post("/webhooks/razorpay")
async def razorpay_webhook(request: Request):
    secret = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "")
    raw = await request.body()
    sig = request.headers.get("X-Razorpay-Signature", "")
    if not secret or not hmac.compare_digest(hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest(), sig):
        raise HTTPException(400, "Bad signature")
    import json
    ev = json.loads(raw)
    if ev.get("event") == "payment.captured":
        ent = ev["payload"]["payment"]["entity"]
        a = await db.applicants.find_one({"payment.order_id": ent.get("order_id")}, {"_id": 0})
        if a and not any(t.get("reference") == ent["id"] for t in a["payment"]["txns"]):
            await _record_txn(a["tenant_id"], a, {"id": new_id(), "mode": "Online (Razorpay)", "amount": ent["amount"] / 100, "reference": ent["id"],
                                                  "order_id": ent.get("order_id"), "status": "Captured", "by": "Webhook", "at": now_iso()}, "Gateway")
    return {"ok": True}


async def create_student(tid, a, by):
    """ONLY called when payment is Completed: Student Master record + parent login link + Part B adoption record."""
    from routes.institution import next_number
    from routes.admissions import link_parent
    tenant = await db.tenants.find_one({"id": tid}, {"_id": 0})
    ay = await db.academic_years.find_one({"tenant_id": tid, "is_current": True}, {"_id": 0}) or {}
    adm_p = Principal({"user_id": "system", "email": "system", "tenant_id": tid, "roles": ["institution_admin"], "name": by})
    r = Repo(adm_p)
    adm = await next_number(r, tenant, "admission_no", "students")
    code = await next_number(r, tenant, "student_id", "students")
    parent_ids = await link_parent(adm_p, a.get("email"), a["parent_name"])
    cur = {"academic_year_id": ay.get("id"), "academic_year": ay.get("name"), "grade_id": a["grade_id"], "section_id": None, "roll_no": None, "status": "Onboarding"}
    prev = a.get("prev_school") or {}
    stu = await r.insert("students", {
        "admission_no": adm, "student_code": code, "name": a["student"]["name"], "dob": a["student"].get("dob", ""), "gender": a["student"].get("gender", ""),
        "photo_url": a["student"].get("photo_url", ""), "parent_name": a["parent_name"], "parent_mobile": a["phone"], "parent_email": a["email"], "parent_user_ids": parent_ids,
        "parents": a.get("parents", []), "status": "Onboarding", "admission_date": today_str(), "applicant_id": a["id"], "app_no": a["app_no"], "current": cur, "enrolments": [],
        "previous_records": ([{"id": new_id(), "school": prev.get("school"), "board": prev.get("board", ""), "academic_year": prev.get("year", ""), "grade": prev.get("last_class", ""),
                               "record_type": "Admission declaration", "source": "Admission CRM", "verification": "Unverified", "details": "", "at": now_iso()}] if prev.get("school") else []),
        "medical": "", "dietary": {}, "lateral_entry": False})
    await db.applicants.update_one({"id": a["id"]}, {"$set": {"student_id": stu["id"], "admission_no": adm}})
    a["admission_no"] = adm
    await move(tid, a, "student_created", "System", f"Admission no. {adm}")
    await message(tid, a, "created", by, admission_no=adm)
    from routes.adoption import start_adoption
    await start_adoption(tid, stu, a, by)
    logger.info("crm: student %s created from %s", adm, a["app_no"])
    return stu


# ------------------------------------------------------------------ dashboard, alerts & analytics

@router.get("/crm/dashboard")
async def crm_dashboard(p: Principal = Depends(ANY_CRM)):
    await _expire_offers(p.tenant_id)
    st = await settings(p.tenant_id)
    f = {"tenant_id": p.tenant_id}
    mine = p.can(CRM_LEADS) and not can(p, CRM_DOCS, CRM_FEES) and "admission_staff" not in p.roles
    if mine:
        f["counsellor_id"] = p.user_id
    rows = await db.applicants.find(f, {"_id": 0, "doc_token": 0}).to_list(3000)
    now = now_iso()
    fus, breaches, stuck = [], [], []
    for a in rows:
        a["sla"] = _sla(a, st)
        for fu in a.get("followups", []):
            if not fu["done"] and a["status"] == "open":
                fus.append({**fu, "applicant_id": a["id"], "student": a["student"]["name"], "app_no": a["app_no"], "overdue": fu["due_at"] < now})
        if a["sla"]["breached"]:
            breaches.append(a)
        elif a["sla"]["stuck"]:
            stuck.append(a)
    openl = [a for a in rows if a["status"] == "open"]
    by_stage = {s["key"]: sum(1 for a in openl if a["stage"] == s["key"]) for s in st["stages"]}
    today = today_str()
    lite = lambda a: {k: a.get(k) for k in ("id", "app_no", "student", "grade_name", "stage", "counsellor", "sla", "source", "updated_at")}  # noqa: E731
    return {"kpis": {"open": len(openl), "new_today": sum(1 for a in rows if a["created_at"][:10] == today), "followups_due": sum(1 for x in fus if x["due_at"][:10] <= today),
                     "overdue": sum(1 for x in fus if x["overdue"]), "sla_breaches": len(breaches), "won": sum(1 for a in rows if a["stage"] == "student_created"),
                     "conversion": round(100 * sum(1 for a in rows if a["stage"] == "student_created") / len(rows), 1) if rows else 0},
            "by_stage": by_stage, "stages": st["stages"], "followups": sorted(fus, key=lambda x: x["due_at"])[:30],
            "breaches": [lite(a) for a in breaches][:30], "stuck": [lite(a) for a in stuck][:30], "escalate_to": st["escalation"].get("escalate_to"),
            "recent": [lite(a) for a in sorted(rows, key=lambda x: x["created_at"], reverse=True)[:8]], "scope": "mine" if mine else "all"}


@router.get("/crm/analytics")
async def analytics(date_from: str = "", date_to: str = "", grade_id: str = "", p: Principal = Depends(need(CRM_FEES))):
    f = {"tenant_id": p.tenant_id}
    if grade_id:
        f["grade_id"] = grade_id
    if date_from or date_to:
        f["created_at"] = {**({"$gte": date_from} if date_from else {}), **({"$lte": date_to + "T23:59:59"} if date_to else {})}
    rows = await db.applicants.find(f, {"_id": 0}).to_list(5000)
    st = await settings(p.tenant_id)
    idx = {k: i for i, k in enumerate(STAGE_KEYS)}
    reached = lambda a, k: any(idx.get(h["stage"], -1) >= idx[k] for h in a["stage_history"])  # noqa: E731
    funnel = [{"key": s["key"], "label": s["label"], "count": sum(1 for a in rows if reached(a, s["key"]))} for s in st["stages"]]
    for i, fl in enumerate(funnel):
        fl["pct"] = round(100 * fl["count"] / funnel[0]["count"], 1) if funnel[0]["count"] else 0
    won = [a for a in rows if a["stage"] == "student_created"]

    def cycle(a):
        end = next((h["at"] for h in a["stage_history"] if h["stage"] == "student_created"), None)
        return (datetime.fromisoformat(end) - datetime.fromisoformat(a["created_at"])).days if end else None
    src = {}
    for a in rows:
        s = src.setdefault(a["source"], {"source": a["source"], "leads": 0, "won": 0, "lost": 0})
        s["leads"] += 1
        s["won"] += a["stage"] == "student_created"
        s["lost"] += a["stage"] in CLOSED
    for s in src.values():
        s["conversion"] = round(100 * s["won"] / s["leads"], 1) if s["leads"] else 0
    cs = {}
    for a in rows:
        c = cs.setdefault(a.get("counsellor") or "Unassigned", {"counsellor": a.get("counsellor") or "Unassigned", "leads": 0, "won": 0, "resp": [], "cycle": []})
        c["leads"] += 1
        if a["stage"] == "student_created":
            c["won"] += 1
            c["cycle"].append(cycle(a))
        first = next((ev for ev in a["stage_history"] if ev["stage"] not in ("enquiry", "assigned")), None)
        if first:
            c["resp"].append((datetime.fromisoformat(first["at"]) - datetime.fromisoformat(a["created_at"])).total_seconds() / 3600)
    counsellor = [{"counsellor": c["counsellor"], "leads": c["leads"], "won": c["won"], "conversion": round(100 * c["won"] / c["leads"], 1) if c["leads"] else 0,
                   "avg_response_hours": round(sum(c["resp"]) / len(c["resp"]), 1) if c["resp"] else None,
                   "avg_cycle_days": round(sum(x for x in c["cycle"] if x is not None) / len(c["cycle"]), 1) if c["cycle"] else None} for c in cs.values()]
    seats = (st.get("seats") or {})
    grades = await Repo(p).find("grades", {}, sort=[("order", 1)])
    fill = []
    for g in grades:
        cap = int(seats.get(g["id"]) or 0)
        filled = await db.students.count_documents({"tenant_id": p.tenant_id, "current.grade_id": g["id"], "status": {"$in": ["Active", "Onboarding"]}})
        fill.append({"grade": g["name"], "capacity": cap, "filled": filled, "pct": round(100 * filled / cap, 1) if cap else None,
                     "applicants": sum(1 for a in rows if a["grade_id"] == g["id"])})
    yoy = {}
    for a in rows:
        y = a["created_at"][:4]
        yy = yoy.setdefault(y, {"year": y, "leads": 0, "won": 0})
        yy["leads"] += 1
        yy["won"] += a["stage"] == "student_created"
    cycles = [x for x in (cycle(a) for a in won) if x is not None]
    return {"funnel": funnel, "sources": sorted(src.values(), key=lambda x: -x["leads"]), "counsellors": sorted(counsellor, key=lambda x: -x["leads"]), "seat_fill": fill,
            "yoy": sorted(yoy.values(), key=lambda x: x["year"]),
            "executive": {"leads": len(rows), "admitted": len(won), "conversion": round(100 * len(won) / len(rows), 1) if rows else 0,
                          "avg_days_to_admit": round(sum(cycles) / len(cycles), 1) if cycles else None,
                          "seat_fill_pct": round(100 * sum(x["filled"] for x in fill if x["capacity"]) / sum(x["capacity"] for x in fill if x["capacity"]), 1) if any(x["capacity"] for x in fill) else None}}


@router.get("/crm/analytics/export")
async def export(kind: str = "applicants", p: Principal = Depends(need(CRM_FEES))):
    out = io.StringIO()
    w = csv.writer(out)
    if kind == "applicants":
        w.writerow(["App no", "Student", "Grade", "Parent", "Phone", "Email", "Source", "Counsellor", "Stage", "Status", "Created", "Admission no"])
        for a in await db.applicants.find({"tenant_id": p.tenant_id}, {"_id": 0}).sort("created_at", -1).to_list(5000):
            w.writerow([a["app_no"], a["student"]["name"], a["grade_name"], a["parent_name"], a["phone"], a["email"], a["source"], a.get("counsellor", ""),
                        a["stage"], a["status"], a["created_at"][:10], a.get("admission_no", "")])
    else:
        data = await analytics(p=p)
        rows = data.get(kind) or []
        if rows:
            w.writerow(list(rows[0].keys()))
            for r_ in rows:
                w.writerow(list(r_.values()))
    await audit(p, "crm.export", "crm", kind)
    return StreamingResponse(iter([out.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="admissions_{kind}.csv"'})
