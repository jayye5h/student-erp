"""Meals Tracker (Part C): slots, weekly menus with allergen tags, daily per-student logging, dietary profiles,
parent view (menu, log, summary, opt-outs, notes), dashboard and reports."""
from datetime import date, timedelta
from typing import List, Optional, Dict
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core import current_principal, Principal, Repo, audit, notify, now_iso, today_str, db, visible_student

router = APIRouter(tags=["meals"])
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
STATUSES = ["Eaten-full", "Eaten-partial", "Skipped", "Absent", "Opted out"]
PREFS = ["Veg", "Non-veg", "Egg", "Vegan", "Jain"]


def _can(p, *perms):
    return p.can("meals:manage") or any(p.can(x) for x in perms)


def need(*perms):
    async def dep(p: Principal = Depends(current_principal)):
        if not _can(p, *perms):
            raise HTTPException(403, "Not allowed for your role")
        return p
    return dep


async def msettings(tid):
    s = await db.meal_settings.find_one({"tenant_id": tid}, {"_id": 0})
    if s:
        return s
    grades = await db.grades.find({"tenant_id": tid}, {"_id": 0, "id": 1}).to_list(50)
    s = {"tenant_id": tid, "slots": [{"key": "breakfast", "label": "Breakfast", "time": "08:00"}, {"key": "snack", "label": "Mid-morning snack", "time": "10:30"},
                                     {"key": "lunch", "label": "Lunch", "time": "12:45"}],
         "meal_type": "hybrid", "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], "allergens": ["Nuts", "Dairy", "Gluten", "Soy", "Egg", "Shellfish"],
         "intolerances": ["Lactose", "Gluten", "Fructose"], "groups": [{"key": "all", "label": "All grades", "grade_ids": [g["id"] for g in grades]}],
         "publish_day": "Fri", "parent_optout": True, "optout_cutoff_hours": 24, "low_intake_threshold": 60, "skip_alert_days": 3, "skip_push": True, "created_at": now_iso()}
    await db.meal_settings.insert_one(dict(s))
    return s


def monday(d=None):
    d = d or date.today()
    return (d - timedelta(days=d.weekday())).isoformat()


def group_for(st, grade_id):
    return next((g for g in st["groups"] if grade_id in g.get("grade_ids", [])), st["groups"][0])["key"]


async def dietary_badges(tid, sids):
    """Dietary profile + food allergies from the health module, for red badges."""
    studs = await db.students.find({"tenant_id": tid, "id": {"$in": sids}}, {"_id": 0, "id": 1, "dietary": 1}).to_list(5000)
    al = await db.health_allergies.find({"tenant_id": tid, "student_id": {"$in": sids}, "type": "Food", "deleted": {"$ne": True}}, {"_id": 0}).to_list(5000)
    out = {s["id"]: {"preference": (s.get("dietary") or {}).get("preference", ""), "allergies": list((s.get("dietary") or {}).get("allergies") or []),
                     "intolerances": (s.get("dietary") or {}).get("intolerances") or [], "medical": (s.get("dietary") or {}).get("medical", "")} for s in studs}
    for a in al:
        o = out.setdefault(a["student_id"], {"preference": "", "allergies": [], "intolerances": [], "medical": ""})
        if a["allergen"] not in o["allergies"]:
            o["allergies"].append(a["allergen"])
    return out


class SettingsIn(BaseModel):
    slots: Optional[List[dict]] = None
    meal_type: Optional[str] = None
    days: Optional[List[str]] = None
    allergens: Optional[List[str]] = None
    intolerances: Optional[List[str]] = None
    groups: Optional[List[dict]] = None
    publish_day: Optional[str] = None
    parent_optout: Optional[bool] = None
    low_intake_threshold: Optional[int] = None
    skip_alert_days: Optional[int] = None
    skip_push: Optional[bool] = None


@router.get("/meals/settings")
async def get_settings(p: Principal = Depends(current_principal)):
    return await msettings(p.tenant_id)


@router.put("/meals/settings")
async def put_settings(body: SettingsIn, p: Principal = Depends(need())):
    upd = {k: v for k, v in body.model_dump().items() if v is not None}
    if "meal_type" in upd and upd["meal_type"] not in ("school", "tiffin", "hybrid"):
        raise HTTPException(400, "Meal type must be school, tiffin or hybrid")
    if "slots" in upd and not upd["slots"]:
        raise HTTPException(400, "Add at least one meal slot")
    await msettings(p.tenant_id)
    await db.meal_settings.update_one({"tenant_id": p.tenant_id}, {"$set": upd})
    await audit(p, "meals.settings", "meals", p.tenant_id, ",".join(upd))
    return await msettings(p.tenant_id)


