import os
import re
import uuid
import asyncio
import logging
import httpx
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

import bcrypt
import jwt
from fastapi import Request, HTTPException, Depends
from motor.motor_asyncio import AsyncIOMotorClient

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]
logger = logging.getLogger("biglyp")
JWT_ALG = "HS256"
STATUS_PENDING = "Sending"


def now():
    return datetime.now(timezone.utc)


def now_iso():
    return now().isoformat()


def today_str():
    return date.today().isoformat()


def new_id(prefix=""):
    return f"{prefix}{uuid.uuid4().hex[:12]}"


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except Exception:
        return False


def create_access_token(user_id, email, sid=None):
    payload = {"sub": user_id, "email": email, "exp": now() + timedelta(minutes=15), "type": "access"}
    if sid:
        payload["sid"] = sid
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALG)


def create_refresh_token(user_id, sid=None):
    payload = {"sub": user_id, "exp": now() + timedelta(days=7), "type": "refresh"}
    if sid:
        payload["sid"] = sid
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALG)


def decode_token(token, typ):
    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[JWT_ALG])
    except jwt.InvalidTokenError:
        return None
    return payload if payload.get("type") == typ else None


TENANT_ROLES = ["institution_admin", "campus_admin", "principal", "vice_principal", "admission_staff", "teacher", "department_head",
                "accounts_staff", "health_officer", "sports_coordinator", "librarian", "transport_coordinator", "hostel_warden",
                "hr_staff", "counsellor", "external_auditor", "parent", "student", "alumni",
                "admission_head", "admission_coordinator", "kitchen_staff"]
OFFICE_ROLES = {"institution_admin", "principal", "admission_staff", "campus_admin", "vice_principal"}
STAFF_READ = {"students:read", "timetable:view", "dashboard:staff"}
PERMS = {
    "institution_admin": {"crm:full", "adoption:full", "meals:manage", "meals:log", "config:manage", "users:manage", "admissions:manage", "students:manage", "students:read",
                          "attendance:mark", "attendance:read", "leave:approve", "exams:manage", "marks:enter",
                          "reportcards:manage", "reportcards:view", "logs:read", "ai:query", "dashboard:admin",
                          "timetable:manage", "timetable:view", "health:manage", "messages:publish", "data:export",
                          "homework:manage", "diary:manage", "circulars:manage",
                          "forms:manage", "library:manage", "transport:manage", "helpdesk:manage"},
    "principal": {"crm:full", "adoption:full", "meals:manage", "meals:log", "admissions:manage", "students:manage", "students:read", "attendance:mark", "attendance:read",
                  "leave:approve", "exams:manage", "marks:enter", "reportcards:manage", "reportcards:view",
                  "logs:read", "ai:query", "dashboard:admin", "timetable:manage", "timetable:view", "health:manage", "messages:publish",
                  "homework:manage", "diary:manage", "circulars:manage",
                  "forms:manage", "library:manage", "transport:manage", "helpdesk:manage"},
    "health_officer": {"students:read", "health:manage", "timetable:view", "attendance:read"},
    "admission_staff": {"crm:leads", "admissions:manage", "students:read", "dashboard:admin", "timetable:view"},
    "teacher": {"adoption:section", "meals:log", "students:read", "attendance:mark", "attendance:read", "leave:approve", "marks:enter",
                "reportcards:view", "reportcards:remark", "dashboard:teacher", "timetable:view",
                "homework:manage", "diary:manage", "circulars:manage"},
    "parent": {"students:read", "attendance:read", "leave:apply", "reportcards:view", "dashboard:parent", "timetable:view"},
    "student": {"students:read", "attendance:read", "reportcards:view", "dashboard:student", "timetable:view"},
    "campus_admin": {"admissions:manage", "students:manage", "students:read", "attendance:mark", "attendance:read", "leave:approve",
                     "reportcards:view", "logs:read", "dashboard:admin", "timetable:view", "messages:publish",
                     "homework:manage", "diary:manage", "circulars:manage", "forms:manage", "helpdesk:manage"},
    "vice_principal": {"students:read", "attendance:read", "leave:approve", "exams:manage", "marks:enter", "reportcards:manage",
                       "reportcards:view", "dashboard:admin", "timetable:manage", "timetable:view",
                       "homework:manage", "diary:manage", "circulars:manage", "forms:manage"},
    "department_head": {"students:read", "attendance:read", "marks:enter", "reportcards:view", "timetable:view", "dashboard:staff"},
    "accounts_staff": STAFF_READ | {"crm:fees"},
    "admission_head": {"crm:full", "adoption:full", "admissions:manage", "students:read", "dashboard:admin", "timetable:view"},
    "admission_coordinator": {"crm:docs", "adoption:docs", "students:read", "timetable:view", "dashboard:staff"},
    "kitchen_staff": {"meals:kitchen", "meals:log", "students:read", "dashboard:staff"},
    "sports_coordinator": STAFF_READ | {"activities:manage"},
    "librarian": STAFF_READ | {"library:manage"},
    "transport_coordinator": STAFF_READ | {"transport:manage"},
    "hostel_warden": STAFF_READ | {"attendance:read"},
    "hr_staff": {"dashboard:staff", "timetable:view", "staff:read"},
    "counsellor": STAFF_READ | {"counselling:manage", "crm:leads"},
    "external_auditor": {"logs:read", "dashboard:staff"},
    "alumni": {"students:read", "reportcards:view", "dashboard:alumni"},
}
PLATFORM_PERMS = {"super_admin": {"platform:manage"}}
USER_PROJ = {"_id": 0, "password_hash": 0}


