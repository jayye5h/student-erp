"""Student Adoption (Part B): auto-started when the CRM creates a Student Master record after payment.

Stages: Student Created → Docs Re-verified → Fee Plan Confirmed → Section + House Assigned → Orientation Complete → Fully Onboarded.
"""
import random
from datetime import date, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core import current_principal, Principal, Repo, audit, notify, now_iso, today_str, db, new_id

router = APIRouter(tags=["adoption"])

STAGES = [("created", "Student Created", 2), ("docs", "Docs Re-verified", 5), ("fee", "Fee Plan Confirmed", 5),
          ("placement", "Section + House Assigned", 3), ("orientation", "Orientation Complete", 7), ("onboarded", "Fully Onboarded", 0)]
KEYS = [s[0] for s in STAGES]
EXTRA_DOCS = ["Original transfer certificate", "Medical fitness certificate", "Migration certificate"]
CHECKLIST = ["Uniform issued", "Books issued", "ID card issued", "Transport confirmed", "Locker allotted"]
HOUSES = ["Red (Agni)", "Blue (Varun)", "Green (Prithvi)", "Yellow (Surya)"]
GAP_ITEMS = ["Syllabus gap assessed (core subjects)", "Previous marks reviewed", "Catch-up plan shared with class teacher", "Buddy assigned", "Parent briefed"]
PROFILE = {"personal": ["dob", "gender", "blood_group", "nationality", "mother_tongue", "address"], "medical": ["medical"], "academic": ["previous_records"],
           "emergency": ["emergency_contact"], "transport": ["transport_opt"], "dietary": ["dietary"]}


def _can(p, *perms):
    return p.can("adoption:full") or any(p.can(x) for x in perms)


def need(*perms):
    async def dep(p: Principal = Depends(current_principal)):
        if not _can(p, *perms):
            raise HTTPException(403, "Not allowed for your role")
        return p
    return dep


ANY = need("adoption:docs", "adoption:section", "crm:fees")


def profile_completion(s):
    out = {}
    for sec, fields in PROFILE.items():
        missing = [f for f in fields if not s.get(f)]
        out[sec] = {"done": len(fields) - len(missing), "total": len(fields), "missing": missing}
    tot = sum(v["total"] for v in out.values())
    return {"sections": out, "pct": round(100 * sum(v["done"] for v in out.values()) / tot)}


async def start_adoption(tid, stu, applicant, by, lateral=None):
    if await db.adoptions.find_one({"tenant_id": tid, "student_id": stu["id"]}):
        return
    ay = await db.academic_years.find_one({"tenant_id": tid, "is_current": True}, {"_id": 0}) or {}
    if lateral is None:
        lateral = bool(ay.get("start_date")) and today_str() > (date.fromisoformat(ay["start_date"]) + timedelta(days=45)).isoformat()
    docs = [{"name": d["name"], "copy_status": d["status"], "file_url": d.get("file_url", ""), "original": "Pending", "carried": True} for d in (applicant or {}).get("documents", [])]
    docs += [{"name": d, "copy_status": "Pending", "file_url": "", "original": "Pending", "carried": False} for d in EXTRA_DOCS]
    doc = {"id": new_id("adp_"), "tenant_id": tid, "student_id": stu["id"], "student_name": stu["name"], "admission_no": stu["admission_no"], "applicant_id": (applicant or {}).get("id"),
           "grade_id": stu["current"]["grade_id"], "stage": "created", "stage_entered_at": now_iso(), "stage_history": [{"stage": "created", "at": now_iso(), "by": by}],
           "lateral": lateral, "gap_checklist": [{"item": g, "done": False} for g in GAP_ITEMS] if lateral else [], "catch_up_plan": "",
           "documents": docs, "fee_plan": None, "placement": None, "orientation": {"session_id": None, "attended": False, "checklist": [{"item": c, "done": False} for c in CHECKLIST]},
           "electives": [], "second_language": "", "status": "open", "created_at": now_iso()}
    await db.adoptions.insert_one(dict(doc))
    await db.adoption_events.insert_one({"id": new_id(), "tenant_id": tid, "adoption_id": doc["id"], "text": f"Adoption started{' (lateral entry)' if lateral else ''}", "by": by, "at": now_iso()})


