import re
from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request, Response
from pydantic import BaseModel
from core import require, current_principal, Principal, Repo, audit, db, new_id, now_iso, now, today_str, next_seq, format_no, render, visible_student, _user_from_request
from storage import put_object, get_object

router = APIRouter(tags=["institution"])

NUMBERING = {"admission_no": "{CODE}/{YYYY}/{SEQ:4}", "student_id": "STU{SEQ:5}", "staff_id": "EMP{SEQ:4}", "tc": "TC/{YYYY}/{SEQ:4}",
             "certificate": "CERT/{YYYY}/{SEQ:4}", "receipt": "RCPT/{YY}/{SEQ:5}", "invoice": "INV/{YY}/{SEQ:5}"}
CERTS = {
    "bonafide": ("Bonafide Certificate", "This is to certify that {{student_name}}, child of {{parent_name}}, bearing admission no. {{admission_no}}, is a bonafide student of {{institution}}, studying in {{class}} during the academic year {{academic_year}}. As per school records the date of birth is {{dob}}.\n\nThis certificate is issued on request for the purpose of {{purpose}}."),
    "character": ("Character Certificate", "This is to certify that {{student_name}} (Adm. No. {{admission_no}}), child of {{parent_name}}, has been a student of {{institution}} in {{class}}. To the best of our knowledge, {{student_name}} bears a good moral character.\n\nIssued for the purpose of {{purpose}}."),
    "conduct": ("Conduct Certificate", "This is to certify that the conduct and behaviour of {{student_name}} (Adm. No. {{admission_no}}), {{class}}, during the academic year {{academic_year}} at {{institution}} has been good.\n\nIssued for the purpose of {{purpose}}."),
    "sports": ("Sports Certificate", "This is to certify that {{student_name}} of {{class}}, {{institution}}, participated in {{details}} and represented the institution with commendable sportsmanship."),
    "achievement": ("Certificate of Achievement", "Awarded to {{student_name}} of {{class}}, {{institution}}, in recognition of {{details}}."),
    "authority_letter": ("Authority Letter", "This letter authorises {{details}} to act on behalf of the parent of {{student_name}} (Adm. No. {{admission_no}}, {{class}}) for the purpose of {{purpose}}."),
    "transfer": ("Transfer Certificate", "Name of student: {{student_name}}\nAdmission no.: {{admission_no}}\nAPAAR ID: {{apaar_id}}\nParent / guardian: {{parent_name}}\nDate of birth: {{dob}}\nClass last studied: {{class}} ({{academic_year}})\nDate of admission: {{admission_date}}\nReason for leaving: {{purpose}}\nGeneral conduct: Good\n\nCertified that the above information is in accordance with the school register."),
}
EVENTS = {"admission.enquiry": "Admission", "admission.enrolled": "Admission", "attendance.absent": "Attendance", "attendance.late": "Attendance",
          "leave.applied": "Attendance", "leave.approved": "Attendance", "leave.rejected": "Attendance", "result.published": "Exam",
          "exam.schedule": "Exam", "circular": "Circular", "homework.assigned": "Homework", "online_class.scheduled": "Homework",
          "transport.delay": "Transport", "health.checkup": "Health", "fee.reminder": "Fee"}
LANGS = {"en": "English", "hi": "Hindi", "mr": "Marathi", "gu": "Gujarati", "bn": "Bengali", "ta": "Tamil", "te": "Telugu", "kn": "Kannada"}
SUGGESTED = {"attendance.absent": "Dear {{parent_name}}, {{student_name}} was absent today ({{date}}). Please inform the class teacher. Regards {{school_code}}",
             "result.published": "Dear {{parent_name}}, the report card of {{student_name}} is now available on the parent portal. Regards {{school_code}}",
             "admission.enquiry": "Dear {{parent_name}}, thank you for your admission enquiry for {{student_name}} at {{institution}}. Regards {{school_code}}"}
SLA_HOURS = {"Critical": 4, "High": 8, "Medium": 24, "Low": 72}
CFG = require("config:manage")


async def _tenant(tid):
    return await db.tenants.find_one({"id": tid}, {"_id": 0}) or {}


