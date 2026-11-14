from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from core import db, require, Principal, new_id, now_iso, hash_password, format_no
from routes.admissions import FormIn, CORE, form_fields, save_admission_form
from routes.institution import TicketIn, new_ticket, with_sla, SLA_HOURS

router = APIRouter(prefix="/platform", tags=["platform"])
P = require("platform:manage")
TYPES = ["School", "College", "University", "Coaching Institute", "Vocational Institute"]
SERVICES = ["Admissions", "SIS", "Fees", "Career Hub", "Fee Financing", "Wellbeing", "Full ERP"]
STAGES = ["New", "Contacted", "Demo", "Proposal", "Won", "Lost"]


async def _log(p, tid, action, detail=""):
    await db.audit_logs.insert_one({"id": new_id(), "tenant_id": tid, "user_id": p.user_id, "user_name": p.name, "action": action,
                                    "entity": "tenant", "entity_id": tid, "detail": detail, "at": now_iso()})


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
    fees = "Fees" in (t.get("subscription") or [])
    items = [
        ("Institution profile complete", all(t.get(k) for k in ("name", "legal_name", "registration_no", "board", "address", "phone", "email"))),
        ("SPOC KYC verified", t.get("kyc_status") == "Verified"),
        ("At least one campus configured with an admin", await c("campuses") > 0 and await c("users", {"roles": {"$in": ["institution_admin", "campus_admin"]}}) > 0),
        ("Academic structure defined for current year", await c("academic_years", {"is_current": True}) > 0 and await c("sections") > 0),
        ("Communication channel configured and tested", bool(t.get("comm_tested"))),
        ("Agreement signed", (t.get("agreement") or {}).get("status") == "Signed"),
        ("Data import done or confirmed not required", t.get("data_import") in ("Done", "Not required")),
        ("Test transaction validated" if fees else "Test transaction (not needed — fee module inactive)", bool(t.get("fee_test_done")) if fees else True),
        ("Admin logged in and confirmed readiness", admin_logged > 0 and bool(t.get("admin_ready"))),
    ]
    return [{"item": i, "done": d} for i, d in items]


@router.get("/stats")
async def stats(p: Principal = Depends(P)):
    by_status = {x["_id"]: x["n"] for x in await db.tenants.aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}]).to_list(20)}
    mrr = sum(float((t.get("billing") or {}).get("monthly_fee") or 0) for t in await db.tenants.find({"status": "Live"}, {"_id": 0, "billing": 1}).to_list(1000))
    open_t = await db.support_tickets.find({"status": {"$in": ["Open", "In Progress"]}}, {"_id": 0}).to_list(1000)
    return {"tenants": await db.tenants.count_documents({}), "live": by_status.get("Live", 0), "by_status": by_status,
            "kyc_pending": await db.tenants.count_documents({"kyc_status": {"$ne": "Verified"}}),
            "students": await db.students.count_documents({}), "users": await db.users.count_documents({"tenant_id": {"$ne": None}}),
            "prospects": await db.prospects.count_documents({"stage": {"$nin": ["Won", "Lost"]}}), "mrr": mrr,
            "open_tickets": len(open_t), "overdue_tickets": sum(1 for t in open_t if with_sla(t)["overdue"]),
            "unpaid_invoices": await db.saas_invoices.count_documents({"status": "Unpaid"})}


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
        if pending:
            raise HTTPException(400, "Go-live checklist incomplete: " + "; ".join(pending))
    if body.status in ("Verified", "Rejected", "More Information Required", "Under Review"):
        upd = {"kyc_status": body.status}
    await db.tenants.update_one({"id": tid}, {"$set": upd})
    await db.audit_logs.insert_one({"id": new_id(), "tenant_id": tid, "user_id": p.user_id, "user_name": p.name,
                                    "action": "tenant.status", "entity": "tenant", "entity_id": tid, "detail": str(upd), "at": now_iso()})
    return {"ok": True}


@router.patch("/tenants/{tid}/crm")
async def update_crm(tid: str, body: dict, p: Principal = Depends(P)):
    t = await _tenant(tid)
    for k in ("spoc", "compliance", "agreement", "billing"):
        if k in body and not isinstance(body[k], dict):
            raise HTTPException(400, f"{k} must be an object")
    if "subscription" in body and not isinstance(body["subscription"], list):
        raise HTTPException(400, "subscription must be a list")
    upd = {}
    if "spoc" in body:
        upd["spoc"] = {k: str(body["spoc"].get(k, ""))[:120] for k in ("name", "email", "mobile", "designation")}
    if "subscription" in body:
        if any(s not in SERVICES and s not in (t.get("subscription") or []) for s in body["subscription"]):
            raise HTTPException(400, "Unknown Biglyp service")
        upd["subscription"] = body["subscription"]
    if "compliance" in body:
        c = body["compliance"]
        upd["compliance"] = {k: bool(c.get(k)) for k in ("dpdpa", "rte", "ugc_aicte")} | {"notes": str(c.get("notes", ""))[:500]}
    if "agreement" in body:
        a = body["agreement"]
        if a.get("status") not in ("Not sent", "Sent", "Signed"):
            raise HTTPException(400, "Agreement status must be Not sent, Sent or Signed")
        upd["agreement"] = {"status": a["status"], "signatory": str(a.get("signatory", ""))[:120], "signed_on": str(a.get("signed_on", ""))[:10]}
    if "billing" in body:
        b = body["billing"]
        try:
            setup, monthly = float(b.get("setup_fee") or 0), float(b.get("monthly_fee") or 0)
        except (TypeError, ValueError):
            raise HTTPException(400, "Fees must be numbers")
        if setup < 0 or monthly < 0 or b.get("cycle", "Monthly") not in ("Monthly", "Quarterly", "Annual"):
            raise HTTPException(400, "Invalid billing plan")
        upd["billing"] = {"setup_fee": setup, "monthly_fee": monthly, "cycle": b.get("cycle", "Monthly")}
    if "data_import" in body:
        if body["data_import"] not in ("Pending", "Done", "Not required"):
            raise HTTPException(400, "Invalid data import status")
        upd["data_import"] = body["data_import"]
    for k in ("comm_tested", "fee_test_done"):
        if k in body:
            upd[k] = bool(body[k])
    await db.tenants.update_one({"id": tid}, {"$set": upd})
    await _log(p, tid, "tenant.crm", ", ".join(upd))
    return {"ok": True, "checklist": await checklist(tid)}


