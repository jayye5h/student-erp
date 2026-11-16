from datetime import date, timedelta
from routes.timetable import get_structure, DAY_KEYS
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, List
from core import (require, current_principal, Principal, Repo, audit, new_id, now_iso, today_str, hash_password,
                  teacher_section_ids, TENANT_ROLES, db)
from routes.attendance import attendance_stats
import ai
import json

router = APIRouter(tags=["dashboard"])


class UserIn(BaseModel):
    name: str
    email: str
    roles: List[str]
    password: Optional[str] = None
    student_ids: List[str] = []
    campus_ids: List[str] = []


class AIQuery(BaseModel):
    question: str


async def _att_today(r, f=None):
    rows = await r.aggregate("attendance", [{"$match": {"date": today_str(), **(f or {})}}, {"$group": {"_id": "$status", "n": {"$sum": 1}}}])
    return {x["_id"]: x["n"] for x in rows}


async def _trend(r, f=None, days=21):
    start = (date.today() - timedelta(days=days)).isoformat()
    rows = await r.aggregate("attendance", [{"$match": {"date": {"$gte": start}, **(f or {})}},
                                            {"$group": {"_id": {"d": "$date", "s": "$status"}, "n": {"$sum": 1}}}])
    out = {}
    for x in rows:
        d = out.setdefault(x["_id"]["d"], {"date": x["_id"]["d"], "Present": 0, "Absent": 0, "Late": 0, "Leave": 0})
        d[x["_id"]["s"]] = d.get(x["_id"]["s"], 0) + x["n"]
    res = sorted(out.values(), key=lambda d: d["date"])
    for d in res:
        tot = d["Present"] + d["Absent"] + d["Late"]
        d["rate"] = round(100 * (d["Present"] + d["Late"]) / tot, 1) if tot else None
    return res


@router.get("/dashboard/admin")
async def admin_dash(p: Principal = Depends(require("dashboard:admin"))):
    r = Repo(p)
    from core import campus_section_ids
    camp = await campus_section_ids(r, p)
    sq = {"current.section_id": {"$in": camp}} if camp is not None else {}
    stages = {x["_id"]: x["n"] for x in await r.aggregate("leads", [{"$group": {"_id": "$stage", "n": {"$sum": 1}}}])}
    grades = await r.aggregate("report_cards", [{"$group": {"_id": "$overall.grade", "n": {"$sum": 1}}}])
    return {"students": await r.count("students", {"status": "Active", **sq}), "staff": await r.count("users", {"roles": {"$in": ["teacher", "principal", "institution_admin", "admission_staff"]}}),
            "parents": await r.count("users", {"roles": "parent"}), "sections": await r.count("sections", {"id": {"$in": camp}} if camp is not None else {}),
            "attendance_today": await _att_today(r), "trend": await _trend(r), "funnel": stages,
            "pending_leaves": await r.count("leaves", {"status": "Pending"}), "grade_distribution": sorted([{"grade": g["_id"], "n": g["n"]} for g in grades if g["_id"]], key=lambda x: x["grade"]),
            "published_cards": await r.count("report_cards", {"status": "Published"}), "draft_cards": await r.count("report_cards", {"status": "Draft"})}


@router.get("/dashboard/teacher")
async def teacher_dash(p: Principal = Depends(require("dashboard:teacher"))):
    r = Repo(p)
    sec_ids = await teacher_section_ids(r, p)
    grades = {g["id"]: g["name"] for g in await r.find("grades")}
    subjects = {s["id"]: s["name"] for s in await r.find("subjects")}
    sections = []
    for s in await r.find("sections", {"id": {"$in": sec_ids}}):
        sections.append({"id": s["id"], "name": f"{grades.get(s['grade_id'], '')}-{s['name']}", "is_class_teacher": s.get("class_teacher_id") == p.user_id,
                         "students": await r.count("students", {"current.section_id": s["id"], "status": "Active"}),
                         "marked_today": await r.count("attendance", {"section_id": s["id"], "date": today_str()}) > 0})
    secname = {s["id"]: s["name"] for s in sections}
    assignments = [{"section_id": a["section_id"], "section": secname.get(a["section_id"], ""), "subject_id": a["subject_id"], "subject": subjects.get(a["subject_id"], "")}
                   for a in await r.find("assignments", {"teacher_id": p.user_id})]
    return {"sections": sections, "assignments": assignments, "pending_leaves": await r.count("leaves", {"section_id": {"$in": sec_ids}, "status": "Pending"}),
            "attendance_today": await _att_today(r, {"section_id": {"$in": sec_ids}}), "trend": await _trend(r, {"section_id": {"$in": sec_ids}}, 14)}