class Principal:
    def __init__(self, u):
        self.user_id = u["user_id"]
        self.email = u["email"]
        self.name = u.get("name", "")
        self.tenant_id = u.get("tenant_id")
        self.roles = set(u.get("roles") or [])
        self.platform_role = u.get("platform_role")
        self.raw = u

    def can(self, action):
        if action.startswith("platform:"):
            return action in PLATFORM_PERMS.get(self.platform_role, set())
        if not self.tenant_id:
            return False
        return any(action in PERMS.get(r, set()) for r in self.roles)

    def has(self, *roles):
        return bool(self.roles & set(roles))

    @property
    def is_office(self):
        return bool(self.roles & OFFICE_ROLES)


async def _user_from_request(request: Request):
    token = request.cookies.get("session_token")
    if token:
        s = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
        if s:
            exp = s["expires_at"]
            if isinstance(exp, str):
                exp = datetime.fromisoformat(exp)
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp > now():
                return s["user_id"]
    token = request.cookies.get("access_token")
    if not token:
        h = request.headers.get("Authorization", "")
        if h.startswith("Bearer "):
            token = h[7:]
            p = decode_token(token, "access")
            if p:
                return p["sub"]
            s = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
            if s:
                exp = s["expires_at"]
                if isinstance(exp, str):
                    exp = datetime.fromisoformat(exp)
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp > now():
                    return s["user_id"]
            return None
    if token:
        p = decode_token(token, "access")
        if p:
            return p["sub"]
    return None


async def _session_active(request: Request) -> bool:
    """True unless the presented access token belongs to a revoked login session."""
    token = request.cookies.get("access_token")
    if not token:
        h = request.headers.get("Authorization", "")
        if h.startswith("Bearer "):
            token = h[7:]
    if not token:
        return True  # Google session_token path
    p = decode_token(token, "access")
    if not p or not p.get("sid"):
        return True  # legacy tokens without a session id
    s = await db.login_sessions.find_one({"id": p["sid"]}, {"_id": 0, "revoked": 1})
    return bool(s) and not s.get("revoked")


async def current_principal(request: Request) -> Principal:
    uid = await _user_from_request(request)
    if not uid:
        raise HTTPException(401, "Not authenticated")
    if not await _session_active(request):
        raise HTTPException(401, "This session was signed out")
    u = await db.users.find_one({"user_id": uid}, USER_PROJ)
    if not u or u.get("active") is False:
        raise HTTPException(401, "Account not active")
    return Principal(u)


