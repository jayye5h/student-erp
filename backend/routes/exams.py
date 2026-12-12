from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from core import (require, Principal, Repo, audit, notify, now_iso, student_scope, visible_student, can_manage_section,
                  teacher_section_ids, cbse_grade, grade_for, pass_mark, clean, db)
from routes.attendance import attendance_stats
import ai

router = APIRouter(tags=["exams"])
EXAM_TYPES = ["Unit Test", "Periodic Test", "Mid-Term", "Pre-Board", "Final", "Practical", "Internal Assessment", "Project"]


class ExamIn(BaseModel):
    name: str
    type: str
    grade_id: str
    academic_year_id: str
    max_marks: float
    weightage: float = 1
    start_date: str = ""


class MarkEntry(BaseModel):
    student_id: str
    marks: Optional[float] = None
    absent: bool = False


class MarksIn(BaseModel):
    section_id: str
    subject_id: str
    entries: List[MarkEntry]


class GenerateIn(BaseModel):
    section_id: str
    academic_year_id: str
    format: str = "CBSE"


class PublishIn(BaseModel):
    ids: List[str]


async def can_enter(r: Repo, p: Principal, section_id, subject_id):
    if p.has("institution_admin", "principal"):
        return True
    if await r.find_one("assignments", {"section_id": section_id, "subject_id": subject_id, "teacher_id": p.user_id}):
        return True
    return bool(await r.find_one("sections", {"id": section_id, "class_teacher_id": p.user_id}))


@router.get("/exams")
async def list_exams(grade_id: Optional[str] = None, p: Principal = Depends(require("reportcards:view"))):
    f = {"grade_id": grade_id} if grade_id else {}
    return await Repo(p).find("exams", f, sort=[("start_date", 1)])


@router.post("/exams")
async def create_exam(body: ExamIn, p: Principal = Depends(require("exams:manage"))):
    r = Repo(p)
    if body.type not in EXAM_TYPES or body.max_marks <= 0:
        raise HTTPException(400, "Invalid exam type or max marks")
    await r.get("grades", body.grade_id)
    await r.get("academic_years", body.academic_year_id)
    ex = await r.insert("exams", {**body.model_dump(), "status": "Open"})
    await audit(p, "exam.create", "exam", ex["id"], body.name)
    return ex


@router.post("/exams/{eid}/status/{action}")
async def lock_exam(eid: str, action: str, p: Principal = Depends(require("exams:manage"))):
    r = Repo(p)
    await r.get("exams", eid)
    if action not in ("lock", "unlock"):
        raise HTTPException(404, "Unknown action")
    await r.update("exams", {"id": eid}, {"status": "Locked" if action == "lock" else "Open"})
    await audit(p, f"exam.{action}", "exam", eid)
    return {"ok": True}


@router.get("/exams/{eid}/marks")
async def get_marks(eid: str, section_id: str, subject_id: str, p: Principal = Depends(require("marks:enter"))):
    r = Repo(p)
    ex = await r.get("exams", eid)
    if not await can_enter(r, p, section_id, subject_id):
        raise HTTPException(404, "Not assigned to this class/subject")
    students = await r.find("students", {"current.section_id": section_id, "status": "Active"}, sort=[("current.roll_no", 1)],
                            proj={"id": 1, "name": 1, "admission_no": 1, "current": 1})
    marks = {m["student_id"]: m for m in await r.find("marks", {"exam_id": eid, "subject_id": subject_id, "student_id": {"$in": [s["id"] for s in students]}})}
    for s in students:
        m = marks.get(s["id"])
        s["marks"] = m.get("marks") if m else None
        s["absent"] = m.get("absent", False) if m else False
    return {"exam": ex, "students": students}


@router.post("/exams/{eid}/marks")
async def save_marks(eid: str, body: MarksIn, p: Principal = Depends(require("marks:enter"))):
    r = Repo(p)
    ex = await r.get("exams", eid)
    if ex["status"] == "Locked":
        raise HTTPException(400, "Marks are locked for this exam")
    if not await can_enter(r, p, body.section_id, body.subject_id):
        raise HTTPException(404, "Not assigned to this class/subject")
    valid = {s["id"] for s in await r.find("students", {"current.section_id": body.section_id}, proj={"id": 1})}
    for e in body.entries:
        if e.student_id not in valid:
            raise HTTPException(400, "Student not in section")
        if e.marks is not None and not (0 <= e.marks <= ex["max_marks"]):
            raise HTTPException(400, f"Marks must be between 0 and {ex['max_marks']}")
        await r.update("marks", {"exam_id": eid, "subject_id": body.subject_id, "student_id": e.student_id},
                       {"marks": None if e.absent else e.marks, "absent": e.absent, "section_id": body.section_id,
                        "entered_by": p.name, "entered_at": now_iso()}, upsert=True)
    await audit(p, "marks.save", "exam", eid, f"{body.subject_id}: {len(body.entries)} entries")
    return {"ok": True}