@router.get("/dashboard/family")
async def family_dash(p: Principal = Depends(current_principal)):
    if not (p.has("parent") or p.has("student")):
        raise HTTPException(403, "Not allowed")
    r = Repo(p)
    kids = await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]})
    grades = {g["id"]: g["name"] for g in await r.find("grades")}
    sec_docs = {s["id"]: s for s in await r.find("sections")}
    sections = {k: v["name"] for k, v in sec_docs.items()}
    subj = {s["id"]: s["name"] for s in await r.find("subjects")}
    tnames = {u["user_id"]: u["name"] for u in await r.find("users", {"roles": "teacher"}, proj={"user_id": 1, "name": 1})}
    st = await get_structure(p.tenant_id)
    dk = DAY_KEYS[date.today().weekday()]
    out = []
    for s in kids:
        if not (s.get("current") or {}).get("section_id"):
            continue  # coaching-only learners have batches, not sections
        ay = s["current"]["academic_year_id"]
        sec_id = s["current"]["section_id"]
        slots = {x["period_id"]: x for x in await r.find("timetable_slots", {"section_id": sec_id, "day": dk})}
        subs = {x["period_id"]: x for x in await r.find("substitutions", {"section_id": sec_id, "date": today_str()})}
        periods = []
        if dk in st["days"]:
            for pr in st["periods"]:
                sl = slots.get(pr["id"], {})
                sb = subs.get(pr["id"])
                periods.append({**pr, "subject": subj.get(sl.get("subject_id")) or sl.get("label") or "", "teacher": tnames.get(sl.get("teacher_id"), ""),
                                "room": sl.get("room", ""), "substitute": tnames.get(sb["substitute_teacher_id"]) if sb else None})
        months = {}
        for a in await r.find("attendance", {"student_id": s["id"], "academic_year_id": ay}, proj={"date": 1, "status": 1}):
            m = months.setdefault(a["date"][:7], {"month": a["date"][:7]})
            m[a["status"]] = m.get(a["status"], 0) + 1
        latest = await r.find("report_cards", {"student_id": s["id"], "status": "Published"}, sort=[("published_at", -1)], limit=1)
        sec = sec_docs.get(sec_id, {})
        today = await r.find_one("attendance", {"student_id": s["id"], "date": today_str()})
        recent = await r.find("attendance", {"student_id": s["id"]}, sort=[("date", -1)], limit=14, proj={"date": 1, "status": 1})
        exams = await r.find("exams", {"grade_id": s["current"]["grade_id"], "academic_year_id": ay}, sort=[("start_date", 1)])
        cards = await r.find("report_cards", {"student_id": s["id"], "status": "Published"}, proj={"id": 1, "academic_year": 1, "overall": 1, "rank": 1})
        out.append({"id": s["id"], "name": s["name"], "admission_no": s["admission_no"], "section_id": s["current"]["section_id"], "class": f"{grades.get(s['current']['grade_id'], '')}-{sections.get(s['current']['section_id'], '')}",
                    "roll_no": s["current"]["roll_no"], "today": today["status"] if today else None, "recent": recent[::-1],
                    "attendance": await attendance_stats(r, s["id"], ay), "exams": exams, "report_cards": cards,
                    "leaves": await r.find("leaves", {"student_id": s["id"]}, sort=[("created_at", -1)], limit=10),
                    "onboarding": s.get("onboarding", []), "today_periods": periods, "day": dk,
                    "months": sorted(months.values(), key=lambda x: x["month"]),
                    "subject_performance": [{"subject": x["subject"], "percentage": x["percentage"], "grade": x["grade"]} for x in (latest[0]["subjects"] if latest else [])],
                    "latest_card": {k: latest[0].get(k) for k in ("id", "academic_year", "overall", "rank", "class_size", "ai_remark", "teacher_remark")} if latest else None,
                    "profile": {"dob": s.get("dob"), "blood_group": s.get("blood_group"), "house": s.get("house"), "parent_name": s.get("parent_name"),
                                "parent_mobile": s.get("parent_mobile"), "admission_date": s.get("admission_date"),
                                "class_teacher": tnames.get(sec.get("class_teacher_id"), ""), "academic_year": s["current"].get("academic_year")}})
    notes = []
    for k in kids:
        notes += await r.find("notifications", {"student_id": k["id"], "channel": "in_app"}, sort=[("created_at", -1)], limit=20)
    return {"children": out, "notifications": notes}