def require(action):
    async def dep(p: Principal = Depends(current_principal)):
        if not p.can(action):
            raise HTTPException(403, "You do not have permission for this action")
        return p
    return dep


class Repo:
    """Tenant-scoped data access; every query is stamped with the caller's tenant."""

    def __init__(self, p: Principal):
        if not p.tenant_id:
            raise HTTPException(403, "No institution context")
        self.t = p.tenant_id
        self.p = p

    def q(self, q=None):
        return {**(q or {}), "tenant_id": self.t}

    async def find(self, coll, q=None, sort=None, limit=5000, proj=None):
        cur = db[coll].find(self.q(q), {"_id": 0, **(proj or {})})
        if sort:
            cur = cur.sort(sort)
        return await cur.to_list(limit)

    async def find_one(self, coll, q):
        return await db[coll].find_one(self.q(q), {"_id": 0})

    async def get(self, coll, id_, extra=None):
        doc = await self.find_one(coll, {"id": id_, **(extra or {})})
        if not doc:
            raise HTTPException(404, "Not found")
        return doc

    async def insert(self, coll, doc):
        doc = {"id": new_id(), "created_at": now_iso(), **doc, "tenant_id": self.t}
        await db[coll].insert_one(dict(doc))
        doc.pop("_id", None)
        return doc

    async def update(self, coll, q, set_=None, push=None, unset=None, upsert=False):
        upd = {}
        if set_:
            upd["$set"] = set_
        if push:
            upd["$push"] = push
        if unset:
            upd["$unset"] = unset
        if upsert:
            upd.setdefault("$setOnInsert", {})["tenant_id"] = self.t
            upd["$setOnInsert"].setdefault("id", new_id())
        return await db[coll].update_one(self.q(q), upd, upsert=upsert)

    async def update_many(self, coll, q, set_):
        return await db[coll].update_many(self.q(q), {"$set": set_})

    async def delete(self, coll, q):
        return await db[coll].delete_one(self.q(q))

    async def count(self, coll, q=None):
        return await db[coll].count_documents(self.q(q))

    async def aggregate(self, coll, pipeline):
        return await db[coll].aggregate([{"$match": {"tenant_id": self.t}}, *pipeline]).to_list(10000)


def get_repo(p: Principal = Depends(current_principal)):
    return Repo(p)


async def teacher_section_ids(r: Repo, p: Principal):
    ids = {s["id"] for s in await r.find("sections", {"class_teacher_id": p.user_id})}
    ids |= {a["section_id"] for a in await r.find("assignments", {"teacher_id": p.user_id})}
    return list(ids)


async def class_section_ids(r: Repo, p: Principal):
    return [s["id"] for s in await r.find("sections", {"class_teacher_id": p.user_id})]


async def next_seq(r: Repo, key, coll, q=None):
    cid = f"{r.t}:{key}"
    if not await db.counters.find_one({"_id": cid}):
        try:
            await db.counters.insert_one({"_id": cid, "n": await r.count(coll, q or {})})
        except Exception:
            pass
    doc = await db.counters.find_one_and_update({"_id": cid}, {"$inc": {"n": 1}}, return_document=True)
    return doc["n"]


async def campus_section_ids(r: Repo, p: Principal):
    """Section ids for a campus-scoped admin, or None when the user is not campus-limited."""
    if not p.has("campus_admin") or p.has("institution_admin", "principal"):
        return None
    secs = await r.find("sections", {"campus_id": {"$in": p.raw.get("campus_ids") or []}}, proj={"id": 1})
    return [s["id"] for s in secs]