async def compute_card(r, s, ay, exams, subjects, board):
    rows, tot_pct = [], []
    pm = pass_mark(board)
    for sub in subjects:
        exam_rows, num, den, missing = [], 0.0, 0.0, 0
        for ex in exams:
            m = await r.find_one("marks", {"exam_id": ex["id"], "subject_id": sub["id"], "student_id": s["id"]})
            val = m.get("marks") if m else None
            exam_rows.append({"exam": ex["name"], "max": ex["max_marks"], "marks": val, "absent": (m or {}).get("absent", False)})
            if m and (val is not None or m.get("absent")):
                num += (val or 0) / ex["max_marks"] * ex["weightage"]
                den += ex["weightage"]
            else:
                missing += 1
        pct = round(100 * num / den, 1) if den else None
        if pct is not None:
            g, gp, band = grade_for(board, pct)
        else:
            g, gp, band = "-", 0, ""
        rows.append({"subject": sub["name"], "subject_id": sub["id"], "exams": exam_rows, "percentage": pct, "grade": g, "grade_point": gp, "band": band,
                     "result": "-" if pct is None else ("Pass" if pct >= pm else "Fail"), "incomplete": missing > 0})
        if pct is not None:
            tot_pct.append(pct)
    overall = round(sum(tot_pct) / len(tot_pct), 1) if tot_pct else None
    og, oband = (grade_for(board, overall)[0], grade_for(board, overall)[2]) if overall is not None else ("-", "")
    att = await attendance_stats(r, s["id"], ay["id"])
    return {"subjects": rows, "overall": {"percentage": overall, "grade": og, "band": oband,
                                         "cgpa": round(sum(x["grade_point"] for x in rows) / len(rows), 1) if rows else None,
                                         "result": "Pass" if rows and all(x["result"] != "Fail" for x in rows) else ("Fail" if rows else "-")},
            "attendance": att, "incomplete_subjects": [x["subject"] for x in rows if x["incomplete"]]}


@router.post("/report-cards/generate")
async def generate(body: GenerateIn, p: Principal = Depends(require("reportcards:manage"))):
    r = Repo(p)
    section = await r.get("sections", body.section_id)
    ay = await r.get("academic_years", body.academic_year_id)
    grade = await r.get("grades", section["grade_id"])
    tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0, "board": 1})
    from core import BOARDS
    board = body.format if body.format in BOARDS and body.format not in ("None",) else ((tenant or {}).get("board") or "CBSE")
    if board in ("None", ""):
        board = "CBSE"
    exams = await r.find("exams", {"grade_id": grade["id"], "academic_year_id": ay["id"]}, sort=[("start_date", 1)])
    subjects = await r.find("subjects", {"grade_ids": grade["id"]}, sort=[("name", 1)])
    if not exams or not subjects:
        raise HTTPException(400, "No exams or subjects configured for this grade")
    students = await r.find("students", {"enrolments": {"$elemMatch": {"section_id": section["id"], "academic_year_id": ay["id"]}}},
                            sort=[("current.roll_no", 1)])
    teacher = await db.users.find_one({"user_id": section.get("class_teacher_id")}, {"_id": 0, "name": 1})
    cards = []
    for s in students:
        data = await compute_card(r, s, ay, exams, subjects, board)
        enr = next((e for e in s["enrolments"] if e["academic_year_id"] == ay["id"]), s["current"])
        existing = await r.find_one("report_cards", {"student_id": s["id"], "academic_year_id": ay["id"]})
        doc = {**data, "student_id": s["id"], "student_name": s["name"], "admission_no": s["admission_no"], "dob": s.get("dob"),
               "parent_name": s.get("parent_name"), "academic_year_id": ay["id"], "academic_year": ay["name"],
               "grade": grade["name"], "section": section["name"], "section_id": section["id"], "roll_no": enr.get("roll_no"),
               "class_teacher": (teacher or {}).get("name", ""), "format": board, "board": board, "generated_at": now_iso()}
        if existing:
            await r.update("report_cards", {"id": existing["id"]}, doc)
            doc["id"] = existing["id"]
        else:
            doc = await r.insert("report_cards", {**doc, "status": "Draft", "teacher_remark": "", "ai_remark": ""})
        cards.append(doc)
    ranked = sorted([c for c in cards if c["overall"]["percentage"] is not None], key=lambda c: -c["overall"]["percentage"])
    for i, c in enumerate(ranked):
        await r.update("report_cards", {"id": c["id"]}, {"rank": i + 1, "class_size": len(ranked)})
    await audit(p, "reportcard.generate", "section", section["id"], f"{len(cards)} cards")
    return {"generated": len(cards)}


