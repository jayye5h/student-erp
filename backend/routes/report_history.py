"""Year-on-year report card history for one student (families see published years; staff also see drafts).

The current, unfinished year is computed live from the exams already locked, and marked as in progress.
"""
from fastapi import APIRouter, Depends
from core import require, Principal, Repo, visible_student, db, grade_for, pass_mark, audit
from routes.attendance import attendance_stats

router = APIRouter(tags=["report-history"])


def _board(tenant):
    b = (tenant or {}).get("board") or "CBSE"
    return "CBSE" if b in ("None", "") else b


async def _in_progress(r: Repo, s, ay, board):
    cur = s.get("current") or {}
    if not cur.get("section_id") or not ay:
        return None
    exams = await r.find("exams", {"grade_id": cur["grade_id"], "academic_year_id": ay["id"], "status": "Locked"}, sort=[("start_date", 1)])
    if not exams:
        return None
    subjects = await r.find("subjects", {"grade_ids": cur["grade_id"]}, sort=[("name", 1)])
    mates = await r.find("students", {"current.section_id": cur["section_id"], "status": "Active"}, proj={"id": 1})
    ids = [m["id"] for m in mates] or [s["id"]]
    marks = await r.find("marks", {"exam_id": {"$in": [e["id"] for e in exams]}, "student_id": {"$in": ids}}, limit=20000)
    mk = {(m["student_id"], m["exam_id"], m["subject_id"]): m for m in marks}
    pm = pass_mark(board)

    def card_for(sid):
        rows, pcts = [], []
        for sub in subjects:
            ex_rows, num, den, missing = [], 0.0, 0.0, 0
            for ex in exams:
                m = mk.get((sid, ex["id"], sub["id"]))
                val = (m or {}).get("marks")
                ex_rows.append({"exam": ex["name"], "max": ex["max_marks"], "marks": val, "absent": (m or {}).get("absent", False)})
                if m and (val is not None or m.get("absent")):
                    num += (val or 0) / ex["max_marks"] * (ex.get("weightage") or 1)
                    den += ex.get("weightage") or 1
                else:
                    missing += 1
            pct = round(100 * num / den, 1) if den else None
            g, gp, band = grade_for(board, pct) if pct is not None else ("-", 0, "")
            rows.append({"subject": sub["name"], "subject_id": sub["id"], "exams": ex_rows, "percentage": pct, "grade": g, "grade_point": gp, "band": band,
                         "result": "-" if pct is None else ("Pass" if pct >= pm else "Fail"), "incomplete": missing > 0})
            if pct is not None:
                pcts.append(pct)
        overall = round(sum(pcts) / len(pcts), 1) if pcts else None
        return rows, overall

    overalls = {}
    for sid in ids:
        overalls[sid] = card_for(sid)[1]
    rows, overall = card_for(s["id"])
    if overall is None:
        return None
    ranked = sorted([v for v in overalls.values() if v is not None], reverse=True)
    og, _, oband = grade_for(board, overall)
    sec = await r.find_one("sections", {"id": cur["section_id"]}) or {}
    grade = await r.find_one("grades", {"id": cur["grade_id"]}) or {}
    teacher = await db.users.find_one({"user_id": sec.get("class_teacher_id")}, {"_id": 0, "name": 1}) or {}
    rated = [x for x in rows if x["percentage"] is not None]
    return {"id": None, "in_progress": True, "status": "In progress", "student_id": s["id"], "student_name": s["name"], "admission_no": s.get("admission_no"),
            "dob": s.get("dob"), "parent_name": s.get("parent_name"), "academic_year_id": ay["id"], "academic_year": ay["name"], "grade": grade.get("name", ""),
            "section": sec.get("name", ""), "section_id": sec.get("id"), "roll_no": cur.get("roll_no"), "class_teacher": teacher.get("name", ""),
            "format": board, "board": board, "subjects": rows, "exams_included": [e["name"] for e in exams],
            "overall": {"percentage": overall, "grade": og, "band": oband, "cgpa": round(sum(x["grade_point"] for x in rated) / len(rated), 1) if rated else None,
                        "result": "Pass" if rated and all(x["result"] != "Fail" for x in rated) else "-"},
            "rank": ranked.index(overall) + 1, "class_size": len(ranked), "attendance": await attendance_stats(r, s["id"], ay["id"]),
            "incomplete_subjects": [x["subject"] for x in rows if x["incomplete"]],
            "teacher_remark": "Provisional — based on the exams completed so far this year. The final report card is issued at the end of the year."}


@router.get("/students/{sid}/report-history")
async def report_history(sid: str, p: Principal = Depends(require("reportcards:view"))):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    staff = not p.has("parent", "student") or p.is_office or p.has("teacher")
    tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0, "name": 1, "board": 1, "city": 1, "address": 1, "motto": 1, "type": 1})
    ay = await r.find_one("academic_years", {"is_current": True})
    q = {"student_id": sid} if staff else {"student_id": sid, "status": "Published"}
    cards = await r.find("report_cards", q, limit=50)
    drafts_current = [c for c in cards if c.get("status") != "Published" and ay and c.get("academic_year_id") == ay["id"]]
    cards = [c for c in cards if c not in drafts_current]
    current_pub = ay and any(c.get("academic_year_id") == ay["id"] and c.get("status") == "Published" for c in cards)
    prog = None if current_pub else await _in_progress(r, s, ay, _board(tenant))
    if prog and drafts_current:
        prog["draft_id"] = drafts_current[0]["id"]
    years = sorted(cards, key=lambda c: c.get("academic_year", "")) + ([prog] if prog else [])
    for c in years:
        c["institution"] = {"name": c.get("school") or "Previous school", "board": c.get("board"), "address": c.get("school_city", ""), "motto": ""} if c.get("external") else tenant
    trend = [{"year": c["academic_year"], "class": c.get("grade"), "overall": (c.get("overall") or {}).get("percentage"),
              "attendance": (c.get("attendance") or {}).get("percentage"), "rank": c.get("rank"), "class_size": c.get("class_size"),
              "in_progress": bool(c.get("in_progress")), "subjects": {x["subject"]: x.get("percentage") for x in c.get("subjects", [])}} for c in years]
    if not p.has("parent", "student"):  # staff reads are audited; family self-views are not
        await audit(p, "reportcard.history.view", "student", sid)
    return {"student": {k: s.get(k) for k in ("id", "name", "admission_no", "dob", "parent_name", "admission_date")}, "years": list(reversed(years)), "trend": trend,
            "can_manage": p.can("reportcards:manage")}