async def student_scope(r: Repo, p: Principal):
    camp = await campus_section_ids(r, p)
    if camp is not None:
        return {"current.section_id": {"$in": camp}}
    if p.is_office or p.has("health_officer", "counsellor", "sports_coordinator", "librarian", "transport_coordinator",
                             "hostel_warden", "accounts_staff", "department_head"):
        return {}
    ors = []
    if p.has("teacher"):
        ors.append({"current.section_id": {"$in": await teacher_section_ids(r, p)}})
    if p.has("parent"):
        ors.append({"parent_user_ids": p.user_id})
    if p.has("student", "alumni"):
        ors.append({"user_id": p.user_id})
    return {"$or": ors} if ors else {"id": "__none__"}


async def visible_student(r: Repo, p: Principal, sid):
    scope = await student_scope(r, p)
    s = await r.find_one("students", {"$and": [{"id": sid}, scope]})
    if not s:
        raise HTTPException(404, "Student not found")
    return s


async def can_manage_section(r: Repo, p: Principal, section_id):
    """Attendance, leave and remarks: admins/principal or the section's class teacher."""
    if p.has("institution_admin", "principal"):
        return True
    camp = await campus_section_ids(r, p)
    if camp is not None and section_id in camp:
        return True
    return section_id in await class_section_ids(r, p)


async def audit(p: Principal, action, entity, entity_id="", detail=""):
    await db.audit_logs.insert_one({
        "id": new_id(), "tenant_id": p.tenant_id, "user_id": p.user_id, "user_name": p.name,
        "action": action, "entity": entity, "entity_id": entity_id, "detail": detail, "at": now_iso()})


def sms_configured():
    return bool(os.environ.get("TWILIO_ACCOUNT_SID") and os.environ.get("TWILIO_AUTH_TOKEN") and os.environ.get("TWILIO_FROM"))


async def send_sms(doc):
    """Send one logged SMS via Twilio REST and record the outcome on the notification."""
    to = re.sub(r"[^\d+]", "", doc.get("to") or "")
    if not to.startswith("+") or len(to) < 10:
        await db.notifications.update_one({"id": doc["id"]}, {"$set": {"status": "Failed", "error": "Invalid phone number (needs +country code)"}})
        return
    sid, token, sender = os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"], os.environ["TWILIO_FROM"]
    data = {"To": to, "Body": doc["message"]}
    data["MessagingServiceSid" if sender.startswith("MG") else "From"] = sender
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", data=data, auth=(sid, token))
        body = r.json()
        if r.status_code in (200, 201):
            upd = {"status": "Sent", "provider_id": body.get("sid"), "provider_status": body.get("status"), "sent_at": now_iso()}
        else:
            upd = {"status": "Failed", "error": str(body.get("message", r.text))[:300]}
    except Exception as e:
        upd = {"status": "Failed", "error": str(e)[:300]}
    await db.notifications.update_one({"id": doc["id"]}, {"$set": upd})


def format_no(fmt, code, seq, default="{CODE}/{YYYY}/{SEQ:4}"):
    y = date.today().year
    out = (fmt or default).replace("{CODE}", code or "").replace("{YYYY}", str(y)).replace("{YY}", str(y)[2:])
    return re.sub(r"\{SEQ(?::(\d))?\}", lambda m: str(seq).zfill(int(m.group(1) or 1)), out)


def render(body, vars_):
    return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: str(vars_.get(m.group(1), "")), body)