async def _visible_cards_filter(r, p):
    if p.is_office:
        return {}
    ors = []
    if p.has("teacher"):
        ors.append({"section_id": {"$in": await teacher_section_ids(r, p)}})
    ids = []
    if p.has("parent"):
        ids += [s["id"] for s in await r.find("students", {"parent_user_ids": p.user_id}, proj={"id": 1})]
    if p.has("student"):
        ids += [s["id"] for s in await r.find("students", {"user_id": p.user_id}, proj={"id": 1})]
    if ids:
        ors.append({"student_id": {"$in": ids}, "status": "Published"})
    return {"$or": ors} if ors else {"id": "__none__"}


@router.get("/report-cards")
async def list_cards(section_id: Optional[str] = None, academic_year_id: Optional[str] = None, student_id: Optional[str] = None,
                     p: Principal = Depends(require("reportcards:view"))):
    r = Repo(p)
    f = {"$and": [await _visible_cards_filter(r, p)]}
    for k, v in (("section_id", section_id), ("academic_year_id", academic_year_id), ("student_id", student_id)):
        if v:
            f["$and"].append({k: v})
    return await r.find("report_cards", f, sort=[("roll_no", 1)])


@router.get("/report-cards/{cid}")
async def get_card(cid: str, p: Principal = Depends(require("reportcards:view"))):
    r = Repo(p)
    card = await r.find_one("report_cards", {"$and": [{"id": cid}, await _visible_cards_filter(r, p)]})
    if not card:
        raise HTTPException(404, "Report card not found")
    card["institution"] = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0, "name": 1, "board": 1, "city": 1, "address": 1, "motto": 1})
    return card


@router.patch("/report-cards/{cid}")
async def edit_card(cid: str, body: dict, p: Principal = Depends(require("reportcards:view"))):
    r = Repo(p)
    card = await r.get("report_cards", cid)
    if not (p.can("reportcards:manage") or (p.can("reportcards:remark") and await can_manage_section(r, p, card["section_id"]))):
        raise HTTPException(403, "Not allowed")
    await r.update("report_cards", {"id": cid}, clean(body, ["teacher_remark", "ai_remark"]))
    await audit(p, "reportcard.remark", "report_card", cid)
    return {"ok": True}


@router.post("/report-cards/{cid}/ai-remark")
async def ai_remark(cid: str, p: Principal = Depends(require("reportcards:view"))):
    r = Repo(p)
    card = await r.get("report_cards", cid)
    if not (p.can("reportcards:manage") or (p.can("reportcards:remark") and await can_manage_section(r, p, card["section_id"]))):
        raise HTTPException(403, "Not allowed")
    facts = {"student": card["student_name"].split()[0], "grade": card["grade"],
             "subjects": [{"subject": x["subject"], "pct": x["percentage"], "grade": x["grade"]} for x in card["subjects"]],
             "overall": card["overall"], "attendance_pct": card["attendance"]["percentage"], "rank": card.get("rank"),
             "class_size": card.get("class_size"), "teacher_notes": card.get("teacher_remark", "")}
    try:
        text = await ai.complete(
            "You are an experienced Indian school class teacher writing report card remarks. Write a warm, specific, constructive "
            "narrative of 60-90 words in British English: strengths, one or two areas to improve with a concrete suggestion, and "
            "encouragement. Do not invent facts beyond the data. Plain text only, no headings.", str(facts))
    except ai.AIDisabledError as e:
        raise HTTPException(503, str(e))
    await r.update("report_cards", {"id": cid}, {"ai_remark": text})
    await audit(p, "reportcard.ai_remark", "report_card", cid)
    return {"ai_remark": text}


@router.post("/report-cards/publish")
async def publish(body: PublishIn, p: Principal = Depends(require("reportcards:manage"))):
    r = Repo(p)
    n = 0
    for cid in body.ids:
        card = await r.find_one("report_cards", {"id": cid})
        if not card or card["status"] == "Published":
            continue
        await r.update("report_cards", {"id": cid}, {"status": "Published", "published_at": now_iso(), "published_by": p.name})
        s = await r.find_one("students", {"id": card["student_id"]})
        await notify(p.tenant_id, "result.published", f"Dear Parent, the {card['academic_year']} report card for {card['student_name']} is now available on the parent portal. Regards [SCHOOL_CODE]",
                     student=s, channels=("sms", "email", "in_app"))
        n += 1
    await audit(p, "reportcard.publish", "report_card", ",".join(body.ids[:5]), f"{n} published")
    return {"published": n}


