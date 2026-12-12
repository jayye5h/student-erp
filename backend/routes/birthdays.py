import os
import hmac
import asyncio
import logging
from html import escape
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Request
from core import current_principal, Principal, Repo, require, db, new_id, now_iso
from mailer import send_email, EMAIL_FROM_NAME

router = APIRouter(prefix="/birthdays", tags=["birthdays"])
cron = APIRouter(prefix="/cron", tags=["cron"])
log = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")
WINDOW = 30


def ist_today():
    return datetime.now(IST).date()


def next_birthday(dob: str, today: date):
    try:
        d = date.fromisoformat(dob)
    except (ValueError, TypeError):
        return None
    for y in (today.year, today.year + 1):
        try:
            b = date(y, d.month, d.day)
        except ValueError:
            b = date(y, 2, 28)
        if b >= today:
            return b
    return None


async def _linked(r, p):
    return await r.find("students", {"status": "Active", "$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]})


@router.get("/class")
async def class_birthdays(p: Principal = Depends(current_principal)):
    if not p.has("parent", "student"):
        raise HTTPException(403, "Only parents and students can view class birthdays")
    r = Repo(p)
    mine = await _linked(r, p)
    today = ist_today()
    sections = {s["current"]["section_id"] for s in mine if (s.get("current") or {}).get("section_id")}
    mates = await r.find("students", {"status": "Active", "current.section_id": {"$in": list(sections)}}, proj={"id": 1, "name": 1, "dob": 1, "current": 1})
    mine_ids = {s["id"] for s in mine}
    out = []
    for s in mates:
        b = next_birthday(s.get("dob"), today)
        if b and (b - today).days <= WINDOW:
            out.append({"id": s["id"], "name": s["name"], "section_id": s["current"]["section_id"], "day": b.strftime("%d %b"),
                        "date": b.isoformat(), "days_until": (b - today).days, "is_mine": s["id"] in mine_ids})
    out.sort(key=lambda x: (x["days_until"], x["name"]))
    celebrate = [{"id": s["id"], "name": s["name"]} for s in mine if next_birthday(s.get("dob"), today) == today]
    return {"today": today.isoformat(), "window_days": WINDOW, "upcoming": out, "celebrate": celebrate}


def _html(student, school, cls):
    first = escape(student["name"].split()[0])
    return (f'<table role="presentation" width="100%" style="background:#f5f7ff"><tr><td style="padding:28px;font-family:Arial,sans-serif;color:#1e1b4b">'
            f'<h1 style="margin:0 0 12px;font-size:26px;color:#4338ca">Happy Birthday, {first}!</h1>'
            f'<p style="font-size:15px;line-height:1.6">Everyone at <strong>{escape(school)}</strong> wishes you a wonderful birthday. '
            f'Your teachers and classmates in {escape(cls)} are proud of all you do.</p>'
            f'<p style="font-size:15px;line-height:1.6">May this year bring you good health, new friendships and many reasons to smile.</p>'
            f'<p style="font-size:15px">Warm wishes,<br>{escape(school)}</p>'
            f'<p style="font-size:12px;color:#888;margin-top:24px">Sent by {escape(EMAIL_FROM_NAME)} on behalf of {escape(school)}. '
            f'We never ask for passwords or payment details by email.</p></td></tr></table>')


async def _recipient(s):
    to = s.get("email")
    if not to and s.get("user_id"):
        u = await db.users.find_one({"user_id": s["user_id"]}, {"_id": 0, "email": 1})
        to = (u or {}).get("email")
    to = to or s.get("parent_email")
    if not to or to.lower().endswith(("@example.com", ".demo", ".example")):
        return None
    return to


async def run_birthdays(tenant_id=None):
    today = ist_today()
    q = {"status": "Active", "dob": {"$regex": f"-{today.month:02d}-{today.day:02d}$"}}
    if today.month == 2 and today.day == 28 and not _leap(today.year):
        q["dob"] = {"$regex": "-02-(28|29)$"}
    if tenant_id:
        q["tenant_id"] = tenant_id
    sent = 0
    for s in await db.students.find(q, {"_id": 0}).to_list(5000):
        key = {"tenant_id": s["tenant_id"], "student_id": s["id"], "year": today.year}
        if await db.birthday_emails.find_one(key):
            continue
        to = await _recipient(s)
        t = await db.tenants.find_one({"id": s["tenant_id"]}, {"_id": 0, "name": 1})
        sec = await db.sections.find_one({"id": (s.get("current") or {}).get("section_id")}, {"_id": 0, "name": 1, "grade_id": 1})
        g = await db.grades.find_one({"id": sec["grade_id"]}, {"_id": 0, "name": 1}) if sec else None
        cls = f"{g['name']}-{sec['name']}" if g else "your class"
        status, detail = ("skipped", "no email on record")
        if to:
            status, detail = await send_email(to=to, subject=f"Happy Birthday, {s['name'].split()[0]}!", html=_html(s, t["name"] if t else "your school", cls))
        await db.birthday_emails.insert_one({"id": new_id(), **key, "to": to, "status": status, "detail": detail, "at": now_iso()})
        sent += status == "sent"
    return sent


def _leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


@router.post("/send-today")
async def send_today(p: Principal = Depends(require("config:manage"))):
    n = await run_birthdays(p.tenant_id)
    return {"sent": n}


@router.get("/emails")
async def email_log(p: Principal = Depends(require("config:manage"))):
    return await db.birthday_emails.find({"tenant_id": p.tenant_id}, {"_id": 0}).sort("at", -1).to_list(100)


@cron.post("/birthdays")
async def cron_birthdays(request: Request):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    auth = request.headers.get("authorization", "")
    secret = os.environ.get("WEBHOOK_CRON_SECRET")
    if not secret:
        raise HTTPException(503, "Cron webhook secret is not configured")
    if not auth.startswith("Bearer ") or not hmac.compare_digest(auth[7:], secret):
        raise HTTPException(401, "Unauthorized")
    try:
        env = await request.json()
    except ValueError:
        raise HTTPException(400, "Invalid body")
    run_id = request.headers.get("x-webhook-id") or (env or {}).get("run_id") or new_id()
    if await db.cron_runs.find_one({"run_id": run_id}):
        return {"ok": True, "duplicate": True}
    await db.cron_runs.insert_one({"run_id": run_id, "job": "birthdays", "at": now_iso()})
    asyncio.create_task(run_birthdays())
    return {"ok": True}