async def notify(tenant_id, event, message, student=None, channels=("sms", "in_app"), to=None):
    tenant = await db.tenants.find_one({"id": tenant_id}, {"_id": 0, "code": 1, "name": 1})
    code = (tenant or {}).get("code", "BIGLYP")
    msg = message.replace("[SCHOOL_CODE]", code)
    lang = (student or {}).get("preferred_language") or "en"
    tpl = await db.comm_templates.find_one({"tenant_id": tenant_id, "event": event, "language": lang, "enabled": True}, {"_id": 0}) \
        or await db.comm_templates.find_one({"tenant_id": tenant_id, "event": event, "language": "en", "enabled": True}, {"_id": 0})
    if tpl:
        s = student or {}
        msg = render(tpl["body"], {"student_name": s.get("name", ""), "parent_name": s.get("parent_name", ""), "admission_no": s.get("admission_no", ""),
                                   "school_code": code, "institution": (tenant or {}).get("name", ""), "date": date.today().isoformat(), "message": msg})
    opted = set((student or {}).get("comm_opt_out") or [])
    docs = []
    for ch in channels:
        recipient = to
        if student and not recipient:
            recipient = {"sms": student.get("parent_mobile"), "email": student.get("parent_email")}.get(ch) or student.get("parent_name")
        status = "Opted out" if ch in opted else (STATUS_PENDING if ch == "sms" and sms_configured() else ("Delivered" if ch == "in_app" else "Logged (not sent)"))
        docs.append({"id": new_id(), "tenant_id": tenant_id, "channel": ch, "event": event, "to": recipient or "",
                     "student_id": (student or {}).get("id"), "student_name": (student or {}).get("name"),
                     "message": msg, "status": status, "created_at": now_iso()})
    if docs:
        await db.notifications.insert_many([dict(d) for d in docs])
        for d in docs:
            if d["status"] == STATUS_PENDING:
                asyncio.create_task(send_sms(d))


CBSE_SCALE = [(91, "A1", 10), (81, "A2", 9), (71, "B1", 8), (61, "B2", 7), (51, "C1", 6), (41, "C2", 5), (33, "D", 4), (0, "E", 0)]
ICSE_SCALE = [(90, "1", 9, "Excellent"), (80, "2", 8, "Very Good"), (70, "3", 7, "Good"), (60, "4", 6, "Credit"),
              (50, "5", 5, "Credit"), (40, "6", 4, "Pass"), (35, "7", 3, "Pass"), (0, "9", 0, "Fail")]
STATE_SCALE = [(75, "Distinction", 10, "Distinction"), (60, "First Class", 8, "First Class"),
               (45, "Second Class", 6, "Second Class"), (35, "Pass", 4, "Pass"), (0, "Fail", 0, "Fail")]
IB_SCALE = [(85, "7", 7, "Excellent"), (72, "6", 6, "Very good"), (60, "5", 5, "Good"), (50, "4", 4, "Satisfactory"),
            (40, "3", 3, "Mediocre"), (28, "2", 2, "Poor"), (0, "1", 1, "Very poor")]
BOARDS = ["CBSE", "ICSE", "IB", "State Board", "IGCSE", "UGC", "None"]
UGC_SCALE = [(90, "O", 10, "Outstanding"), (80, "A+", 9, "Excellent"), (70, "A", 8, "Very Good"), (60, "B+", 7, "Good"),
             (50, "B", 6, "Above Average"), (45, "C", 5, "Average"), (40, "P", 4, "Pass"), (0, "F", 0, "Fail")]
PASS_MARK = {"CBSE": 33, "ICSE": 35, "IB": 40, "State Board": 35, "IGCSE": 40, "UGC": 40}


def cbse_grade(pct):
    for lo, g, gp in CBSE_SCALE:
        if pct >= lo:
            return g, gp
    return "E", 0


def grade_for(board, pct):
    """Board-aware grading. Returns (grade_label, grade_point, band)."""
    b = board or "CBSE"
    if b == "IB":
        for lo, g, gp, band in IB_SCALE:
            if pct >= lo:
                return g, gp, f"Band {g} ({band})"
        return "1", 1, "Band 1 (Very poor)"
    if b == "UGC":
        for lo, g, gp, band in UGC_SCALE:
            if pct >= lo:
                return g, gp, band
        return "F", 0, "Fail"
    if b == "ICSE":
        for lo, g, gp, band in ICSE_SCALE:
            if pct >= lo:
                return g, gp, band
        return "9", 0, "Fail"
    if b == "State Board":
        for lo, g, gp, band in STATE_SCALE:
            if pct >= lo:
                return g, gp, band
        return "Fail", 0, "Fail"
    g, gp = cbse_grade(pct)
    return g, gp, ""


def pass_mark(board):
    return PASS_MARK.get(board or "CBSE", 33)


def clean(body: dict, allowed):
    return {k: v for k, v in body.items() if k in allowed}