class DsEntry(BaseModel):
    subject_id: str
    date: str = ""
    time: str = ""
    duration_min: int = 0
    room: str = ""


class DatesheetIn(BaseModel):
    entries: List[DsEntry]


async def _enrich_ds(r: Repo, exam):
    subs = {s["id"]: s["name"] for s in await r.find("subjects", {})}
    rows = [{**e, "subject": subs.get(e["subject_id"], "—")} for e in (exam.get("datesheet") or [])]
    rows.sort(key=lambda x: ((x.get("date") or "9999-99-99"), x.get("time") or ""))
    return rows


async def _ensure_grade_access(r: Repo, p: Principal, grade_id):
    if p.is_office or p.has("teacher", "vice_principal", "department_head"):
        return
    kids = await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]}, proj={"current": 1})
    if not any((k.get("current") or {}).get("grade_id") == grade_id for k in kids):
        raise HTTPException(403, "This datesheet is not for your class")


@router.put("/exams/{eid}/datesheet")
async def set_datesheet(eid: str, body: DatesheetIn, p: Principal = Depends(require("exams:manage"))):
    r = Repo(p)
    ex = await r.get("exams", eid)
    valid = {s["id"] for s in await r.find("subjects", {"grade_ids": ex["grade_id"]})}
    ds = []
    for e in body.entries:
        if e.subject_id not in valid:
            raise HTTPException(400, "Subject is not offered in this grade")
        ds.append({"subject_id": e.subject_id, "date": e.date, "time": e.time,
                   "duration_min": int(e.duration_min or 0), "room": (e.room or "").strip()[:40]})
    await r.update("exams", {"id": eid}, {"datesheet": ds})
    await audit(p, "exam.datesheet", "exam", eid, f"{len(ds)} papers")
    return {"ok": True, "entries": await _enrich_ds(r, {**ex, "datesheet": ds})}


@router.get("/exams/{eid}/datesheet")
async def get_datesheet(eid: str, p: Principal = Depends(require("reportcards:view"))):
    r = Repo(p)
    ex = await r.get("exams", eid)
    await _ensure_grade_access(r, p, ex["grade_id"])
    return {"exam": ex, "entries": await _enrich_ds(r, ex)}


@router.get("/datesheets")
async def datesheets(grade_id: Optional[str] = None, p: Principal = Depends(require("reportcards:view"))):
    r = Repo(p)
    f = {"datesheet": {"$exists": True, "$ne": []}}
    office = p.is_office or p.has("teacher", "vice_principal", "department_head")
    kids = []
    if not office:
        kids = await r.find("students", {"$or": [{"parent_user_ids": p.user_id}, {"user_id": p.user_id}]},
                            proj={"current": 1, "id": 1, "name": 1})
        gids = list({(k.get("current") or {}).get("grade_id") for k in kids if k.get("current")})
        if not gids:
            return {"exams": []}
        f["grade_id"] = {"$in": gids}
    elif grade_id:
        f["grade_id"] = grade_id
    exams = await r.find("exams", f, sort=[("start_date", 1)])
    out = []
    for ex in exams:
        row = {**ex, "entries": await _enrich_ds(r, ex)}
        if not office:
            row["students"] = [{"id": k["id"], "name": k["name"]} for k in kids
                               if (k.get("current") or {}).get("grade_id") == ex["grade_id"]]
        out.append(row)
    return {"exams": out}


@router.get("/exams/{eid}/admit-card/{student_id}")
async def admit_card(eid: str, student_id: str, p: Principal = Depends(require("reportcards:view"))):
    r = Repo(p)
    ex = await r.get("exams", eid)
    s = await visible_student(r, p, student_id)
    cur = s.get("current") or {}
    if cur.get("grade_id") != ex["grade_id"]:
        raise HTTPException(400, "This student is not in the exam's grade")
    section = await r.find_one("sections", {"id": cur.get("section_id")}) or {}
    grade = await r.find_one("grades", {"id": cur.get("grade_id")}) or {}
    tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0, "name": 1, "logo": 1, "address": 1, "city": 1,
                                                             "board": 1, "motto": 1, "code": 1, "brand_color": 1}) or {}
    return {"exam": {"id": ex["id"], "name": ex["name"], "type": ex["type"]},
            "entries": await _enrich_ds(r, ex),
            "student": {"name": s["name"], "admission_no": s.get("admission_no", ""), "roll_no": cur.get("roll_no", ""),
                        "grade": grade.get("name", ""), "section": section.get("name", ""),
                        "photo": s.get("photo") or s.get("photo_url") or "", "dob": s.get("dob", ""),
                        "parent_name": s.get("parent_name", "")},
            "institution": tenant}