@router.get("/users")
async def list_users(p: Principal = Depends(require("users:manage"))):
    r = Repo(p)
    users = await r.find("users", {}, sort=[("name", 1)], proj={"user_id": 1, "name": 1, "email": 1, "roles": 1, "active": 1, "last_login": 1, "picture": 1, "campus_ids": 1, "staff_id": 1})
    return users


async def _campuses(r, ids):
    ids = list(ids or [])
    if ids and await r.count("campuses", {"id": {"$in": ids}}) != len(set(ids)):
        raise HTTPException(400, "Unknown campus")
    return ids


async def _link_students(r, uid, roles, student_ids):
    if "parent" in roles:
        for sid in student_ids:
            await r.get("students", sid)
            await db.students.update_one({"id": sid, "tenant_id": r.t}, {"$addToSet": {"parent_user_ids": uid}})
    if "student" in roles and student_ids:
        await r.get("students", student_ids[0])
        await db.students.update_one({"id": student_ids[0], "tenant_id": r.t}, {"$set": {"user_id": uid}})


@router.post("/users")
async def create_user(body: UserIn, p: Principal = Depends(require("users:manage"))):
    r = Repo(p)
    if not body.roles or any(x not in TENANT_ROLES for x in body.roles):
        raise HTTPException(400, "Invalid roles")
    email = body.email.strip().lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(409, "A user with this email already exists")
    uid = new_id("user_")
    doc = {"user_id": uid, "email": email, "name": body.name, "tenant_id": p.tenant_id, "roles": body.roles, "active": True, "created_at": now_iso(),
           "campus_ids": await _campuses(r, body.campus_ids)}
    if set(body.roles) - {"parent", "student", "alumni"}:
        from routes.institution import next_number
        doc["staff_id"] = await next_number(r, await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0}), "staff_id", "users")
    if body.password:
        if len(body.password) < 8:
            raise HTTPException(400, "Password must be at least 8 characters")
        doc["password_hash"] = hash_password(body.password)
    await db.users.insert_one(doc)
    await _link_students(r, uid, body.roles, body.student_ids)
    await audit(p, "user.create", "user", uid, f"{email} {body.roles}")
    return {"user_id": uid, "email": email, "name": body.name, "roles": body.roles, "active": True}


@router.patch("/users/{uid}")
async def update_user(uid: str, body: dict, p: Principal = Depends(require("users:manage"))):
    r = Repo(p)
    u = await r.find_one("users", {"user_id": uid})
    if not u:
        raise HTTPException(404, "User not found")
    upd = {}
    if "roles" in body:
        if not body["roles"] or any(x not in TENANT_ROLES for x in body["roles"]):
            raise HTTPException(400, "Invalid roles")
        if uid == p.user_id and "institution_admin" not in body["roles"]:
            raise HTTPException(400, "You cannot remove your own admin role")
        upd["roles"] = body["roles"]
    if "active" in body:
        if uid == p.user_id:
            raise HTTPException(400, "You cannot deactivate yourself")
        upd["active"] = bool(body["active"])
    if body.get("name"):
        upd["name"] = body["name"]
    if "campus_ids" in body:
        upd["campus_ids"] = await _campuses(r, body["campus_ids"])
    if body.get("password"):
        if len(body["password"]) < 8:
            raise HTTPException(400, "Password must be at least 8 characters")
        upd["password_hash"] = hash_password(body["password"])
    if upd:
        await db.users.update_one({"user_id": uid, "tenant_id": p.tenant_id}, {"$set": upd})
    if body.get("student_ids"):
        await _link_students(r, uid, upd.get("roles", u["roles"]), body["student_ids"])
    await audit(p, "user.update", "user", uid, ", ".join(k for k in upd if k != "password_hash") + (" password" if "password_hash" in upd else ""))
    return {"ok": True}