class InvoiceIn(BaseModel):
    kind: str = "Recurring"
    amount: float
    period: str = ""


@router.post("/tenants/{tid}/invoices")
async def create_invoice(tid: str, body: InvoiceIn, p: Principal = Depends(P)):
    t = await _tenant(tid)
    if body.amount <= 0 or body.kind not in ("Setup", "Recurring"):
        raise HTTPException(400, "Amount must be positive and type Setup or Recurring")
    n = (await db.counters.find_one_and_update({"_id": "saas_invoices"}, {"$inc": {"n": 1}}, upsert=True, return_document=True))["n"]
    inv = {"id": new_id(), "number": format_no("BGL/INV/{YY}/{SEQ:4}", "", n), "tenant_id": tid, "tenant_name": t["name"], "kind": body.kind,
           "amount": round(body.amount, 2), "period": body.period[:40], "status": "Unpaid", "created_at": now_iso()}
    await db.saas_invoices.insert_one(dict(inv))
    await _log(p, tid, "invoice.create", inv["number"])
    return inv


@router.get("/invoices")
async def list_invoices(p: Principal = Depends(P)):
    return await db.saas_invoices.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)


@router.patch("/invoices/{iid}")
async def update_invoice(iid: str, body: dict, p: Principal = Depends(P)):
    if body.get("status") not in ("Unpaid", "Paid", "Cancelled"):
        raise HTTPException(400, "Invalid status")
    res = await db.saas_invoices.update_one({"id": iid}, {"$set": {"status": body["status"], "paid_on": now_iso()[:10] if body["status"] == "Paid" else ""}})
    if not res.matched_count:
        raise HTTPException(404, "Invoice not found")
    return {"ok": True}


class ProspectIn(BaseModel):
    name: str
    type: str = "School"
    city: str = ""
    spoc_name: str = ""
    spoc_email: str = ""
    spoc_mobile: str = ""
    stage: str = "New"
    services: list[str] = []
    notes: str = ""
    next_follow_up: str = ""


def _prospect(body: ProspectIn):
    if not body.name.strip() or body.type not in TYPES or body.stage not in STAGES or any(s not in SERVICES for s in body.services):
        raise HTTPException(400, "Name, a valid type, stage and services are required")
    return {**body.model_dump(), "name": body.name.strip()[:120], "notes": body.notes[:1000]}


@router.get("/prospects")
async def list_prospects(p: Principal = Depends(P)):
    return await db.prospects.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)


@router.post("/prospects")
async def create_prospect(body: ProspectIn, p: Principal = Depends(P)):
    doc = {"id": new_id(), **_prospect(body), "created_at": now_iso(), "owner": p.name}
    await db.prospects.insert_one(dict(doc))
    return doc


@router.put("/prospects/{pid}")
async def update_prospect(pid: str, body: ProspectIn, p: Principal = Depends(P)):
    res = await db.prospects.update_one({"id": pid}, {"$set": _prospect(body)})
    if not res.matched_count:
        raise HTTPException(404, "Prospect not found")
    return {"ok": True}


@router.get("/tickets")
async def all_tickets(p: Principal = Depends(P)):
    names = {t["id"]: t["name"] for t in await db.tenants.find({}, {"_id": 0, "id": 1, "name": 1}).to_list(1000)}
    return [with_sla({**t, "tenant_name": names.get(t["tenant_id"], "")}) for t in await db.support_tickets.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)]


@router.post("/tenants/{tid}/tickets")
async def ops_ticket(tid: str, body: TicketIn, p: Principal = Depends(P)):
    await _tenant(tid)
    return await new_ticket(tid, body, f"{p.name} (Biglyp)")


@router.patch("/tickets/{kid}")
async def update_ticket(kid: str, body: dict, p: Principal = Depends(P)):
    t = await db.support_tickets.find_one({"id": kid}, {"_id": 0})
    if not t:
        raise HTTPException(404, "Ticket not found")
    upd, push = {}, None
    if "status" in body:
        if body["status"] not in ("Open", "In Progress", "Resolved", "Closed"):
            raise HTTPException(400, "Invalid status")
        upd["status"] = body["status"]
    if "assignee" in body:
        upd["assignee"] = str(body["assignee"])[:80]
    if body.get("escalate"):
        order = list(SLA_HOURS)
        upd["escalated"] = True
        upd["priority"] = order[max(0, order.index(t["priority"]) - 1)]
    if body.get("comment"):
        push = {"comments": {"by": p.name, "text": str(body["comment"])[:1000], "at": now_iso()}}
    await db.support_tickets.update_one({"id": kid}, {"$set": upd, **({"$push": push} if push else {})})
    return {"ok": True}