# ---------------- menus

class MenuIn(BaseModel):
    week_start: str
    group: str = "all"
    days: Dict[str, Dict[str, List[dict]]]  # {Mon: {lunch: [{dish, category, allergens}]}}
    special: Dict[str, str] = {}  # {Mon: "Diwali special"}


@router.get("/meals/menu")
async def get_menu(week_start: str = "", group: str = "all", p: Principal = Depends(current_principal)):
    ws = week_start or monday()
    m = await Repo(p).find_one("meal_menus", {"week_start": ws, "group": group})
    if m and not m.get("published") and not _can(p, "meals:kitchen"):
        m = None
    return {"week_start": ws, "menu": m, "settings": await msettings(p.tenant_id)}


@router.put("/meals/menu")
async def save_menu(body: MenuIn, p: Principal = Depends(need("meals:kitchen"))):
    r = Repo(p)
    st = await msettings(p.tenant_id)
    for d, slots in body.days.items():
        if d not in DAYS:
            raise HTTPException(400, f"Bad day {d}")
        for items in slots.values():
            for it in items:
                if it.get("category") not in ("Veg", "Non-veg", "Egg"):
                    raise HTTPException(400, "Dish category must be Veg, Non-veg or Egg")
                it["allergens"] = [a for a in it.get("allergens", []) if a in st["allergens"]]
    ex = await r.find_one("meal_menus", {"week_start": body.week_start, "group": body.group})
    data = {**body.model_dump(), "updated_by": p.name, "updated_at": now_iso()}
    if ex:
        await r.update("meal_menus", {"id": ex["id"]}, data)
    else:
        await r.insert("meal_menus", {**data, "published": False})
    await audit(p, "meals.menu.save", "menu", body.week_start)
    doc = await r.find_one("meal_menus", {"week_start": body.week_start, "group": body.group})
    doc.pop("_id", None)
    return doc


@router.post("/meals/menu/publish")
async def publish(week_start: str, group: str = "all", p: Principal = Depends(need("meals:kitchen"))):
    r = Repo(p)
    m = await r.find_one("meal_menus", {"week_start": week_start, "group": group})
    if not m:
        raise HTTPException(404, "Save the menu first")
    await r.update("meal_menus", {"id": m["id"]}, {"published": True, "published_at": now_iso(), "published_by": p.name})
    await notify(p.tenant_id, "meals.menu", f"This week's menu (from {week_start}) is published — see Meals in the parent portal.", channels=("in_app",), to="All parents")
    return {"ok": True}


@router.post("/meals/menu/copy")
async def copy_prev(week_start: str, group: str = "all", p: Principal = Depends(need("meals:kitchen"))):
    r = Repo(p)
    prev = (date.fromisoformat(week_start) - timedelta(days=7)).isoformat()
    src = await r.find_one("meal_menus", {"week_start": prev, "group": group})
    if not src:
        raise HTTPException(404, "No menu last week to copy")
    return await save_menu(MenuIn(week_start=week_start, group=group, days=src["days"], special={}), p)


# ---------------- dietary profile

class DietIn(BaseModel):
    preference: str = ""
    allergies: List[str] = []
    intolerances: List[str] = []
    other: str = Field("", max_length=200)
    medical: str = Field("", max_length=300)
    instructions: str = Field("", max_length=300)