def numbering_of(t):
    return {**NUMBERING, **({"admission_no": t["admission_no_format"]} if t.get("admission_no_format") else {}), **(t.get("numbering") or {})}


SEQ_QUERY = {"staff_id": {"staff_id": {"$exists": True}}, "student_id": {"student_code": {"$exists": True}},
             "tc": {"type": "transfer"}, "certificate": {"type": {"$ne": "transfer"}}}


async def next_number(r, t, key, coll):
    return format_no(numbering_of(t)[key], t.get("code"), await next_seq(r, key, coll, SEQ_QUERY.get(key)))


class NumberingIn(BaseModel):
    numbering: dict[str, str]


@router.get("/numbering")
async def get_numbering(p: Principal = Depends(CFG)):
    t = await _tenant(p.tenant_id)
    n = numbering_of(t)
    return {"numbering": n, "preview": {k: format_no(v, t.get("code"), 1) for k, v in n.items()}}


@router.put("/numbering")
async def put_numbering(body: NumberingIn, p: Principal = Depends(CFG)):
    out = {}
    for k, v in body.numbering.items():
        if k not in NUMBERING:
            raise HTTPException(400, f"Unknown series {k}")
        v = v.strip()
        if "{SEQ" not in v or len(v) > 40 or not re.fullmatch(r"[A-Za-z0-9/\-_.{}: ]+", v):
            raise HTTPException(400, f"Format for {k} must include {{SEQ}} and use letters, numbers, / - _ . only")
        out[k] = v
    await db.tenants.update_one({"id": p.tenant_id}, {"$set": {"numbering": out}})
    await audit(p, "config.numbering", "tenant", p.tenant_id, ", ".join(out))
    return await get_numbering(p)


class CertTplIn(BaseModel):
    title: str
    body: str


@router.get("/certificates/templates")
async def cert_templates(p: Principal = Depends(require("students:manage"))):
    custom = {c["type"]: c for c in await Repo(p).find("cert_templates")}
    return [{"type": k, "title": custom.get(k, {}).get("title", v[0]), "body": custom.get(k, {}).get("body", v[1]), "customised": k in custom}
            for k, v in CERTS.items()]


@router.put("/certificates/templates/{ctype}")
async def put_cert_template(ctype: str, body: CertTplIn, p: Principal = Depends(CFG)):
    if ctype not in CERTS:
        raise HTTPException(404, "Unknown certificate type")
    if not body.title.strip() or not body.body.strip() or len(body.body) > 4000:
        raise HTTPException(400, "Title and text are required (max 4000 characters)")
    await Repo(p).update("cert_templates", {"type": ctype}, {"title": body.title.strip()[:80], "body": body.body.strip()}, upsert=True)
    await audit(p, "certificate.template", "cert_template", ctype)
    return {"ok": True}


@router.delete("/certificates/templates/{ctype}")
async def reset_cert_template(ctype: str, p: Principal = Depends(CFG)):
    await Repo(p).delete("cert_templates", {"type": ctype})
    return {"ok": True}


class CertIn(BaseModel):
    student_id: str
    type: str
    purpose: str = ""
    details: str = ""


async def _class_label(r, s):
    cur = s.get("current") or {}
    sec = await r.find_one("sections", {"id": cur.get("section_id")}) if cur.get("section_id") else None
    g = await r.find_one("grades", {"id": cur.get("grade_id")}) if cur.get("grade_id") else None
    return f"{g['name'] if g else ''}{'-' + sec['name'] if sec else ''}" or "—", cur.get("academic_year", "")


