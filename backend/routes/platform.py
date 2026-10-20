from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from core import db, require, Principal, new_id, now_iso, hash_password
from routes.admissions import FormIn, CORE, form_fields, save_admission_form

router = APIRouter(prefix="/platform", tags=["platform"])
P = require("platform:manage")
TYPES = ["School", "College", "University", "Coaching Institute", "Vocational Institute"]


class TenantIn(BaseModel):
    name: str
    type: str = "School"
    board: str = "CBSE"
    city: str = ""
    code: str
    spoc_name: str = ""
    spoc_email: str = ""
    spoc_mobile: str = ""
    admin_name: str
    admin_email: str
    admin_password: Optional[str] = None
    subscription: list = ["Admissions", "SIS", "Attendance", "Exams"]


class TypeIn(BaseModel):
    type: str


async def _tenant(tid):
    t = await db.tenants.find_one({"id": tid}, {"_id": 0})
    if not t:
        raise HTTPException(404, "Not found")
    return t


class StatusIn(BaseModel):
    status: str
    override_reason: Optional[str] = None


async def checklist(tid):
    t = await db.tenants.find_one({"id": tid}, {"_id": 0})
    c = lambda coll, q=None: db[coll].count_documents({"tenant_id": tid, **(q or {})})
    admin_logged = await db.users.count_documents({"tenant_id": tid, "roles": "institution_admin", "last_login": {"$exists": True}})
    items = [
        ("Institution profile complete", bool(t.get("name") and t.get("board") and t.get("city"))),
        ("At least one campus configured", await c("campuses") > 0),
        ("Current academic year defined", await c("academic_years", {"is_current": True}) > 0),
        ("Grades and sections defined", await c("sections") > 0),
        ("At least one staff account active", await c("users") > 0),
        ("Communication templates configured", True),
        ("Institution admin has logged in", admin_logged > 0),
    ]
    return [{"item": i, "done": d} for i, d in items]


@router.get("/stats")
async def stats(p: Principal = Depends(P)):
    return {"tenants": await db.tenants.count_documents({}), "live": await db.tenants.count_documents({"status": "Live"}),
            "students": await db.students.count_documents({}), "users": await db.users.count_documents({"tenant_id": {"$ne": None}})}


@router.get("/tenants")
async def list_tenants(p: Principal = Depends(P)):
    out = []
    for t in await db.tenants.find({}, {"_id": 0}).sort("created_at", -1).to_list(500):
        cl = await checklist(t["id"])
        t["students"] = await db.students.count_documents({"tenant_id": t["id"]})
        t["users"] = await db.users.count_documents({"tenant_id": t["id"]})
        t["checklist"] = cl
        t["progress"] = round(100 * sum(1 for i in cl if i["done"]) / len(cl))
        out.append(t)
    return out


@router.post("/tenants")
async def create_tenant(body: TenantIn, p: Principal = Depends(P)):
    email = body.admin_email.strip().lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(409, "A user with this admin email already exists")
    if body.type not in TYPES:
        raise HTTPException(400, "Unknown institution type")
    if await db.tenants.find_one({"code": body.code.upper()}):
        raise HTTPException(409, "Institution code already in use")
    tid = new_id("t_")
    t = {"id": tid, "name": body.name, "type": body.type, "board": body.board, "city": body.city, "code": body.code.upper(),
         "spoc": {"name": body.spoc_name, "email": body.spoc_email, "mobile": body.spoc_mobile},
         "subscription": body.subscription, "status": "Onboarding", "kyc_status": "Pending",
         "settings": {"attendance_threshold": 75}, "created_at": now_iso()}
    await db.tenants.insert_one(dict(t))
    await db.users.insert_one({"user_id": new_id("user_"), "email": email, "name": body.admin_name, "tenant_id": tid,
                               "roles": ["institution_admin"], "active": True, "created_at": now_iso(),
                               **({"password_hash": hash_password(body.admin_password)} if body.admin_password else {})})
    await db.audit_logs.insert_one({"id": new_id(), "tenant_id": tid, "user_id": p.user_id, "user_name": p.name,
                                    "action": "tenant.create", "entity": "tenant", "entity_id": tid, "detail": body.name, "at": now_iso()})
    t.pop("_id", None)
    return t


@router.patch("/tenants/{tid}/type")
async def set_type(tid: str, body: TypeIn, p: Principal = Depends(P)):
    t = await _tenant(tid)
    if body.type not in TYPES:
        raise HTTPException(400, "Unknown institution type")
    await db.tenants.update_one({"id": tid}, {"$set": {"type": body.type}})
    await db.audit_logs.insert_one({"id": new_id(), "tenant_id": tid, "user_id": p.user_id, "user_name": p.name,
                                    "action": "tenant.type", "entity": "tenant", "entity_id": tid, "detail": f"{t.get('type')} -> {body.type}", "at": now_iso()})
    return {"ok": True}


@router.get("/tenants/{tid}/admission-form")
async def get_tenant_form(tid: str, p: Principal = Depends(P)):
    await _tenant(tid)
    return {"core": CORE, "fields": await form_fields(tid)}


@router.put("/tenants/{tid}/admission-form")
async def put_tenant_form(tid: str, body: FormIn, p: Principal = Depends(P)):
    await _tenant(tid)
    return await save_admission_form(tid, body, p)


@router.patch("/tenants/{tid}/status")
async def set_status(tid: str, body: StatusIn, p: Principal = Depends(P)):
    t = await db.tenants.find_one({"id": tid}, {"_id": 0})
    if not t:
        raise HTTPException(404, "Not found")
    if body.status not in ("Onboarding", "Live", "Suspended", "Verified", "Rejected", "More Information Required", "Under Review"):
        raise HTTPException(400, "Invalid status")
    upd = {"status": body.status}
    if body.status == "Live":
        pending = [i["item"] for i in await checklist(tid) if not i["done"]]
        if pending and not body.override_reason:
            raise HTTPException(400, "Checklist incomplete: " + "; ".join(pending))
        if pending:
            upd["live_override_reason"] = body.override_reason
    if body.status in ("Verified", "Rejected", "More Information Required", "Under Review"):
        upd = {"kyc_status": body.status}
    await db.tenants.update_one({"id": tid}, {"$set": upd})
    await db.audit_logs.insert_one({"id": new_id(), "tenant_id": tid, "user_id": p.user_id, "user_name": p.name,
                                    "action": "tenant.status", "entity": "tenant", "entity_id": tid, "detail": str(upd), "at": now_iso()})
    return {"ok": True}