@router.put("/meals/dietary/{sid}")
async def put_diet(sid: str, body: DietIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    if not (_can(p, "meals:log") or p.has("parent")):
        raise HTTPException(403, "Not allowed")
    if body.preference and body.preference not in PREFS:
        raise HTTPException(400, "Unknown preference")
    d = {**body.model_dump(), "updated_by": p.name, "updated_at": now_iso()}
    await r.update("students", {"id": sid}, {"dietary": d})
    await audit(p, "meals.dietary", "student", sid, body.preference)
    if p.has("parent"):
        await notify(p.tenant_id, "meals.dietary", f"{p.name} updated {s['name']}'s dietary profile.", s, channels=("in_app",), to="Class teacher & kitchen")
    return d


@router.get("/meals/dietary")
async def list_diet(section_id: str = "", allergen: str = "", p: Principal = Depends(need("meals:log", "meals:kitchen"))):
    r = Repo(p)
    f = {"status": "Active", **({"current.section_id": section_id} if section_id else {})}
    if not _can(p, "meals:kitchen") and p.has("teacher"):
        from core import teacher_section_ids
        f["current.section_id"] = {"$in": list(await teacher_section_ids(r, p))} if not section_id else section_id
    studs = await r.find("students", f, proj={"id": 1, "name": 1, "admission_no": 1, "current": 1, "dietary": 1}, sort=[("name", 1)], limit=3000)
    badges = await dietary_badges(p.tenant_id, [s["id"] for s in studs])
    out = []
    for s in studs:
        b = badges.get(s["id"], {})
        if allergen and allergen not in b.get("allergies", []) and allergen not in b.get("intolerances", []):
            continue
        out.append({**s, "badges": b})
    return out


# ---------------- daily logging

@router.get("/meals/log")
async def get_log(section_id: str, day: str = "", slot: str = "", p: Principal = Depends(need("meals:log"))):
    r = Repo(p)
    day = day or today_str()
    try:
        date.fromisoformat(day)
    except ValueError:
        raise HTTPException(400, "Invalid date")
    if p.has("teacher") and not _can(p, "meals:kitchen"):
        from core import teacher_section_ids
        if section_id not in await teacher_section_ids(r, p):
            raise HTTPException(403, "Only your own section")
    st = await msettings(p.tenant_id)
    slot = slot or st["slots"][-1]["key"]
    studs = await r.find("students", {"current.section_id": section_id, "status": "Active"}, proj={"id": 1, "name": 1, "admission_no": 1, "current": 1, "meal_mode": 1}, sort=[("current.roll_no", 1)])
    ids = [s["id"] for s in studs]
    att = {a["student_id"]: a["status"] for a in await r.find("attendance", {"date": day, "student_id": {"$in": ids}})}
    logs = {x["student_id"]: x for x in await r.find("meal_logs", {"date": day, "slot": slot, "student_id": {"$in": ids}})}
    opt = {x["student_id"] for x in await r.find("meal_optouts", {"date": day, "slot": {"$in": [slot, "all"]}, "student_id": {"$in": ids}})}
    badges = await dietary_badges(p.tenant_id, ids)
    sec = await r.find_one("sections", {"id": section_id}) or {}
    menu = await r.find_one("meal_menus", {"week_start": monday(date.fromisoformat(day)), "group": group_for(st, sec.get("grade_id"))})
    dishes = ((menu or {}).get("days", {}).get(DAYS[date.fromisoformat(day).weekday()], {}) or {}).get(slot, [])
    rows = []
    for s in studs:
        present = att.get(s["id"]) not in ("Absent", "Leave")
        default = "Opted out" if s["id"] in opt else ("Eaten-full" if present else "Absent")
        lg = logs.get(s["id"])
        b = badges.get(s["id"], {})
        avoid = [y.lower() for y in b.get("allergies", []) + b.get("intolerances", [])]
        clash = [d["dish"] for d in dishes if any(x.lower() in y or y in x.lower() for x in d.get("allergens", []) for y in avoid)]
        rows.append({"student_id": s["id"], "name": s["name"], "roll_no": s["current"].get("roll_no"), "attendance": att.get(s["id"], "Not marked"),
                     "mode": s.get("meal_mode") or ("tiffin" if st["meal_type"] == "tiffin" else "school"), "opted_out": s["id"] in opt,
                     "status": (lg or {}).get("status") or default, "tiffin": (lg or {}).get("tiffin") or {}, "note": (lg or {}).get("note", ""), "logged": bool(lg),
                     "badges": b, "allergen_clash": clash})
    return {"date": day, "slot": slot, "slots": st["slots"], "dishes": dishes, "students": rows, "statuses": STATUSES}


class LogRow(BaseModel):
    student_id: str
    status: str
    tiffin: dict = {}
    note: str = Field("", max_length=200)


class LogIn(BaseModel):
    section_id: str
    date: str
    slot: str
    rows: List[LogRow]


@router.post("/meals/log")
async def save_log(body: LogIn, p: Principal = Depends(need("meals:log"))):
    r = Repo(p)
    if p.has("teacher") and not _can(p, "meals:kitchen"):
        from core import teacher_section_ids
        if body.section_id not in await teacher_section_ids(r, p):
            raise HTTPException(403, "Only your own section")
    if body.date > today_str():
        raise HTTPException(400, "Can't log meals for a future date")
    st = await msettings(p.tenant_id)
    if body.slot not in [s["key"] for s in st["slots"]]:
        raise HTTPException(400, "Unknown slot")
    valid = {s["id"]: s for s in await r.find("students", {"current.section_id": body.section_id, "status": "Active"}, proj={"id": 1, "name": 1, "parent_name": 1, "parent_mobile": 1, "parent_email": 1, "parent_user_ids": 1})}
    n = 0
    for row in body.rows:
        if row.student_id not in valid or row.status not in STATUSES:
            continue
        doc = {"tenant_id": p.tenant_id, "date": body.date, "slot": body.slot, "student_id": row.student_id, "section_id": body.section_id, "status": row.status,
               "tiffin": {k: bool(v) for k, v in row.tiffin.items() if k in ("brought", "eaten", "returned")}, "note": row.note, "logged_by": p.name, "logged_at": now_iso()}
        prev = await db.meal_logs.find_one({"tenant_id": p.tenant_id, "date": body.date, "slot": body.slot, "student_id": row.student_id}, {"_id": 0})
        if prev:
            await db.meal_logs.update_one({"tenant_id": p.tenant_id, "id": prev["id"]}, {"$set": doc, "$push": {"history": {"status": prev["status"], "by": prev.get("logged_by"), "at": prev.get("logged_at")}}})
        else:
            from core import new_id
            await db.meal_logs.insert_one({**doc, "id": new_id(), "history": []})
        n += 1
        if row.status == "Skipped" and st.get("skip_push") and (not prev or prev["status"] != "Skipped"):
            s = valid[row.student_id]
            await notify(p.tenant_id, "meals.skipped", f"{s['name']} skipped {next(x['label'] for x in st['slots'] if x['key'] == body.slot).lower()} today.{f' Note: {row.note}' if row.note else ''}",
                         {**s}, channels=("in_app",))
    await audit(p, "meals.log", "section", body.section_id, f"{body.date} {body.slot}: {n} rows")
    return {"saved": n}


# ---------------- parent view

def _summary(logs):
    eaten = sum(1 for x in logs if x["status"] == "Eaten-full") + 0.5 * sum(1 for x in logs if x["status"] == "Eaten-partial")
    served = sum(1 for x in logs if x["status"] in ("Eaten-full", "Eaten-partial", "Skipped"))
    return {"served": served, "full": sum(1 for x in logs if x["status"] == "Eaten-full"), "partial": sum(1 for x in logs if x["status"] == "Eaten-partial"),
            "skipped": sum(1 for x in logs if x["status"] == "Skipped"), "intake_pct": round(100 * eaten / served) if served else None}


def _pattern(logs, st):
    alerts = []
    for sl in st["slots"]:
        days = sorted({x["date"] for x in logs if x["slot"] == sl["key"] and x["status"] == "Skipped"}, reverse=True)
        recent = [d for d in days if d >= (date.today() - timedelta(days=7)).isoformat()]
        if len(recent) >= st.get("skip_alert_days", 3):
            alerts.append(f"Skipped {sl['label'].lower()} {len(recent)} days in the last week")
    return alerts


@router.get("/meals/child/{sid}")
async def child_view(sid: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    st = await msettings(p.tenant_id)
    grp = group_for(st, (s.get("current") or {}).get("grade_id"))
    menu = await r.find_one("meal_menus", {"week_start": monday(), "group": grp, "published": True})
    since = (date.today() - timedelta(days=31)).isoformat()
    logs = await r.find("meal_logs", {"student_id": sid, "date": {"$gte": since}}, sort=[("date", -1)], limit=500)
    week = [x for x in logs if x["date"] >= monday()]
    opts = await r.find("meal_optouts", {"student_id": sid, "date": {"$gte": today_str()}}, sort=[("date", 1)])
    notes = await r.find("meal_notes", {"student_id": sid}, sort=[("created_at", -1)], limit=20)
    return {"student": {"id": s["id"], "name": s["name"]}, "settings": st, "menu": menu, "today": [x for x in logs if x["date"] == today_str()], "logs": logs[:60],
            "week": _summary(week), "month": _summary(logs), "alerts": _pattern(logs, st), "dietary": s.get("dietary") or {},
            "badges": (await dietary_badges(p.tenant_id, [sid])).get(sid, {}), "optouts": opts, "notes": notes, "prefs": PREFS,
            "can_edit": p.has("parent") or _can(p, "meals:log")}


class OptIn(BaseModel):
    date: str
    slot: str = "all"
    reason: str = Field("", max_length=160)


@router.post("/meals/child/{sid}/optout")
async def optout(sid: str, body: OptIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    if not p.has("parent"):
        raise HTTPException(403, "Only parents can opt out")
    st = await msettings(p.tenant_id)
    if not st.get("parent_optout"):
        raise HTTPException(400, "The school doesn't allow meal opt-outs")
    try:
        date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(400, "Invalid date")
    if body.date <= today_str():
        raise HTTPException(400, f"Opt out at least {st.get('optout_cutoff_hours', 24)} hours ahead")
    if body.slot != "all" and body.slot not in [x["key"] for x in st["slots"]]:
        raise HTTPException(400, "Unknown meal slot")
    if await r.find_one("meal_optouts", {"student_id": sid, "date": body.date, "slot": {"$in": [body.slot, "all"]}}):
        raise HTTPException(400, "Already opted out for that day")
    doc = await r.insert("meal_optouts", {"student_id": sid, "date": body.date, "slot": body.slot, "reason": body.reason, "by": p.name})
    await notify(p.tenant_id, "meals.optout", f"{s['name']} opted out of {body.slot} meals on {body.date}.", s, channels=("in_app",), to="Kitchen")
    return doc


@router.delete("/meals/child/{sid}/optout/{oid}")
async def cancel_optout(sid: str, oid: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    await visible_student(r, p, sid)
    await r.update("meal_optouts", {"id": oid, "student_id": sid}, {"slot": "cancelled", "cancelled_by": p.name})
    return {"ok": True}


class NoteIn(BaseModel):
    text: str = Field(min_length=2, max_length=400)


@router.post("/meals/child/{sid}/note")
async def note(sid: str, body: NoteIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    doc = await r.insert("meal_notes", {"student_id": sid, "text": body.text, "by": p.name, "role": "parent" if p.has("parent") else "staff"})
    await notify(p.tenant_id, "meals.note", f"Meal note for {s['name']} from {p.name}: {body.text}", s, channels=("in_app",), to="Class teacher")
    return doc


# ---------------- dashboard & reports

@router.get("/meals/dashboard")
async def dashboard(days: int = 30, p: Principal = Depends(need("meals:kitchen"))):
    r = Repo(p)
    st = await msettings(p.tenant_id)
    since = (date.today() - timedelta(days=days - 1)).isoformat()
    logs = await r.find("meal_logs", {"date": {"$gte": since}}, limit=200000)
    secs = {s["id"]: s for s in await r.find("sections", {})}
    grades = {g["id"]: g["name"] for g in await r.find("grades", {})}
    by_sec, by_day, by_grade, per_student = {}, {}, {}, {}
    for x in logs:
        sec = secs.get(x["section_id"]) or {}
        by_sec.setdefault(f"{grades.get(sec.get('grade_id'), '')}-{sec.get('name', '')}", []).append(x)
        by_grade.setdefault(grades.get(sec.get("grade_id"), "—"), []).append(x)
        by_day.setdefault(x["date"], []).append(x)
        per_student.setdefault(x["student_id"], []).append(x)
    tot = _summary(logs)
    waste = round(100 * (tot["partial"] + tot["skipped"]) / tot["served"], 1) if tot["served"] else None
    th = st.get("low_intake_threshold", 60)
    low = []
    names = {s["id"]: s for s in await r.find("students", {"id": {"$in": list(per_student)}}, proj={"id": 1, "name": 1, "current": 1})}
    for sid, lg in per_student.items():
        sm = _summary(lg)
        if sm["intake_pct"] is not None and sm["intake_pct"] < th and sm["served"] >= 3:
            s = names.get(sid, {})
            sec = secs.get((s.get("current") or {}).get("section_id")) or {}
            low.append({"student_id": sid, "name": s.get("name"), "class": f"{grades.get(sec.get('grade_id'), '')}-{sec.get('name', '')}", **sm})
    allergy = await list_diet(p=p)
    return {"totals": {**tot, "waste_pct": waste, "students_logged": len(per_student)},
            "by_grade": sorted([{"grade": k, **_summary(v)} for k, v in by_grade.items()], key=lambda x: x["grade"]),
            "by_section": sorted([{"section": k, **_summary(v)} for k, v in by_sec.items()], key=lambda x: x["section"]),
            "trend": sorted([{"date": k, **_summary(v)} for k, v in by_day.items()], key=lambda x: x["date"]),
            "low_intake": sorted(low, key=lambda x: x["intake_pct"])[:50], "threshold": th,
            "allergy_registry": [a for a in allergy if a["badges"].get("allergies") or a["badges"].get("intolerances")], "allergens": st["allergens"]}


@router.get("/meals/reports/daily")
async def daily_count(day: str = "", p: Principal = Depends(need("meals:kitchen"))):
    r = Repo(p)
    day = day or today_str()
    st = await msettings(p.tenant_id)
    logs = await r.find("meal_logs", {"date": day}, limit=50000)
    opts = await r.find("meal_optouts", {"date": day, "slot": {"$ne": "cancelled"}})
    active = await db.students.count_documents({"tenant_id": p.tenant_id, "status": "Active"})
    present = await db.attendance.count_documents({"tenant_id": p.tenant_id, "date": day, "status": {"$in": ["Present", "Late"]}})
    rows = []
    for sl in st["slots"]:
        lg = [x for x in logs if x["slot"] == sl["key"]]
        rows.append({"slot": sl["label"], "expected": max(0, (present or active) - sum(1 for o in opts if o["slot"] in (sl["key"], "all"))), **_summary(lg),
                     "absent": sum(1 for x in lg if x["status"] == "Absent"), "opted_out": sum(1 for o in opts if o["slot"] in (sl["key"], "all"))})
    return {"date": day, "rows": rows, "present": present, "active": active}


@router.get("/meals/reports/monthly")
async def monthly(month: str = "", section_id: str = "", p: Principal = Depends(need("meals:kitchen", "meals:log"))):
    r = Repo(p)
    month = month or today_str()[:7]
    f = {"date": {"$regex": f"^{month}"}, **({"section_id": section_id} if section_id else {})}
    logs = await r.find("meal_logs", f, limit=200000)
    per = {}
    for x in logs:
        per.setdefault(x["student_id"], []).append(x)
    names = {s["id"]: s["name"] for s in await r.find("students", {"id": {"$in": list(per)}}, proj={"id": 1, "name": 1})}
    return {"month": month, "rows": sorted([{"student": names.get(k, "—"), **_summary(v)} for k, v in per.items()], key=lambda x: x["student"])}


@router.get("/meals/reports/allergy-compliance")
async def allergy_compliance(days: int = 14, p: Principal = Depends(need("meals:kitchen"))):
    """Days where a student with an allergy was logged as eating a menu item tagged with that allergen."""
    r = Repo(p)
    st = await msettings(p.tenant_id)
    since = (date.today() - timedelta(days=days - 1)).isoformat()
    logs = await r.find("meal_logs", {"date": {"$gte": since}, "status": {"$in": ["Eaten-full", "Eaten-partial"]}}, limit=200000)
    badges = await dietary_badges(p.tenant_id, list({x["student_id"] for x in logs}))
    menus = {(m["week_start"], m["group"]): m for m in await r.find("meal_menus", {"week_start": {"$gte": monday(date.fromisoformat(since))}})}
    secs = {s["id"]: s for s in await r.find("sections", {})}
    names = {s["id"]: s["name"] for s in await r.find("students", {"id": {"$in": list(badges)}}, proj={"id": 1, "name": 1})}
    issues, checked = [], 0
    for x in logs:
        b = badges.get(x["student_id"]) or {}
        alg = set(b.get("allergies", []) + b.get("intolerances", []))
        if not alg:
            continue
        checked += 1
        d = date.fromisoformat(x["date"])
        m = menus.get((monday(d), group_for(st, (secs.get(x["section_id"]) or {}).get("grade_id"))))
        for dish in ((m or {}).get("days", {}).get(DAYS[d.weekday()], {}) or {}).get(x["slot"], []):
            hit = alg & set(dish.get("allergens", []))
            if hit:
                issues.append({"date": x["date"], "student": names.get(x["student_id"]), "slot": x["slot"], "dish": dish["dish"], "allergen": ", ".join(hit), "status": x["status"], "note": x.get("note", "")})
    return {"checked": checked, "issues": issues, "compliance_pct": round(100 * (1 - len(issues) / checked), 1) if checked else 100}