@router.post("/certificates")
async def issue_certificate(body: CertIn, p: Principal = Depends(require("students:manage"))):
    r = Repo(p)
    if body.type not in CERTS:
        raise HTTPException(400, "Unknown certificate type")
    s = await visible_student(r, p, body.student_id)
    t = await _tenant(p.tenant_id)
    tpl = await r.find_one("cert_templates", {"type": body.type}) or {"title": CERTS[body.type][0], "body": CERTS[body.type][1]}
    cls, ay = await _class_label(r, s)
    vars_ = {"student_name": s["name"], "parent_name": s.get("parent_name", ""), "admission_no": s.get("admission_no", ""), "apaar_id": s.get("apaar_id") or "—",
             "dob": s.get("dob", ""), "class": cls, "academic_year": ay, "institution": t.get("name", ""), "admission_date": s.get("admission_date", ""),
             "purpose": body.purpose.strip()[:200] or "official use", "details": body.details.strip()[:300], "date": today_str()}
    number = await next_number(r, t, "tc" if body.type == "transfer" else "certificate", "certificates")
    c = await r.insert("certificates", {"number": number, "type": body.type, "title": tpl["title"], "body": render(tpl["body"], vars_),
                                        "student_id": s["id"], "student_name": s["name"], "admission_no": s.get("admission_no", ""),
                                        "issued_on": today_str(), "issued_by": p.name})
    await audit(p, "certificate.issue", "certificate", c["id"], number)
    return c