async def _ev(tid, aid, text, by):
    await db.adoption_events.insert_one({"id": new_id(), "tenant_id": tid, "adoption_id": aid, "text": text, "by": by, "at": now_iso()})


async def _move(tid, ad, to, by, note=""):
    await db.adoptions.update_one({"id": ad["id"]}, {"$set": {"stage": to, "stage_entered_at": now_iso(), "status": "done" if to == "onboarded" else "open"},
                                                     "$push": {"stage_history": {"stage": to, "at": now_iso(), "by": by, "note": note}}})
    await _ev(tid, ad["id"], f"Moved to {dict((k, l) for k, l, _ in STAGES)[to]}{f' — {note}' if note else ''}", by)
    ad["stage"] = to


def _sla(ad):
    from routes.crm import _days_since
    sla = dict((k, d) for k, _, d in STAGES)[ad["stage"]]
    if ad.get("lateral"):
        sla = max(1, sla // 2) if sla else 0
    age = _days_since(ad["stage_entered_at"])
    return {"days": round(age, 1), "sla_days": sla, "overdue": bool(sla) and ad["status"] == "open" and age > sla}


def _gate(ad, to):
    g = {"docs": (all(d["original"] in ("Verified", "Not required") for d in ad["documents"]), "Re-verify every original (or mark Not required)"),
         "fee": (bool(ad.get("fee_plan")), "Confirm the fee plan first"),
         "placement": (bool(ad.get("placement")), "Assign section and house first"),
         "orientation": (ad["orientation"]["attended"] and all(c["done"] for c in ad["orientation"]["checklist"]), "Orientation attendance and checklist must be complete"),
         "onboarded": (False, "Use Adopt to activate the student")}
    return g.get(to, (True, ""))


async def _get(p, aid):
    ad = await db.adoptions.find_one({"tenant_id": p.tenant_id, "id": aid}, {"_id": 0})
    if not ad:
        raise HTTPException(404, "Not found")
    if p.can("adoption:section") and not _can(p, "adoption:docs", "crm:fees"):
        from core import teacher_section_ids
        secs = await teacher_section_ids(Repo(p), p)
        if (ad.get("placement") or {}).get("section_id") not in secs:
            raise HTTPException(404, "Not found")
    return ad


@router.get("/adoption")
async def list_adoptions(stage: str = "", p: Principal = Depends(ANY)):
    f = {"tenant_id": p.tenant_id, **({"stage": stage} if stage else {})}
    if p.can("adoption:section") and not _can(p, "adoption:docs", "crm:fees"):
        from core import teacher_section_ids
        f["placement.section_id"] = {"$in": list(await teacher_section_ids(Repo(p), p))}
    rows = await db.adoptions.find(f, {"_id": 0}).sort("created_at", -1).to_list(2000)
    studs = {s["id"]: s for s in await db.students.find({"tenant_id": p.tenant_id, "id": {"$in": [r["student_id"] for r in rows]}}, {"_id": 0}).to_list(2000)}
    grades = {g["id"]: g["name"] for g in await Repo(p).find("grades", {})}
    for r in rows:
        r["sla"] = _sla(r)
        r["grade"] = grades.get(r["grade_id"], "")
        r["profile_pct"] = profile_completion(studs.get(r["student_id"], {}))["pct"]
    return {"adoptions": rows, "stages": [{"key": k, "label": l, "sla_days": d} for k, l, d in STAGES]}


@router.get("/adoption/{aid}")
async def get_adoption(aid: str, p: Principal = Depends(ANY)):
    ad = await _get(p, aid)
    r = Repo(p)
    s = await r.find_one("students", {"id": ad["student_id"]}) or {}
    ad["sla"] = _sla(ad)
    ad["student"] = {k: s.get(k) for k in ("id", "name", "admission_no", "dob", "gender", "parent_name", "parent_mobile", "parent_email", "status", "photo_url")}
    ad["profile"] = profile_completion(s)
    ad["fee_structure"] = await r.find_one("fee_structures", {"grade_id": ad["grade_id"]})
    ad["sections"] = [{**x, "count": await db.students.count_documents({"tenant_id": p.tenant_id, "current.section_id": x["id"], "status": "Active"})}
                      for x in await r.find("sections", {"grade_id": ad["grade_id"]}, sort=[("name", 1)])]
    ad["sessions"] = await r.find("orientation_sessions", {"date": {"$gte": (date.today() - timedelta(days=30)).isoformat()}}, sort=[("date", 1)])
    ad["subjects"] = await r.find("subjects", {"grade_ids": ad["grade_id"]}, proj={"id": 1, "name": 1, "type": 1})
    ad["events"] = await db.adoption_events.find({"tenant_id": p.tenant_id, "adoption_id": aid}, {"_id": 0}).sort("at", -1).to_list(200)
    ad["stages"] = [{"key": k, "label": l, "sla_days": d} for k, l, d in STAGES]
    ad["houses"] = HOUSES
    ad["can"] = {"full": _can(p), "docs": _can(p, "adoption:docs"), "fees": _can(p, "crm:fees")}
    return ad


class StageIn(BaseModel):
    to: str
    note: str = ""


@router.post("/adoption/{aid}/stage")
async def change(aid: str, body: StageIn, p: Principal = Depends(need("adoption:docs"))):
    ad = await _get(p, aid)
    if body.to not in KEYS:
        raise HTTPException(400, "Unknown stage")
    ok, why = _gate(ad, body.to)
    if not ok:
        raise HTTPException(400, why)
    await _move(p.tenant_id, ad, body.to, p.name, body.note)
    return {"ok": True}


class BulkIn(BaseModel):
    ids: List[str]
    to: str


@router.post("/adoption/bulk")
async def bulk(body: BulkIn, p: Principal = Depends(need("adoption:docs"))):
    done, skipped = 0, []
    for aid in body.ids[:200]:
        ad = await db.adoptions.find_one({"tenant_id": p.tenant_id, "id": aid}, {"_id": 0})
        if not ad or body.to not in KEYS:
            continue
        ok, why = _gate(ad, body.to)
        if ok:
            await _move(p.tenant_id, ad, body.to, p.name, "Bulk transition")
            done += 1
        else:
            skipped.append(f"{ad['student_name']}: {why}")
    return {"moved": done, "skipped": skipped}


class DocIn(BaseModel):
    name: str
    original: str  # Pending | Verified | Mismatch | Not required
    remarks: str = ""


@router.post("/adoption/{aid}/documents")
async def verify_doc(aid: str, body: DocIn, p: Principal = Depends(need("adoption:docs"))):
    ad = await _get(p, aid)
    if body.original not in ("Pending", "Verified", "Mismatch", "Not required"):
        raise HTTPException(400, "Bad status")
    await db.adoptions.update_one({"id": aid, "documents.name": body.name}, {"$set": {"documents.$.original": body.original, "documents.$.remarks": body.remarks, "documents.$.by": p.name}})
    await _ev(p.tenant_id, aid, f"{body.name}: original {body.original}", p.name)
    ad = await db.adoptions.find_one({"id": aid}, {"_id": 0})
    if ad["stage"] == "created" and _gate(ad, "docs")[0]:
        await _move(p.tenant_id, ad, "docs", "System", "All originals re-verified")
    return {"ok": True}


class FeeIn(BaseModel):
    plan: str


@router.post("/adoption/{aid}/fee-plan")
async def fee_plan(aid: str, body: FeeIn, p: Principal = Depends(current_principal)):
    from routes.crm import fee_schedule, PLAN_N
    ad = await db.adoptions.find_one({"tenant_id": p.tenant_id, "id": aid}, {"_id": 0})
    if not ad:
        raise HTTPException(404, "Not found")
    s = await db.students.find_one({"tenant_id": p.tenant_id, "id": ad["student_id"]}, {"_id": 0}) or {}
    if not (_can(p, "crm:fees", "adoption:docs") or (p.has("parent") and p.user_id in (s.get("parent_user_ids") or []))):
        raise HTTPException(403, "Not allowed")
    fs = await db.fee_structures.find_one({"tenant_id": p.tenant_id, "grade_id": ad["grade_id"]}, {"_id": 0})
    if not fs:
        raise HTTPException(400, "No fee structure for this grade — set it up in Admissions › Settings › Fees")
    if body.plan not in PLAN_N or body.plan not in fs.get("plans", []):
        raise HTTPException(400, "Plan not offered for this grade")
    sched = [x for x in fee_schedule(fs, body.plan) if x["no"] > 0]
    fp = {"plan": body.plan, "schedule": sched, "total": sum(x["amount"] for x in sched), "confirmed_by": p.name, "confirmed_at": now_iso()}
    await db.adoptions.update_one({"id": aid}, {"$set": {"fee_plan": fp}})
    await db.students.update_one({"tenant_id": p.tenant_id, "id": ad["student_id"]}, {"$set": {"fee_plan": fp}})
    await _ev(p.tenant_id, aid, f"Fee plan confirmed: {body.plan} ({len(sched)} instalments)", p.name)
    ad["fee_plan"] = fp
    if ad["stage"] == "docs":
        await _move(p.tenant_id, ad, "fee", "System", "Fee plan confirmed")
    return fp


class PlaceIn(BaseModel):
    section_id: str = ""  # empty = rule-based
    house: str = ""  # empty = balanced
    electives: List[str] = []
    second_language: str = ""


@router.post("/adoption/{aid}/placement")
async def placement(aid: str, body: PlaceIn, p: Principal = Depends(need("adoption:docs"))):
    ad = await _get(p, aid)
    r = Repo(p)
    s = await r.find_one("students", {"id": ad["student_id"]})
    secs = await r.find("sections", {"grade_id": ad["grade_id"]}, sort=[("name", 1)])
    if not secs:
        raise HTTPException(400, "This grade has no sections")
    counts = {x["id"]: await db.students.count_documents({"tenant_id": p.tenant_id, "current.section_id": x["id"], "status": "Active"}) for x in secs}
    if body.section_id:
        sec = next((x for x in secs if x["id"] == body.section_id), None)
        if not sec:
            raise HTTPException(400, "Choose a section of this grade")
        rule = "Manual"
    else:  # rule-based: avoid sibling's section, respect capacity, balance gender
        sib_secs = {x.get("current", {}).get("section_id") for x in await r.find("students", {"parent_mobile": s.get("parent_mobile"), "id": {"$ne": s["id"]}})}
        free = [x for x in secs if counts[x["id"]] < (x.get("capacity") or 40)] or secs
        pref = [x for x in free if x["id"] not in sib_secs] or free

        async def gender_gap(x):
            same = await db.students.count_documents({"tenant_id": p.tenant_id, "current.section_id": x["id"], "status": "Active", "gender": s.get("gender")})
            return (counts[x["id"]], same)
        scored = [(await gender_gap(x), x) for x in pref]
        sec = min(scored, key=lambda t: t[0])[1]
        rule = "Rule-based (capacity, siblings, gender balance)"
    if body.house:
        house = body.house
    else:
        hc = {h: await db.students.count_documents({"tenant_id": p.tenant_id, "house": h, "status": "Active"}) for h in HOUSES}
        low = min(hc.values())
        house = random.choice([h for h, c in hc.items() if c == low])
    roll = counts[sec["id"]] + 1
    pl = {"section_id": sec["id"], "section": sec["name"], "house": house, "roll_no": roll, "rule": rule, "by": p.name, "at": now_iso()}
    await db.adoptions.update_one({"id": aid}, {"$set": {"placement": pl, "electives": body.electives, "second_language": body.second_language}})
    await _ev(p.tenant_id, aid, f"Placed in section {sec['name']}, house {house}, roll {roll} — {rule}", p.name)
    ad["placement"] = pl
    if ad["stage"] == "fee":
        await _move(p.tenant_id, ad, "placement", "System")
    return pl


class SessionIn(BaseModel):
    title: str = Field(min_length=3, max_length=100)
    date: str
    time: str
    venue: str = ""
    grade_ids: List[str] = []


@router.get("/adoption-sessions")
async def sessions(p: Principal = Depends(ANY)):
    return await Repo(p).find("orientation_sessions", {}, sort=[("date", -1)])


@router.post("/adoption-sessions")
async def add_session(body: SessionIn, p: Principal = Depends(need("adoption:docs"))):
    ses = await Repo(p).insert("orientation_sessions", {**body.model_dump(), "created_by": p.name, "invited": []})
    return ses


class OrientIn(BaseModel):
    session_id: Optional[str] = None
    attended: Optional[bool] = None
    checklist: Optional[List[dict]] = None
    invite: bool = False


@router.post("/adoption/{aid}/orientation")
async def orientation(aid: str, body: OrientIn, p: Principal = Depends(need("adoption:docs"))):
    ad = await _get(p, aid)
    o = ad["orientation"]
    if body.session_id is not None:
        ses = await Repo(p).find_one("orientation_sessions", {"id": body.session_id})
        if not ses:
            raise HTTPException(404, "Session not found")
        o["session_id"], o["session"] = ses["id"], f"{ses['title']} · {ses['date']} {ses['time']}"
        if body.invite:
            s = await db.students.find_one({"tenant_id": p.tenant_id, "id": ad["student_id"]}, {"_id": 0})
            await notify(p.tenant_id, "adoption.orientation", f"Dear {s.get('parent_name')}, you are invited to {ses['title']} on {ses['date']} at {ses['time']}, {ses.get('venue', '')}.",
                         student=s, channels=("in_app", "sms", "whatsapp"))
            await _ev(p.tenant_id, aid, f"Parent invited to {ses['title']}", p.name)
    if body.attended is not None:
        o["attended"] = body.attended
    if body.checklist is not None:
        o["checklist"] = [{"item": c["item"], "done": bool(c.get("done"))} for c in body.checklist]
    await db.adoptions.update_one({"id": aid}, {"$set": {"orientation": o}})
    ad["orientation"] = o
    if ad["stage"] == "placement" and _gate(ad, "orientation")[0]:
        await _move(p.tenant_id, ad, "orientation", "System", "Orientation complete")
    return o


class LateralIn(BaseModel):
    gap_checklist: List[dict]
    catch_up_plan: str = ""


@router.post("/adoption/{aid}/lateral")
async def lateral(aid: str, body: LateralIn, p: Principal = Depends(need("adoption:docs", "adoption:section"))):
    await _get(p, aid)
    await db.adoptions.update_one({"id": aid}, {"$set": {"lateral": True, "gap_checklist": body.gap_checklist, "catch_up_plan": body.catch_up_plan}})
    await _ev(p.tenant_id, aid, "Lateral-entry gap checklist / catch-up plan updated", p.name)
    return {"ok": True}


@router.post("/adoption/{aid}/nudge")
async def nudge(aid: str, p: Principal = Depends(need("adoption:docs"))):
    ad = await _get(p, aid)
    s = await db.students.find_one({"tenant_id": p.tenant_id, "id": ad["student_id"]}, {"_id": 0})
    pc = profile_completion(s)
    miss = [k for k, v in pc["sections"].items() if v["missing"]]
    await notify(p.tenant_id, "adoption.profile", f"Dear {s.get('parent_name')}, {s['name']}'s profile is {pc['pct']}% complete. Please add: {', '.join(miss)} in the parent portal.",
                 student=s, channels=("in_app", "sms", "whatsapp"))
    await _ev(p.tenant_id, aid, f"Profile nudge sent ({pc['pct']}%)", p.name)
    return {"ok": True, "pct": pc["pct"]}


@router.post("/adoption/{aid}/adopt")
async def adopt(aid: str, p: Principal = Depends(need())):
    """One click → student fully active: section, roll, house, timetable/attendance/gradebook/library/transport provisioned."""
    ad = await _get(p, aid)
    if ad["stage"] != "orientation":
        raise HTTPException(400, "Complete orientation first")
    pl = ad["placement"]
    r = Repo(p)
    s = await r.find_one("students", {"id": ad["student_id"]})
    sec = await r.find_one("sections", {"id": pl["section_id"]}) or {}
    ct = await db.users.find_one({"user_id": sec.get("class_teacher_id")}, {"_id": 0, "name": 1}) or {}
    cur = {**s["current"], "section_id": pl["section_id"], "roll_no": pl["roll_no"], "status": "Active"}
    await r.update("students", {"id": s["id"]}, {"status": "Active", "current": cur, "enrolments": (s.get("enrolments") or []) + [cur], "house": pl["house"],
                                                 "electives": ad.get("electives", []), "second_language": ad.get("second_language", ""),
                                                 "provisioned": {"timetable": True, "attendance": True, "gradebook": True, "library": True, "transport": bool(s.get("transport_opt")),
                                                                 "meals": True, "at": now_iso()}})
    first = date.today() + timedelta(days=1 if date.today().weekday() < 5 else 7 - date.today().weekday())
    await notify(p.tenant_id, "adoption.welcome", f"Welcome to the family! {s['name']} joins {sec.get('name', '')} (roll {pl['roll_no']}, {pl['house']} house). Class teacher: {ct.get('name', '—')}. "
                 f"First day: {first.isoformat()} — please arrive by 7:45 AM in full uniform.", student=s, channels=("in_app", "sms", "email", "whatsapp"))
    await _move(p.tenant_id, ad, "onboarded", p.name, "Adopted — student fully active")
    await audit(p, "adoption.adopt", "student", s["id"], s["admission_no"])
    return {"ok": True}


@router.get("/adoption-reports")
async def reports(p: Principal = Depends(ANY)):
    rows = await db.adoptions.find({"tenant_id": p.tenant_id}, {"_id": 0}).to_list(5000)
    idx = {k: i for i, k in enumerate(KEYS)}
    funnel = [{"key": k, "label": l, "count": sum(1 for a in rows if idx[a["stage"]] >= idx[k])} for k, l, _ in STAGES]
    pending = {"Originals to verify": sum(1 for a in rows if a["stage"] == "created"), "Fee plan to confirm": sum(1 for a in rows if a["stage"] == "docs"),
               "Placement pending": sum(1 for a in rows if a["stage"] == "fee"), "Orientation pending": sum(1 for a in rows if a["stage"] == "placement"),
               "Ready to adopt": sum(1 for a in rows if a["stage"] == "orientation")}
    drop = [{"stage": l, "stuck": sum(1 for a in rows if a["stage"] == k and _sla(a)["overdue"])} for k, l, _ in STAGES[:-1]]
    yoy = {}
    for a in rows:
        y = yoy.setdefault(a["created_at"][:4], {"year": a["created_at"][:4], "started": 0, "onboarded": 0})
        y["started"] += 1
        y["onboarded"] += a["stage"] == "onboarded"
    return {"funnel": funnel, "pending": pending, "drop_off": drop, "yoy": sorted(yoy.values(), key=lambda x: x["year"]),
            "lateral": sum(1 for a in rows if a.get("lateral")), "total": len(rows)}