@router.get("/logs/notifications")
async def notif_logs(channel: Optional[str] = None, p: Principal = Depends(require("logs:read"))):
    return await Repo(p).find("notifications", {"channel": channel} if channel else {}, sort=[("created_at", -1)], limit=500)


@router.get("/logs/audit")
async def audit_logs(entity: Optional[str] = None, p: Principal = Depends(require("logs:read"))):
    return await Repo(p).find("audit_logs", {"entity": entity} if entity else {}, sort=[("at", -1)], limit=500)


async def _context(r):
    grades = {g["id"]: g["name"] for g in await r.find("grades")}
    sections = {s["id"]: f"{grades.get(s['grade_id'], '')}-{s['name']}" for s in await r.find("sections")}
    subjects = {s["id"]: s["name"] for s in await r.find("subjects")}
    ay = await r.find_one("academic_years", {"is_current": True})
    students = []
    for s in await r.find("students", {"status": "Active"}):
        st = await attendance_stats(r, s["id"], s["current"]["academic_year_id"])
        rc = await r.find_one("report_cards", {"student_id": s["id"], "academic_year_id": s["current"]["academic_year_id"]})
        students.append({"name": s["name"], "class": sections.get(s["current"]["section_id"], ""), "gender": s.get("gender"),
                         "attendance_pct": st["percentage"], "absent_days": st["counts"].get("Absent", 0),
                         "overall_pct": (rc or {}).get("overall", {}).get("percentage"),
                         "subjects": {x["subject"]: x["percentage"] for x in (rc or {}).get("subjects", [])}})
    exams = await r.find("exams", proj={"id": 1, "name": 1, "grade_id": 1, "max_marks": 1})
    marks = await r.aggregate("marks", [{"$group": {"_id": {"e": "$exam_id", "s": "$subject_id", "sec": "$section_id"}, "avg": {"$avg": "$marks"}, "n": {"$sum": 1}}}])
    exm = {e["id"]: e for e in exams}
    mark_summary = [{"exam": exm.get(m["_id"]["e"], {}).get("name"), "subject": subjects.get(m["_id"]["s"]), "class": sections.get(m["_id"]["sec"]),
                     "avg": round(m["avg"] or 0, 1), "max": exm.get(m["_id"]["e"], {}).get("max_marks"), "entries": m["n"]} for m in marks]
    leads = await r.aggregate("leads", [{"$group": {"_id": {"stage": "$stage", "source": "$source"}, "n": {"$sum": 1}}}])
    leaves = await r.aggregate("leaves", [{"$group": {"_id": "$status", "n": {"$sum": 1}}}])
    return {"today": today_str(), "academic_year": (ay or {}).get("name"), "students": students, "marks_summary": mark_summary,
            "admission_leads": [{**x["_id"], "count": x["n"]} for x in leads], "leaves": {x["_id"]: x["n"] for x in leaves}}


@router.post("/ai/query")
async def ai_query(body: AIQuery, p: Principal = Depends(require("ai:query"))):
    r = Repo(p)
    ctx = await _context(r)
    await audit(p, "ai.query", "ai", "", body.question[:200])
    system = ("You are BiglypEnroll's institutional data analyst. Answer the staff member's question using ONLY the JSON data provided. "
              "Be precise with numbers, list names when asked, and say clearly if the data does not contain the answer. "
              "Use short paragraphs or compact markdown bullet lists. Never invent students or figures.")
    prompt = f"DATA:\n{json.dumps(ctx, default=str)}\n\nQUESTION: {body.question}"

    async def gen():
        try:
            async for chunk in ai.stream(system, prompt):
                yield f"data: {json.dumps({'t': chunk})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)[:200]})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