@router.get("/certificates")
async def list_certificates(student_id: str, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    await visible_student(r, p, student_id)
    return await r.find("certificates", {"student_id": student_id}, sort=[("created_at", -1)])


@router.get("/certificates/{cid}")
async def get_certificate(cid: str, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    c = await r.get("certificates", cid)
    await visible_student(r, p, c["student_id"])
    t = await _tenant(p.tenant_id)
    c["institution"] = {k: t.get(k, "") for k in ("name", "address", "phone", "email", "website", "logo", "motto", "board", "registration_no", "brand_color")}
    return c


class CommIn(BaseModel):
    event: str
    language: str = "en"
    body: str
    enabled: bool = True


@router.get("/comm-templates")
async def comm_templates(p: Principal = Depends(CFG)):
    return {"templates": await Repo(p).find("comm_templates", sort=[("event", 1)]), "events": EVENTS, "languages": LANGS, "suggested": SUGGESTED,
            "variables": ["student_name", "parent_name", "admission_no", "school_code", "institution", "date", "message"]}


@router.post("/comm-templates")
async def save_comm_template(body: CommIn, p: Principal = Depends(CFG)):
    if body.event not in EVENTS or body.language not in LANGS:
        raise HTTPException(400, "Unknown event or language")
    if not body.body.strip() or len(body.body) > 640:
        raise HTTPException(400, "Message must be 1-640 characters")
    r = Repo(p)
    await r.update("comm_templates", {"event": body.event, "language": body.language},
                   {"body": body.body.strip(), "enabled": body.enabled, "category": EVENTS[body.event]}, upsert=True)
    await audit(p, "config.comm_template", "comm_template", body.event, body.language)
    saved = await r.find_one("comm_templates", {"event": body.event, "language": body.language})
    return {k: v for k, v in saved.items() if k != "_id"}


@router.delete("/comm-templates/{tid_}")
async def delete_comm_template(tid_: str, p: Principal = Depends(CFG)):
    await Repo(p).delete("comm_templates", {"id": tid_})
    return {"ok": True}


class ConsentIn(BaseModel):
    comm_opt_out: list[str] = []
    preferred_language: str = "en"


@router.patch("/students/{sid}/consent")
async def set_consent(sid: str, body: ConsentIn, p: Principal = Depends(require("students:read"))):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    if not (p.can("students:manage") or p.user_id in (s.get("parent_user_ids") or [])):
        raise HTTPException(403, "Only the parent or the school office can change consent")
    if any(c not in ("sms", "email", "whatsapp") for c in body.comm_opt_out) or body.preferred_language not in LANGS:
        raise HTTPException(400, "Invalid consent settings")
    await r.update("students", {"id": sid}, {"comm_opt_out": body.comm_opt_out, "preferred_language": body.preferred_language,
                                             "consent_updated": {"by": p.name, "at": now_iso()}})
    await audit(p, "student.consent", "student", sid, f"opt-out {body.comm_opt_out}")
    return {"ok": True}


class TicketIn(BaseModel):
    title: str
    description: str = ""
    priority: str = "Medium"


async def new_ticket(tid, body: TicketIn, by):
    if body.priority not in SLA_HOURS or not body.title.strip():
        raise HTTPException(400, "Title and a valid priority are required")
    n = (await db.counters.find_one_and_update({"_id": "support_tickets"}, {"$inc": {"n": 1}}, upsert=True, return_document=True))["n"]
    doc = {"id": new_id(), "number": f"TKT-{n:05d}", "tenant_id": tid, "title": body.title.strip()[:120], "description": body.description.strip()[:2000],
           "priority": body.priority, "status": "Open", "assignee": "", "escalated": False, "raised_by": by,
           "sla_due": (now() + timedelta(hours=SLA_HOURS[body.priority])).isoformat(), "comments": [], "created_at": now_iso()}
    await db.support_tickets.insert_one(dict(doc))
    return doc


def with_sla(t):
    t["overdue"] = t["status"] in ("Open", "In Progress") and t["sla_due"] < now_iso()
    return t


@router.get("/support/tickets")
async def my_tickets(p: Principal = Depends(CFG)):
    return [with_sla(t) for t in await db.support_tickets.find({"tenant_id": p.tenant_id}, {"_id": 0}).sort("created_at", -1).to_list(200)]


@router.post("/support/tickets")
async def raise_ticket(body: TicketIn, p: Principal = Depends(CFG)):
    t = await new_ticket(p.tenant_id, body, p.name)
    await audit(p, "support.ticket", "ticket", t["id"], t["number"])
    return t


@router.get("/go-live")
async def my_golive(p: Principal = Depends(CFG)):
    from routes.platform import checklist
    t = await _tenant(p.tenant_id)
    return {"status": t.get("status"), "admin_ready": bool(t.get("admin_ready")), "checklist": await checklist(p.tenant_id)}


@router.post("/go-live/confirm")
async def confirm_ready(p: Principal = Depends(require("users:manage"))):
    if not p.has("institution_admin"):
        raise HTTPException(403, "Only the institution admin can confirm readiness")
    await db.tenants.update_one({"id": p.tenant_id}, {"$set": {"admin_ready": True, "admin_ready_by": p.name, "admin_ready_at": now_iso()}})
    await audit(p, "tenant.ready", "tenant", p.tenant_id)
    return {"ok": True}


LOGO_EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}


@router.post("/branding/logo")
async def upload_logo(request: Request, file: UploadFile = File(...), p: Principal = Depends(current_principal)):
    if not p.has("institution_admin", "campus_admin"):
        raise HTTPException(403, "Only an institution or campus admin can change the logo")
    ct = (file.content_type or "").lower()
    if ct not in LOGO_EXT:
        raise HTTPException(400, "Logo must be a PNG, JPG, WEBP, SVG or GIF image")
    data = await file.read()
    if len(data) > 1_000_000:
        raise HTTPException(400, "Logo must be under 1 MB")
    r = Repo(p)
    path = await put_object(p.tenant_id, data, LOGO_EXT[ct], ct)
    await db.files.update_many({"tenant_id": p.tenant_id, "kind": "logo", "is_deleted": False}, {"$set": {"is_deleted": True}})
    doc = await r.insert("files", {"path": path, "content_type": ct, "ext": LOGO_EXT[ct], "kind": "logo",
                                   "is_deleted": False, "size": len(data)})
    url = f"/api/files/{doc['id']}"
    await db.tenants.update_one({"id": p.tenant_id}, {"$set": {"logo": url}})
    await audit(p, "branding.logo", "tenant", p.tenant_id, url)
    return {"ok": True, "logo": url}


files_public = APIRouter(tags=["files"])


@files_public.get("/files/{fid}")
async def serve_file(fid: str, request: Request):
    doc = await db.files.find_one({"id": fid, "is_deleted": False}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "File not found")
    if doc.get("kind") == "logo":
        cache = "public, max-age=86400"
    else:
        uid = await _user_from_request(request)
        if not uid:
            raise HTTPException(401, "Not authenticated")
        u = await db.users.find_one({"user_id": uid}, {"_id": 0, "tenant_id": 1})
        if not u or u.get("tenant_id") != doc.get("tenant_id"):
            raise HTTPException(403, "Not allowed")
        cache = "private, max-age=3600"
    try:
        content, ct = await get_object(doc["path"])
    except FileNotFoundError:
        raise HTTPException(404, "File not found")
    return Response(content=content, media_type=doc.get("content_type") or ct, headers={"Cache-Control": cache})
