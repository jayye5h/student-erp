"""Complete demo data for every module, for Greenfield (school), Chitkara University (college) and Apex (coaching).

Idempotent: each filler checks what already exists and only tops up what's missing, so it is safe to run on every start-up.
Run manually:  python scripts/seed_complete.py
"""
import asyncio
import os
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import db, new_id, now_iso, hash_password, Principal, render  # noqa: E402

GF, CH, AP = "t_greenfield", "t_chitkara", "t_apex"
TODAY = date.today()
rnd = random.Random(2609)
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def iso_days_ago(n, hour=10):
    return datetime.combine(TODAY - timedelta(days=n), datetime.min.time()).replace(hour=hour, tzinfo=timezone.utc).isoformat()


def school_days(start, end):
    d, out = start, []
    while d <= end:
        if d.weekday() != 6:
            out.append(d)
        d += timedelta(days=1)
    return out


def user_doc(email, name, roles, tid, **extra):
    return {"user_id": new_id("user_"), "email": email, "name": name, "tenant_id": tid, "roles": roles, "active": True,
            "password_hash": hash_password(os.environ.get("DEMO_PASSWORD") or "Demo@1234"), "created_at": now_iso(), **extra}


async def ensure_user(email, name, roles, tid, **extra):
    u = await db.users.find_one({"email": email}, {"_id": 0})
    if u:
        return u
    u = user_doc(email, name, roles, tid, **extra)
    await db.users.insert_one(dict(u))
    u.pop("_id", None)
    return u


def T(tid, **d):
    return {"id": new_id(), "tenant_id": tid, "created_at": now_iso(), **d}


# ---------------------------------------------------------------- Chitkara University (college)

CH_FIRST_M = ["Arjun", "Harjot", "Karan", "Manav", "Rohit", "Gurpreet", "Ishaan", "Jaskaran", "Aditya", "Nikhil", "Pranav", "Sahil", "Tanmay", "Varun", "Yuvraj"]
CH_FIRST_F = ["Simran", "Harleen", "Kritika", "Mehak", "Navneet", "Prabhjot", "Riya", "Sanya", "Tanya", "Avneet", "Bhavya", "Ishita", "Jasleen", "Muskan", "Diya"]
CH_LAST = ["Singh", "Kaur", "Sharma", "Gill", "Sandhu", "Bansal", "Arora", "Malhotra", "Grewal", "Chawla", "Sethi", "Bedi", "Khanna", "Dhillon", "Verma"]


async def build_college():
    if (await db.tenants.find_one({"id": CH})
            and await db.students.find_one({"tenant_id": CH})
            and await db.grades.find_one({"tenant_id": CH})
            and await db.users.find_one({"email": "admin@chitkara.demo"})):
        return False
    # Clean up any partial/interrupted Chitkara seed before rebuilding
    for coll in ("tenants", "campuses", "academic_years", "grades", "sections", "subjects", "assignments",
                 "students", "attendance", "exams", "marks", "report_cards", "leaves", "leads",
                 "principal_messages", "timetable_slots", "homework", "homework_submissions",
                 "diary_entries", "circulars", "notifications"):
        key = "id" if coll == "tenants" else "tenant_id"
        await db[coll].delete_many({key: CH})
    await db.users.delete_many({"$or": [{"tenant_id": CH}, {"email": {"$regex": "@chitkara\\.demo$"}}]})
    r = random.Random(77)
    await db.tenants.insert_one({
        "id": CH, "name": "Chitkara University", "legal_name": "Chitkara Educational Trust (demo)", "registration_no": "PB/UNIV/2010/0417",
        "type": "University", "board": "UGC", "city": "Rajpura", "address": "Chandigarh–Patiala National Highway, Rajpura, Punjab 140401",
        "phone": "+91 1762 507084", "email": "office@chitkara.demo", "website": "chitkara.demo", "motto": "Think. Create. Lead.", "code": "CUPB",
        "status": "Live", "kyc_status": "Verified", "spoc": {"name": "Dr. Harpreet Sandhu", "email": "admin@chitkara.demo", "mobile": "+91 98140 11111"},
        "subscription": ["Admissions", "SIS", "Attendance", "Exams", "Timetable", "Library", "Transport"], "settings": {"attendance_threshold": 75},
        "agreement": {"status": "Signed", "signatory": "Dr. Harpreet Sandhu", "signed_on": "2026-05-15"}, "data_import": "Done", "comm_tested": True,
        "compliance": {"dpdpa": True, "rte": False, "ugc_aicte": True, "notes": "UGC & AICTE approvals on file"}, "created_at": now_iso()})
    users = {
        "admin": user_doc("admin@chitkara.demo", "Dr. Harpreet Sandhu", ["institution_admin"], CH),
        "principal": user_doc("principal@chitkara.demo", "Prof. Anil Bhardwaj", ["principal"], CH),
        "admissions": user_doc("admissions@chitkara.demo", "Komal Grewal", ["admission_staff"], CH),
        "neha": user_doc("teacher@chitkara.demo", "Dr. Neha Arora", ["teacher"], CH),
        "rajiv": user_doc("rajiv.malhotra@chitkara.demo", "Dr. Rajiv Malhotra", ["teacher"], CH),
        "sunil": user_doc("sunil.bedi@chitkara.demo", "Prof. Sunil Bedi", ["teacher"], CH),
        "pooja": user_doc("pooja.sethi@chitkara.demo", "Dr. Pooja Sethi", ["teacher"], CH),
        "amrit": user_doc("amrit.gill@chitkara.demo", "Prof. Amrit Gill", ["teacher"], CH),
        "kavya": user_doc("kavya.chawla@chitkara.demo", "Dr. Kavya Chawla", ["teacher"], CH),
        "nurse": user_doc("health@chitkara.demo", "Sister Jaspreet Kaur", ["health_officer"], CH),
        "librarian": user_doc("library@chitkara.demo", "Manpreet Dhillon", ["librarian"], CH),
        "transport": user_doc("transport@chitkara.demo", "Baljit Singh", ["transport_coordinator"], CH),
        "parent": user_doc("parent@chitkara.demo", "Gurpreet Singh Gill", ["parent"], CH),
        "student": user_doc("student@chitkara.demo", "Simran Kaur Gill", ["student"], CH),
    }
    await db.users.insert_many([dict(u) for u in users.values()])
    camp = T(CH, name="Punjab Campus", address="Rajpura, Punjab", phone="+91 1762 507084")
    ay_prev = T(CH, name="2025-26", start_date="2025-07-15", end_date="2026-06-30", is_current=False)
    ay = T(CH, name="2026-27", start_date="2026-07-15", end_date="2027-06-30", is_current=True, status="Active")
    g1 = T(CH, name="B.Tech CSE Year 1", order=1, band="Undergraduate")
    g2 = T(CH, name="B.Tech CSE Year 2", order=2, band="Undergraduate")
    gb = T(CH, name="BBA Year 1", order=3, band="Undergraduate")
    await db.campuses.insert_one(dict(camp))
    await db.academic_years.insert_many([dict(ay_prev), dict(ay)])
    await db.grades.insert_many([dict(g1), dict(g2), dict(gb)])
    ct = {(g1["id"], "A"): "rajiv", (g2["id"], "A"): "neha", (g2["id"], "B"): "sunil", (gb["id"], "A"): "pooja"}
    sections = {k: T(CH, grade_id=k[0], name=k[1], campus_id=camp["id"], capacity=60, class_teacher_id=users[v]["user_id"]) for k, v in ct.items()}
    await db.sections.insert_many([dict(s) for s in sections.values()])
    tech = [("Data Structures", "CS201", "Core"), ("Database Management Systems", "CS203", "Core"), ("Operating Systems", "CS205", "Core"),
            ("Engineering Mathematics", "MA201", "Core")]
    biz = [("Principles of Management", "BB101", "Core"), ("Business Economics", "BB103", "Core"), ("Financial Accounting", "BB105", "Core"),
           ("Business Statistics", "BB107", "Core")]
    subs = {n: T(CH, name=n, code=c, type=t, grade_ids=[g1["id"], g2["id"]]) for n, c, t in tech}
    subs.update({n: T(CH, name=n, code=c, type=t, grade_ids=[gb["id"]]) for n, c, t in biz})
    subs["Communication Skills"] = T(CH, name="Communication Skills", code="HS101", type="Language", grade_ids=[g1["id"], g2["id"], gb["id"]])
    await db.subjects.insert_many([dict(s) for s in subs.values()])
    teach = {"Data Structures": "neha", "Database Management Systems": "rajiv", "Operating Systems": "sunil", "Engineering Mathematics": "amrit",
             "Principles of Management": "pooja", "Business Economics": "kavya", "Financial Accounting": "pooja", "Business Statistics": "amrit",
             "Communication Skills": "kavya"}
    assigns = [T(CH, section_id=s["id"], subject_id=subs[n]["id"], teacher_id=users[t]["user_id"])
               for s in sections.values() for n, t in teach.items() if s["grade_id"] in subs[n]["grade_ids"]]
    await db.assignments.insert_many([dict(a) for a in assigns])

    docs, used = [], set()
    year_of = {g1["id"]: 1, g2["id"]: 2, gb["id"]: 1}
    for (gid, sn), sec in sections.items():
        for i in range(10):
            while True:
                girl = r.random() < 0.5
                nm = f"{r.choice(CH_FIRST_F if girl else CH_FIRST_M)} {r.choice(CH_LAST)}"
                if nm not in used:
                    used.add(nm)
                    break
            docs.append({"sec": sec, "gid": gid, "name": nm, "gender": "Female" if girl else "Male"})
    # parent with two children: Simran (B.Tech Y2-A) and Arjun (BBA Y1-A)
    i_sim = next(i for i, d in enumerate(docs) if d["gid"] == g2["id"] and d["sec"]["name"] == "A")
    i_arj = next(i for i, d in enumerate(docs) if d["gid"] == gb["id"])
    docs[i_sim].update(name="Simran Kaur Gill", gender="Female")
    docs[i_arj].update(name="Arjun Singh Gill", gender="Male")
    out = []
    for idx, st in enumerate(docs):
        sec, yr = st["sec"], year_of[st["gid"]]
        roll = sum(1 for d in out if d["current"]["section_id"] == sec["id"]) + 1
        cur = {"academic_year_id": ay["id"], "academic_year": ay["name"], "grade_id": sec["grade_id"], "section_id": sec["id"], "roll_no": roll, "status": "Active"}
        enrol = []
        if st["gid"] == g2["id"]:
            enrol.append({"academic_year_id": ay_prev["id"], "academic_year": ay_prev["name"], "grade_id": g1["id"], "section_id": sections[(g1["id"], "A")]["id"],
                          "roll_no": roll, "status": "Promoted"})
        fam = idx in (i_sim, i_arj)
        last = st["name"].split()[-1]
        dob_y = 2026 - 18 - yr
        d = {"id": new_id("stu_"), "tenant_id": CH, "admission_no": f"CUPB/{2027 - yr}/{idx + 1:04d}", "name": st["name"],
             "dob": f"{dob_y}-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}", "gender": st["gender"], "blood_group": r.choice(["A+", "B+", "O+", "AB+", "O-", "B-"]),
             "mother_tongue": r.choice(["Punjabi", "Hindi", "Punjabi", "Haryanvi"]), "nationality": "Indian",
             "parent_name": "Gurpreet Singh Gill" if fam else f"{r.choice(CH_FIRST_M)} {last}", "parent_mobile": "+91 98140 22222" if fam else f"+91 98{r.randint(10000000, 99999999)}",
             "parent_email": "parent@chitkara.demo" if fam else "", "parent_user_ids": [users["parent"]["user_id"]] if fam else [],
             "user_id": users["student"]["user_id"] if idx == i_sim else None, "email": f"{st['name'].split()[0].lower()}.{idx + 1}@chitkara.demo",
             "address": r.choice(["Sector 22, Chandigarh", "Model Town, Patiala", "Phase 7, Mohali", "Rajpura Town", "Zirakpur"]),
             "medical": r.choice(["", "", "", "Mild asthma — carries inhaler", "Allergic to penicillin", "Lactose intolerant"]),
             "emergency_contact": "+91 98140 33333", "status": "Active", "admission_date": f"{2027 - yr}-07-20", "current": cur, "enrolments": enrol + [cur],
             "previous_records": [{"id": new_id(), "school": r.choice(["DAV Public School, Chandigarh", "St. John's High School", "Bhavan Vidyalaya, Panchkula"]),
                                   "board": "CBSE", "academic_year": f"{2026 - yr}-{str(2027 - yr)[2:]}", "grade": "Class 12", "record_type": "Report card",
                                   "source": "Uploaded document", "verification": "Verified", "percentage": round(r.uniform(68, 96), 1),
                                   "details": "Class 12 marksheet verified at admission", "at": now_iso(), "by": "Komal Grewal"}],
             "apaar_id": f"{r.randint(100000000000, 999999999999)}", "house": "",
             "onboarding": [{"item": it, "done": True} for it in ["Pending document uploads", "Health declaration & emergency contact", "Transport opt-in",
                                                                  "Hostel / day-scholar choice", "Portal activation", "Code of conduct acknowledgement"]],
             "created_at": now_iso()}
        out.append(d)
    await db.students.insert_many([dict(d) for d in out])
    await db.counters.update_one({"_id": f"{CH}:admission_no"}, {"$set": {"n": len(out)}}, upsert=True)

    # attendance (current 6 weeks + previous-year block for Year-2 students)
    att = []
    chronic = {out[3]["id"], out[17]["id"]}
    for d in out:
        pa = 0.3 if d["id"] in chronic else 0.06
        for day in school_days(TODAY - timedelta(days=42), TODAY):
            x = r.random()
            att.append({"id": new_id(), "tenant_id": CH, "student_id": d["id"], "date": day.isoformat(), "section_id": d["current"]["section_id"],
                        "status": "Absent" if x < pa else ("Late" if x < pa + 0.04 else "Present"), "academic_year_id": ay["id"],
                        "marked_by": "Seed", "marked_at": now_iso(), "note": ""})
        if len(d["enrolments"]) > 1:
            for day in school_days(date(2026, 2, 2), date(2026, 3, 7)):
                att.append({"id": new_id(), "tenant_id": CH, "student_id": d["id"], "date": day.isoformat(), "section_id": d["enrolments"][0]["section_id"],
                            "status": "Absent" if r.random() < 0.07 else "Present", "academic_year_id": ay_prev["id"], "marked_by": "Seed", "marked_at": now_iso(), "note": ""})
    await db.attendance.insert_many(att)

    # exams + marks
    exams = []
    for g in (g1, g2, gb):
        exams.append(T(CH, name="Internal Assessment 1", type="Unit Test", grade_id=g["id"], academic_year_id=ay["id"], max_marks=20, weightage=1, start_date="2026-08-24", status="Locked"))
        exams.append(T(CH, name="Mid-Semester Exam", type="Mid-Term", grade_id=g["id"], academic_year_id=ay["id"], max_marks=50, weightage=2, start_date="2026-10-05", status="Locked"))
        exams.append(T(CH, name="End-Semester Exam", type="Final", grade_id=g["id"], academic_year_id=ay["id"], max_marks=100, weightage=3,
                       start_date=(TODAY + timedelta(days=24)).isoformat(), status="Open"))
    exams.append(T(CH, name="End-Semester Exam (Even Sem)", type="Final", grade_id=g1["id"], academic_year_id=ay_prev["id"], max_marks=100, weightage=1, start_date="2026-05-11", status="Locked"))
    await db.exams.insert_many([dict(e) for e in exams])
    ability = {d["id"]: r.uniform(0.45, 0.95) for d in out}
    marks = []
    for d in out:
        for ex in exams:
            if ex["status"] != "Locked":
                continue
            if ex["academic_year_id"] == ay["id"]:
                if ex["grade_id"] != d["current"]["grade_id"]:
                    continue
                sec_id = d["current"]["section_id"]
            else:
                if len(d["enrolments"]) < 2:
                    continue
                sec_id = d["enrolments"][0]["section_id"]
            for s in subs.values():
                if ex["grade_id"] not in s["grade_ids"]:
                    continue
                v = max(0, min(1, r.gauss(ability[d["id"]], 0.08)))
                marks.append({"id": new_id(), "tenant_id": CH, "exam_id": ex["id"], "subject_id": s["id"], "student_id": d["id"], "section_id": sec_id,
                              "marks": round(v * ex["max_marks"]), "absent": False, "entered_by": "Seed", "entered_at": now_iso()})
    await db.marks.insert_many(marks)
    from routes.exams import generate, publish, GenerateIn, PublishIn
    admin_p = Principal(users["admin"])
    await generate(GenerateIn(section_id=sections[(g1["id"], "A")]["id"], academic_year_id=ay_prev["id"], format="UGC"), p=admin_p)
    for k in sections:
        await generate(GenerateIn(section_id=sections[k]["id"], academic_year_id=ay["id"], format="UGC"), p=admin_p)
    await db.report_cards.update_many({"tenant_id": CH}, {"$set": {"teacher_remark": "Steady progress across the semester. Keep up the regular lab practice."}})
    pub = [c["id"] for c in await db.report_cards.find({"tenant_id": CH, "$or": [{"academic_year_id": ay_prev["id"]}, {"section_id": {"$in": [sections[(gb["id"], "A")]["id"], sections[(g2["id"], "A")]["id"]]}}]}, {"_id": 0, "id": 1}).to_list(500)]
    await publish(PublishIn(ids=pub), p=admin_p)

    # leaves
    sim, arj = out[i_sim], out[i_arj]
    for s, a, b, status, typ, reason in [(sim, 3, 4, "Pending", "Family emergency", "Cousin's wedding in Ludhiana"), (arj, -12, -11, "Approved", "Medical", "Viral fever — doctor's note attached"),
                                         (sim, -20, -20, "Rejected", "Casual", "Personal work"), (out[5], 1, 1, "Pending", "Casual", "Passport appointment")]:
        await db.leaves.insert_one({"id": new_id(), "tenant_id": CH, "student_id": s["id"], "student_name": s["name"], "section_id": s["current"]["section_id"],
                                    "from_date": (TODAY + timedelta(days=a)).isoformat(), "to_date": (TODAY + timedelta(days=b)).isoformat(), "type": typ, "reason": reason,
                                    "status": status, "applied_by": s["parent_name"], "created_at": iso_days_ago(max(1, -a + 2)),
                                    **({"decided_by": "Dr. Neha Arora", "decided_at": iso_days_ago(max(0, -a))} if status != "Pending" else {})})
        if status == "Approved":
            for k in range(a, b + 1):
                await db.attendance.update_one({"tenant_id": CH, "student_id": s["id"], "date": (TODAY + timedelta(days=k)).isoformat()}, {"$set": {"status": "Leave", "note": "Approved leave"}})

    # admission leads
    stages = ["Enquiry", "Enquiry", "Application", "Documents", "Verification", "Test/Interview", "Offer", "Accepted", "Waitlisted", "Rejected", "Application", "Enquiry"]
    order = ["Enquiry", "Application", "Documents", "Verification", "Test/Interview", "Offer", "Accepted"]
    srcs = ["Website", "Education fair", "Alumni Referral", "Google/Meta Ads", "Walk-in", "Website", "Counsellor", "Social Media", "Phone", "Newspaper", "Website", "Open Day"]
    for i, stg in enumerate(stages):
        girl = i % 2 == 0
        nm = f"{r.choice(CH_FIRST_F if girl else CH_FIRST_M)} {r.choice(CH_LAST)}"
        g = [g1, gb][i % 2]
        upto = order[: order.index(stg) + 1] if stg in order else order[:5] + [stg]
        start = TODAY - timedelta(days=4 * len(upto) + r.randint(0, 5))
        hist = [{"stage": s_, "at": (start + timedelta(days=4 * k)).isoformat() + "T10:00:00+00:00", "by": "Komal Grewal", "note": ""} for k, s_ in enumerate(upto)]
        await db.leads.insert_one({"id": new_id(), "tenant_id": CH, "ref": f"CU-2027-{i + 1:04d}", "student_name": nm, "dob": f"2008-0{r.randint(1, 9)}-1{r.randint(0, 9)}",
                                   "gender": "Female" if girl else "Male", "parent_name": f"{r.choice(CH_FIRST_M)} {nm.split()[1]}", "parent_mobile": f"+91 98{r.randint(10000000, 99999999)}",
                                   "parent_email": "", "grade_id": g["id"], "campus_id": camp["id"], "source": srcs[i], "stage": stg, "stage_history": hist,
                                   "previous_school": {"school": r.choice(["DAV Public School", "Sacred Heart Sr. Sec. School", "Delhi Public School, Patiala"]), "board": "CBSE", "last_class": "Class 12", "reason": "Higher studies"},
                                   "documents": [{"name": dn, "status": r.choice(["Pending", "Submitted", "Verified"])} for dn in ["Class 10 marksheet", "Class 12 marksheet", "Photograph", "ID proof", "Migration certificate"]],
                                   "test_score": r.randint(55, 95) if (stg not in order or order.index(stg) >= 4) else None, "interview_score": None,
                                   "remarks": [], "ai_score": None, "assigned_to": "Komal Grewal", "medical": "", "created_at": hist[0]["at"]})
    await db.counters.update_one({"_id": f"{CH}:lead_ref"}, {"$set": {"n": len(stages)}}, upsert=True)
    await db.principal_messages.insert_one({"id": new_id(), "tenant_id": CH, "title": "Welcome to the odd semester", "body": "Dear students and parents, the odd semester is well under way. Mid-semester results are now on the portal; End-semester exams begin next month — please check the datesheet.",
                                            "audio_url": "", "video_url": "", "audience": "all", "target_ids": [], "author": "Prof. Anil Bhardwaj", "published_at": now_iso(), "created_at": now_iso()})
    print("Chitkara University created:", len(out), "students")
    return True


# ---------------------------------------------------------------- timetable (generic)

async def gen_timetable(tid):
    if await db.timetable_slots.find_one({"tenant_id": tid}):
        return
    from routes.timetable import DEFAULT
    secs = await db.sections.find({"tenant_id": tid}, {"_id": 0}).to_list(100)
    if not secs:
        return
    grades = {g["id"]: g["name"] for g in await db.grades.find({"tenant_id": tid}, {"_id": 0}).to_list(50)}
    assigns = await db.assignments.find({"tenant_id": tid}, {"_id": 0}).to_list(500)
    periods = [x["id"] for x in DEFAULT["periods"] if x["type"] == "class"]
    busy, docs, load = set(), [], {}
    rr = random.Random(9)
    for sec in secs:
        mine = [a for a in assigns if a["section_id"] == sec["id"]]
        for d in DEFAULT["days"]:
            order = mine[:]
            rr.shuffle(order)
            k = 0
            for pid in periods:
                placed = None
                for _ in range(len(order)):
                    a = order[k % len(order)]
                    k += 1
                    if (a["teacher_id"], d, pid) not in busy and load.get((a["teacher_id"], d), 0) < 7:
                        placed = a
                        break
                doc = {"id": new_id(), "tenant_id": tid, "section_id": sec["id"], "day": d, "period_id": pid,
                       "room": f"{'LT' if tid == CH else 'R'}-{(grades.get(sec['grade_id'], '')[-1:] or '1')}{sec['name']}", "updated_by": "Seed", "updated_at": now_iso()}
                if placed:
                    busy.add((placed["teacher_id"], d, pid))
                    load[(placed["teacher_id"], d)] = load.get((placed["teacher_id"], d), 0) + 1
                    doc.update({"subject_id": placed["subject_id"], "teacher_id": placed["teacher_id"], "label": None})
                else:
                    doc.update({"subject_id": None, "teacher_id": None, "label": rr.choice(["Library", "Lab", "Mentoring", "Sports"] if tid == CH else ["Library", "Games", "Art & Craft", "Music"])})
                docs.append(doc)
    await db.timetable_slots.insert_many(docs)


# ---------------------------------------------------------------- per-tenant gap filling (section-based institutions)

async def ctx(tid):
    t = await db.tenants.find_one({"id": tid}, {"_id": 0})
    if not t:
        return None
    c = {"t": t, "tid": tid}
    c["ay"] = await db.academic_years.find_one({"tenant_id": tid, "is_current": True}, {"_id": 0})
    c["sections"] = await db.sections.find({"tenant_id": tid}, {"_id": 0}).to_list(200)
    c["grades"] = {g["id"]: g for g in await db.grades.find({"tenant_id": tid}, {"_id": 0}).to_list(50)}
    c["subjects"] = await db.subjects.find({"tenant_id": tid}, {"_id": 0}).to_list(100)
    c["assign"] = await db.assignments.find({"tenant_id": tid}, {"_id": 0}).to_list(500)
    c["students"] = await db.students.find({"tenant_id": tid, "status": "Active"}, {"_id": 0}).to_list(2000)
    c["users"] = await db.users.find({"tenant_id": tid}, {"_id": 0, "password_hash": 0}).to_list(500)
    c["uname"] = {u["user_id"]: u["name"] for u in c["users"]}
    c["admin"] = next((u for u in c["users"] if "institution_admin" in (u.get("roles") or []) and not u.get("platform_role")), None) or \
        next((u for u in c["users"] if "institution_admin" in (u.get("roles") or [])), None)
    c["principal"] = next((u for u in c["users"] if "principal" in (u.get("roles") or [])), c["admin"])
    c["nurse"] = next((u for u in c["users"] if "health_officer" in (u.get("roles") or [])), None)
    c["family"] = [s for s in c["students"] if s.get("parent_user_ids") or s.get("user_id")]
    c["sec_name"] = {s["id"]: f"{c['grades'].get(s['grade_id'], {}).get('name', '')}-{s['name']}" for s in c["sections"]}
    return c


async def fill_datesheets(c):
    n = 0
    for ex in await db.exams.find({"tenant_id": c["tid"]}, {"_id": 0}).to_list(200):
        if ex.get("datesheet"):
            continue
        subs = sorted([s for s in c["subjects"] if ex["grade_id"] in s.get("grade_ids", [])], key=lambda s: s["name"])
        d = date.fromisoformat(ex.get("start_date") or TODAY.isoformat())
        rows = []
        long = (ex.get("max_marks") or 0) >= 50
        for i, s in enumerate(subs):
            while d.weekday() == 6:
                d += timedelta(days=1)
            rows.append({"subject_id": s["id"], "date": d.isoformat(), "time": "09:30" if long else "10:00", "duration_min": 180 if long else 60,
                         "room": f"Hall {chr(65 + i % 3)}" if long else "Own classroom"})
            d += timedelta(days=2 if long else 1)
        await db.exams.update_one({"tenant_id": c["tid"], "id": ex["id"]}, {"$set": {"datesheet": rows, "datesheet_updated_by": "Seed", "datesheet_updated_at": now_iso()}})
        n += 1
    return n


UNIT_BANK = {
    "Mathematics": [("Real Numbers & Polynomials", ["Euclid's division lemma", "Zeroes of a polynomial", "Division algorithm"]),
                    ("Linear Equations", ["Graphical method", "Substitution & elimination", "Word problems"]), ("Trigonometry", ["Ratios", "Identities", "Heights & distances"])],
    "Science": [("Chemical Reactions", ["Types of reactions", "Balancing equations", "Oxidation & reduction"]), ("Light", ["Reflection", "Refraction", "Lenses"]),
                ("Life Processes", ["Nutrition", "Respiration", "Transportation"])],
    "English": [("Prose", ["A Letter to God", "Nelson Mandela", "Two Stories about Flying"]), ("Poetry", ["Dust of Snow", "Fire and Ice", "A Tiger in the Zoo"]),
                ("Writing skills", ["Formal letter", "Analytical paragraph", "Story writing"])],
    "Hindi": [("गद्य खंड", ["पाठ 1", "पाठ 2", "पाठ 3"]), ("काव्य खंड", ["कविता 1", "कविता 2", "कविता 3"]), ("व्याकरण", ["संधि", "समास", "मुहावरे"])],
    "Social Science": [("History: Nationalism", ["Rise of nationalism in Europe", "Nationalism in India", "Making of a global world"]),
                       ("Geography: Resources", ["Resource planning", "Water resources", "Agriculture"]), ("Civics: Democracy", ["Power sharing", "Federalism", "Political parties"])],
    "Data Structures": [("Arrays & Linked Lists", ["Array operations", "Singly linked list", "Doubly linked list"]), ("Stacks & Queues", ["Stack ADT", "Queue & circular queue", "Applications"]),
                        ("Trees", ["Binary trees", "BST", "AVL trees"])],
    "Database Management Systems": [("ER Modelling", ["Entities & relationships", "Cardinality", "ER to relational"]), ("SQL", ["DDL & DML", "Joins", "Sub-queries"]),
                                    ("Normalisation", ["1NF-3NF", "BCNF", "Decomposition"])],
    "Operating Systems": [("Processes", ["Process states", "Scheduling", "Threads"]), ("Synchronisation", ["Critical section", "Semaphores", "Deadlocks"]),
                          ("Memory", ["Paging", "Segmentation", "Virtual memory"])],
    "Engineering Mathematics": [("Linear Algebra", ["Matrices", "Eigenvalues", "Rank"]), ("Calculus", ["Partial derivatives", "Multiple integrals", "Vector calculus"]),
                                ("Probability", ["Random variables", "Distributions", "Bayes theorem"])],
}


async def fill_syllabus(c):
    if await db.syllabus_units.find_one({"tenant_id": c["tid"]}):
        return 0
    docs = []
    for g in c["grades"].values():
        for s in c["subjects"]:
            if g["id"] not in s.get("grade_ids", []):
                continue
            bank = UNIT_BANK.get(s["name"]) or [(f"{s['name']} — Unit {k}", [f"Topic {k}.{j}" for j in (1, 2, 3)]) for k in (1, 2, 3)]
            for i, (title, topics) in enumerate(bank):
                base = TODAY - timedelta(days=70 - i * 35)
                tps = []
                for j, tt in enumerate(topics):
                    pd = base + timedelta(days=j * 10)
                    st = "Completed" if pd < TODAY - timedelta(days=5) else ("In Progress" if pd <= TODAY + timedelta(days=5) else "Planned")
                    tps.append({"id": f"tp{j}", "title": tt, "planned_date": pd.isoformat(), "status": st})
                ustat = "Completed" if all(t["status"] == "Completed" for t in tps) else ("In Progress" if any(t["status"] != "Planned" for t in tps) else "Planned")
                docs.append(T(c["tid"], grade_id=g["id"], subject_id=s["id"], academic_year_id=(c["ay"] or {}).get("id", ""), title=title,
                              description=f"{s['name']}: {title}", topics=tps, status=ustat, order=i))
    if docs:
        await db.syllabus_units.insert_many(docs)
    return len(docs)


async def fill_online_classes(c):
    if await db.online_classes.find_one({"tenant_id": c["tid"]}):
        return 0
    docs = []
    fam_secs = {s["current"]["section_id"] for s in c["family"] if s.get("current")}
    secs = [s for s in c["sections"] if s["id"] in fam_secs] + [s for s in c["sections"] if s["id"] not in fam_secs][:2]
    for sec in secs:
        mine = [a for a in c["assign"] if a["section_id"] == sec["id"]][:4]
        sname = {s["id"]: s["name"] for s in c["subjects"]}
        for k, a in enumerate(mine):
            offset = [-6, -2, 1, 3][k]
            start = datetime.combine(TODAY + timedelta(days=offset), datetime.min.time()).replace(hour=16 + k % 2)
            past = offset < 0
            roster = [s["id"] for s in c["students"] if (s.get("current") or {}).get("section_id") == sec["id"]]
            docs.append(T(c["tid"], section_id=sec["id"], subject_id=a["subject_id"], title=f"{sname.get(a['subject_id'], 'Subject')} — {'revision' if past else 'doubt-clearing'} session",
                          start_at=start.strftime("%Y-%m-%dT%H:%M"), duration_min=45, provider=["Google Meet", "Zoom", "Microsoft Teams"][k % 3],
                          meeting_link=f"https://meet.google.com/{new_id()[:3]}-{new_id()[:4]}-{new_id()[:3]}", teacher_id=a["teacher_id"], teacher=c["uname"].get(a["teacher_id"], "Teacher"),
                          attendance=[x for x in roster if rnd.random() < 0.8] if past else [], recording_status="Available" if past else "Not available",
                          recording_url="https://drive.google.com/file/d/demo-recording/view" if past else ""))
    if docs:
        await db.online_classes.insert_many(docs)
    return len(docs)


async def fill_substitutions(c):
    if await db.substitutions.find_one({"tenant_id": c["tid"]}):
        return 0
    teachers = [u for u in c["users"] if "teacher" in (u.get("roles") or [])]
    n = 0
    for off in (0, 1, -3):
        d = TODAY + timedelta(days=off)
        if d.weekday() == 6:
            d += timedelta(days=1)
        dk = DAYS[d.weekday()]
        slots = await db.timetable_slots.find({"tenant_id": c["tid"], "day": dk, "teacher_id": {"$ne": None}}, {"_id": 0}).to_list(500)
        if not slots:
            continue
        busy = {s["teacher_id"] for s in slots}
        for slot in slots[:2]:
            busy_now = {s["teacher_id"] for s in slots if s["period_id"] == slot["period_id"]}
            free = [t for t in teachers if t["user_id"] not in busy_now]
            if not free:
                continue
            sub = free[n % len(free)]
            await db.substitutions.insert_one(T(c["tid"], date=d.isoformat(), section_id=slot["section_id"], period_id=slot["period_id"], substitute_teacher_id=sub["user_id"],
                                                reason=["Teacher on leave", "Attending workshop", "Exam duty"][n % 3], original_teacher_id=slot["teacher_id"],
                                                subject_id=slot.get("subject_id"), created_by=(c["principal"] or {}).get("name", "Admin")))
            n += 1
        del busy
    return n


async def fill_staff(c):
    staff = [u for u in c["users"] if set(u.get("roles") or []) - {"parent", "student", "alumni"} and not u.get("platform_role")]
    n = 0
    if not await db.staff_attendance.find_one({"tenant_id": c["tid"]}):
        docs = []
        for d in school_days(TODAY - timedelta(days=28), TODAY - timedelta(days=1)):
            for u in staff:
                x = rnd.random()
                docs.append(T(c["tid"], user_id=u["user_id"], date=d.isoformat(), status="Absent" if x < 0.03 else ("Half-Day" if x < 0.06 else "Present"),
                              note="", name=u["name"], marked_by=(c["admin"] or {}).get("name", "Admin"), marked_at=now_iso()))
        await db.staff_attendance.insert_many(docs)
        n += len(docs)
    if not await db.staff_leaves.find_one({"tenant_id": c["tid"]}):
        rows = [(1, 2, "Casual", "Pending", "Family function"), (-9, -8, "Sick", "Approved", "Fever"), (5, 5, "Duty", "Pending", "Board exam evaluation duty"),
                (-15, -15, "Casual", "Rejected", "Personal work — clashes with PTM"), (8, 10, "Earned", "Pending", "Hometown visit")]
        for i, (a, b, typ, st, reason) in enumerate(rows):
            u = staff[(i * 3 + 2) % len(staff)]
            fd, td = TODAY + timedelta(days=a), TODAY + timedelta(days=b)
            lv = T(c["tid"], user_id=u["user_id"], name=u["name"], from_date=fd.isoformat(), to_date=td.isoformat(), days=(td - fd).days + 1, type=typ, reason=reason,
                   status=st, applied_at=iso_days_ago(max(1, -a + 3)), **({"decided_by": (c["principal"] or {}).get("name"), "remarks": "", "decided_at": iso_days_ago(max(0, -a))} if st != "Pending" else {}))
            await db.staff_leaves.insert_one(lv)
            if st == "Approved":
                d = fd
                while d <= td:
                    await db.staff_attendance.update_one({"tenant_id": c["tid"], "user_id": u["user_id"], "date": d.isoformat()},
                                                         {"$set": {"status": "On Leave", "note": f"{typ} leave", "name": u["name"]}, "$setOnInsert": {"id": new_id()}}, upsert=True)
                    d += timedelta(days=1)
            n += 1
    return n


async def fill_period_attendance(c):
    if await db.period_attendance.find_one({"tenant_id": c["tid"]}):
        return 0
    docs = []
    fam_secs = {s["current"]["section_id"] for s in c["family"] if s.get("current")}
    for sec in [s for s in c["sections"] if s["id"] in fam_secs]:
        roster = [s for s in c["students"] if (s.get("current") or {}).get("section_id") == sec["id"]]
        for d in school_days(TODAY - timedelta(days=14), TODAY - timedelta(days=1)):
            for slot in await db.timetable_slots.find({"tenant_id": c["tid"], "section_id": sec["id"], "day": DAYS[d.weekday()], "subject_id": {"$ne": None}}, {"_id": 0}).to_list(20):
                for s in roster:
                    x = rnd.random()
                    docs.append(T(c["tid"], student_id=s["id"], date=d.isoformat(), period_id=slot["period_id"], status="Absent" if x < 0.06 else ("Late" if x < 0.09 else "Present"),
                                  section_id=sec["id"], subject_id=slot["subject_id"], marked_by=c["uname"].get(slot["teacher_id"], "Teacher"), marked_at=now_iso()))
    if docs:
        await db.period_attendance.insert_many(docs)
    return len(docs)


async def fill_chronic(c):
    """Make sure the chronic-absentee alert has real cases (3 non-family students below threshold)."""
    th = (c["t"].get("settings") or {}).get("attendance_threshold", 75)
    pool = [s for s in c["students"] if s not in c["family"] and s.get("current")]
    have = 0
    for s in pool:
        tot = await db.attendance.count_documents({"tenant_id": c["tid"], "student_id": s["id"], "academic_year_id": c["ay"]["id"]})
        pres = await db.attendance.count_documents({"tenant_id": c["tid"], "student_id": s["id"], "academic_year_id": c["ay"]["id"], "status": {"$in": ["Present", "Late", "Leave"]}})
        if tot and 100 * pres / tot < th:
            have += 1
    for s in pool[5:5 + max(0, 3 - have) * 7:7]:
        recs = await db.attendance.find({"tenant_id": c["tid"], "student_id": s["id"], "academic_year_id": c["ay"]["id"]}, {"_id": 0, "id": 1, "date": 1}).sort("date", -1).to_list(100)
        for i, a in enumerate(recs):
            if i < 3 or rnd.random() < 0.3:
                await db.attendance.update_one({"tenant_id": c["tid"], "id": a["id"]}, {"$set": {"status": "Absent"}})
    return max(0, 3 - have)


VACCINES = [("BCG", "Birth dose"), ("Hepatitis B", "3 doses"), ("OPV / IPV", "Booster"), ("DPT", "Booster 2"), ("MMR", "2nd dose"), ("Typhoid conjugate", "1 dose"),
            ("Varicella", "2nd dose"), ("Tdap", "Adolescent booster"), ("HPV", "Dose 1")]
COMPLAINTS = [("Headache", "Rest in sick room, water", "Rested & returned", None), ("Stomach ache", "Rest, ORS given", "Rested & returned", None),
              ("Fever", "Temperature checked, cold compress; parent called", "Picked up by parent", 101.4), ("Minor cut on knee (playground)", "Cleaned with antiseptic, band-aid applied", "Returned to class", None),
              ("Nausea", "Rest, observed for 30 min", "Rested & returned", 98.9), ("Nose bleed", "Head forward, pressure applied", "Returned to class", None),
              ("Sprained ankle (sports)", "Ice pack, crepe bandage; advised X-ray", "Sent home", None), ("Eye irritation", "Eyes rinsed with clean water", "Returned to class", None),
              ("Cold & cough", "Warm water, steam advice", "Returned to class", 99.2), ("Breathlessness (asthma)", "Inhaler used under supervision, observed", "Rested & returned", None),
              ("High fever", "Paracetamol with consent, parent called", "Sent home", 102.6), ("Fall from stairs — swelling on wrist", "First aid, ice pack, referred for X-ray", "Referred to hospital", None)]


async def fill_health(c):
    tid = c["tid"]
    if await db.health_visits.find_one({"tenant_id": tid}):
        return 0
    nurse = (c["nurse"] or c["principal"] or {}).get("name", "School Nurse")
    studs = c["students"]
    fam_ids = {s["id"] for s in c["family"]}
    al, ck, vx, vs, md, gr = [], [], [], [], [], []
    last_growth = {}
    for x in await db.health_records.find({"tenant_id": tid}, {"_id": 0, "student_id": 1, "height_cm": 1, "weight_kg": 1, "date": 1}).sort("date", 1).to_list(10000):
        last_growth[x["student_id"]] = x
    has_growth = set(last_growth)
    ay = (c["ay"] or {}).get("name", "")
    for i, s in enumerate(studs):
        med = (s.get("medical") or "").lower()
        if "peanut" in med:
            al.append(T(tid, student_id=s["id"], allergen="Peanuts", type="Food", severity="Severe", severity_rank=2, reaction="Hives, swelling of lips, breathing difficulty",
                        action_plan="Epinephrine auto-injector in nurse's room. Call parent and ambulance immediately.", status="Verified", reported_by=s.get("parent_name") or "Parent",
                        reported_by_role="parent", verified_by=nurse, verified_at=now_iso()))
        if "penicillin" in med:
            al.append(T(tid, student_id=s["id"], allergen="Penicillin", type="Medicine", severity="Severe", severity_rank=2, reaction="Rash and swelling",
                        action_plan="Never administer penicillin-group antibiotics. Inform any treating doctor.", status="Verified", reported_by=nurse, reported_by_role="staff", verified_by=nurse, verified_at=now_iso()))
        if "lactose" in med:
            al.append(T(tid, student_id=s["id"], allergen="Milk / lactose", type="Food", severity="Mild", severity_rank=0, reaction="Bloating, stomach cramps",
                        action_plan="Avoid dairy in canteen meals.", status="Verified", reported_by=nurse, reported_by_role="staff", verified_by=nurse, verified_at=now_iso()))
        if "asthma" in med:
            al.append(T(tid, student_id=s["id"], allergen="Dust & pollen", type="Environmental", severity="Moderate", severity_rank=1, reaction="Wheezing, asthma flare-up",
                        action_plan="Inhaler kept in school bag; use before PE if needed.", status="Verified", reported_by=nurse, reported_by_role="staff", verified_by=nurse, verified_at=now_iso()))
        if i % 9 == 4:
            al.append(T(tid, student_id=s["id"], allergen=rnd.choice(["Dust mites", "Bee stings", "Seafood", "Eggs"]), type=rnd.choice(["Environmental", "Insect", "Food"]),
                        severity="Mild", severity_rank=0, reaction="Sneezing / itching", action_plan="Antihistamine as per parent instructions.", status="Verified",
                        reported_by=nurse, reported_by_role="staff", verified_by=nurse, verified_at=now_iso()))
        # check-ups
        dob_y = int((s.get("dob") or "2012")[:4])
        age = TODAY.year - dob_y
        prev = last_growth.get(s["id"])
        if prev:  # continue the student's own growth curve
            h = round(prev["height_cm"] + (rnd.uniform(0.8, 3.0) if age < 17 else rnd.uniform(0, 0.5)), 1)
            w = round(prev["weight_kg"] + rnd.uniform(0.2, 1.8), 1)
        else:
            h = round(min(178, 100 + age * 5.2) + rnd.uniform(-4, 4), 1) if age < 17 else round(rnd.uniform(152, 182), 1)
            w = round(min(72, 14 + age * 2.6) + rnd.uniform(-3, 3), 1) if age < 17 else round(rnd.uniform(46, 78), 1)
        bmi = round(w / ((h / 100) ** 2), 1)
        cdate = (TODAY - timedelta(days=60 + i % 20)).isoformat()
        vl, vr = rnd.choice([("6/6", "6/6"), ("6/6", "6/6"), ("6/9", "6/6"), ("6/12", "6/9")])
        find = "Vision below normal — refer to ophthalmologist" if vl == "6/12" else ("Mild dental caries" if i % 7 == 0 else "Healthy; no concerns")
        ck.append(T(tid, student_id=s["id"], date=cdate, type="Annual", height_cm=h, weight_kg=w, bmi=bmi, vision_left=vl, vision_right=vr,
                    dental="Caries in 1 molar" if i % 7 == 0 else "Healthy", hearing="Normal", bp="110/70" if age < 17 else "118/76", pulse=rnd.randint(70, 92),
                    doctor="Dr. S. Kulkarni (visiting)" if tid == GF else "Dr. R. Bains (campus clinic)", findings=find,
                    recommendations="Eye test & spectacles" if vl == "6/12" else ("Dentist visit within a month" if i % 7 == 0 else ""), academic_year=ay, recorded_by=nurse))
        if i % 4 == 0:
            ck.append(T(tid, student_id=s["id"], date=(TODAY - timedelta(days=25 + i % 10)).isoformat(), type="Dental", height_cm=None, weight_kg=None, bmi=None,
                        vision_left="", vision_right="", dental=rnd.choice(["Healthy", "Plaque — brushing advice", "Braces recommended"]), hearing="", bp="", pulse=None,
                        doctor="Dr. A. Mehra (dental camp)", findings="School dental camp screening", recommendations="", academic_year=ay, recorded_by=nurse))
        if s["id"] not in has_growth:
            for k in (2, 1):
                gh = round(h - k * (rnd.uniform(4, 6) if age < 17 else rnd.uniform(0.3, 1.2)), 1)
                gw = round(w - k * (rnd.uniform(2, 3.5) if age < 17 else rnd.uniform(0.5, 2)), 1)
                gr.append(T(tid, student_id=s["id"], date=f"{TODAY.year - k}-07-1{k}", height_cm=gh, weight_kg=gw, bmi=round(gw / ((gh / 100) ** 2), 1), vision="6/6",
                            notes="Annual check-up", academic_year=f"{TODAY.year - k}-{str(TODAY.year - k + 1)[2:]}", recorded_by=nurse))
        gr.append(T(tid, student_id=s["id"], date=cdate, height_cm=h, weight_kg=w, bmi=bmi, vision=f"{vl}/{vr}", notes="Annual check-up", academic_year=ay, recorded_by=nurse))
        # vaccinations
        given = VACCINES[:5] if age < 16 else VACCINES[:6]
        for v, dose in given:
            vx.append(T(tid, student_id=s["id"], vaccine=v, dose=dose, date_given=f"{dob_y + rnd.choice([0, 1, 5])}-0{rnd.randint(1, 9)}-1{rnd.randint(0, 9)}", due_date="",
                        status="Given", given_at="As per parent's vaccination card", notes="Verified from card", recorded_by=nurse))
        if i % 3 == 0 or s["id"] in fam_ids:
            v, dose = VACCINES[6 + i % 3]
            due = TODAY + timedelta(days=rnd.choice([-20, 10, 25]))
            vx.append(T(tid, student_id=s["id"], vaccine=v, dose=dose, date_given="", due_date=due.isoformat(), status="Overdue" if due < TODAY else "Due",
                        given_at="", notes="Reminder sent to parent", recorded_by=nurse))
    # sick-room visits: ~1 per day over 30 days + family kids
    pool = [s for s in studs if s["id"] not in fam_ids]
    visit_days = [TODAY - timedelta(days=k) for k in range(0, 30) if (TODAY - timedelta(days=k)).weekday() != 6]
    plan = [(d, pool[(j * 7) % len(pool)], COMPLAINTS[j % len(COMPLAINTS)]) for j, d in enumerate(visit_days)]
    plan += [(TODAY - timedelta(days=k), pool[(k * 3 + 1) % len(pool)], COMPLAINTS[(k + 4) % len(COMPLAINTS)]) for k in (0, 1, 2)]
    for j, s in enumerate(c["family"]):
        plan.append((TODAY - timedelta(days=1 + j), s, COMPLAINTS[0 if j % 2 == 0 else 3]))
        plan.append((TODAY - timedelta(days=15 + j * 3), s, COMPLAINTS[2 if j % 2 == 0 else 8]))
    for d, s, (comp, treat, outcome, temp) in plan:
        if d.weekday() == 6:
            d -= timedelta(days=1)
        tin = f"{rnd.randint(8, 13):02d}:{rnd.choice(['05', '20', '35', '50'])}"
        tout = f"{min(int(tin[:2]) + 1, 14):02d}:{tin[3:]}"
        v = T(tid, date=d.isoformat(), time_in=tin, time_out=tout, complaint=comp, temperature_f=temp, treatment=treat, outcome=outcome, notes="",
              student_id=s["id"], student_name=s["name"], section_id=(s.get("current") or {}).get("section_id"), recorded_by=nurse, parent_notified=True)
        vs.append(v)
        if "Paracetamol" in treat or comp in ("Headache", "Fever", "Cold & cough"):
            md.append(T(tid, student_id=s["id"], date=d.isoformat(), time=tin, medicine="Paracetamol 500 mg" if (TODAY.year - int((s.get("dob") or "2012")[:4])) >= 12 else "Paracetamol syrup",
                        dose="1 tablet" if (TODAY.year - int((s.get("dob") or "2012")[:4])) >= 12 else "5 ml", reason=comp, parent_consent="Yes - consent form on file",
                        visit_id=v["id"], notes="", given_by=nurse))
        if "asthma" in comp:
            md.append(T(tid, student_id=s["id"], date=d.isoformat(), time=tin, medicine="Salbutamol inhaler (own)", dose="2 puffs", reason="Asthma flare-up",
                        parent_consent="Yes - by phone", visit_id=v["id"], notes="Student's own inhaler", given_by=nurse))
    # parent-reported, still unverified allergy for a family kid
    if c["family"]:
        k = c["family"][0]
        al.append(T(tid, student_id=k["id"], allergen="Strawberries", type="Food", severity="Mild", severity_rank=0, reaction="Itchy rash around mouth",
                    action_plan="Avoid; antihistamine if needed", status="Unverified", reported_by=k.get("parent_name") or "Parent", reported_by_role="parent",
                    reported_by_user_id=(k.get("parent_user_ids") or [""])[0]))
    for coll, docs in (("health_allergies", al), ("health_checkups", ck), ("health_vaccinations", vx), ("health_visits", vs), ("health_medicines", md), ("health_records", gr)):
        if docs:
            await db[coll].insert_many(docs)
    # in-app / sms / email log for the family kids' visits
    notes = []
    for v in vs:
        if v["student_id"] not in fam_ids:
            continue
        s = next(x for x in c["family"] if x["id"] == v["student_id"])
        msg = f"Health room: {s['name']} visited the school nurse at {v['time_in']} on {v['date']} for {v['complaint']}. Outcome: {v['outcome']}."
        for ch, to, st in (("in_app", s.get("parent_name"), "Delivered"), ("sms", s.get("parent_mobile"), "Logged (not sent)"),
                           ("email", s.get("parent_email"), "Skipped")):
            notes.append(T(tid, channel=ch, event="health.visit", to=to or "", student_id=s["id"], student_name=s["name"], message=msg, status=st,
                           **({"error": "Demo address — add a real parent email to receive it"} if ch == "email" else {}), created_at=f"{v['date']}T{v['time_in']}:00+00:00"))
    if notes:
        await db.notifications.insert_many(notes)
    return len(vs)


async def fill_family_extras(c):
    """Leaves, homework, diary, library, transport, forms, helpdesk, certificates, birthdays, achievements for every linked child."""
    tid, n = c["tid"], 0
    admin = c["admin"] or {}
    for s in c["family"]:
        sec_id = (s.get("current") or {}).get("section_id")
        ct = c["uname"].get(next((x.get("class_teacher_id") for x in c["sections"] if x["id"] == sec_id), None), "Class Teacher")
        have = {lv["status"] for lv in await db.leaves.find({"tenant_id": tid, "student_id": s["id"]}, {"_id": 0, "status": 1}).to_list(50)}
        for a, b, typ, st, reason in [(5, 6, "Casual", "Pending", "Family function out of town"), (-18, -17, "Medical", "Approved", "Viral fever"),
                                      (-30, -30, "Casual", "Rejected", "Personal — falls on unit-test day")]:
            if st in have:
                continue
            fd, td = TODAY + timedelta(days=a), TODAY + timedelta(days=b)
            await db.leaves.insert_one(T(tid, student_id=s["id"], student_name=s["name"], section_id=sec_id, from_date=fd.isoformat(), to_date=td.isoformat(), type=typ,
                                         reason=reason, status=st, applied_by=s.get("parent_name"), created_at=iso_days_ago(max(1, -a + 2)),
                                         **({"decided_by": ct, "decided_at": iso_days_ago(max(0, -a))} if st != "Pending" else {})))
            if st == "Approved":
                d = fd
                while d <= td:
                    await db.attendance.update_one({"tenant_id": tid, "student_id": s["id"], "date": d.isoformat()}, {"$set": {"status": "Leave", "note": "Approved leave"}})
                    d += timedelta(days=1)
            n += 1
        # homework in the child's section
        if sec_id and not await db.homework.find_one({"tenant_id": tid, "section_id": sec_id}):
            for k, a in enumerate([x for x in c["assign"] if x["section_id"] == sec_id][:3]):
                subj = next((x["name"] for x in c["subjects"] if x["id"] == a["subject_id"]), "Subject")
                due = TODAY + timedelta(days=[-2, 2, 5][k])
                hid = new_id()
                await db.homework.insert_one(T(tid, id=hid, section_id=sec_id, grade_id=(s.get("current") or {}).get("grade_id"), subject_id=a["subject_id"],
                                               title=f"{subj}: practice assignment {k + 1}", description="Complete the exercises discussed in class and submit before the due date.",
                                               due_date=due.isoformat(), max_marks=20, attachments=[], recurring="None", status="Open", teacher_id=a["teacher_id"],
                                               teacher=c["uname"].get(a["teacher_id"], "Teacher"), created_at=iso_days_ago(4 - k)))
                if k == 0:
                    await db.homework_submissions.insert_one(T(tid, homework_id=hid, student_id=s["id"], student_name=s["name"], section_id=sec_id, text="Submitted the solved sheet.",
                                                               link="", attachments=[], submitted_at=iso_days_ago(2), status="Evaluated", late=False, submitted_by=s.get("parent_name") or s["name"],
                                                               marks=17, comments="Well done — neat and complete.", evaluated_by=c["uname"].get(a["teacher_id"], "Teacher"), evaluated_at=iso_days_ago(1)))
                n += 1
        if sec_id and not await db.diary_entries.find_one({"tenant_id": tid, "section_id": sec_id}):
            for k, (cat, title, content) in enumerate([("Homework summary", "Today's homework", "Practice assignment 1 due on Friday."),
                                                      ("Reminder", "Parent-teacher meeting", "PTM this Saturday at 10 AM. Please confirm attendance."),
                                                      ("Teacher remark", "Great participation", "The class did very well in today's group activity.")]):
                await db.diary_entries.insert_one(T(tid, section_id=sec_id, grade_id=(s.get("current") or {}).get("grade_id"), date=(TODAY - timedelta(days=k)).isoformat(), category=cat,
                                                    title=title, content=content, subject_id="", teacher_id=next((x.get("class_teacher_id") for x in c["sections"] if x["id"] == sec_id), ""), teacher=ct, acks=[]))
            n += 1
        # library loan
        if not await db.library_loans.find_one({"tenant_id": tid, "student_id": s["id"]}):
            book = await db.library_books.find_one({"tenant_id": tid, "available": {"$gt": 0}}, {"_id": 0})
            if book:
                due = TODAY + timedelta(days=4)
                await db.library_loans.insert_one(T(tid, book_id=book["id"], book_title=book["title"], student_id=s["id"], student_name=s["name"], section_id=sec_id, issued_on=(TODAY - timedelta(days=10)).isoformat(),
                                                    due_date=due.isoformat(), status="Issued", returned_on="", issued_by="Librarian", renewals=[], fine=0))
                await db.library_books.update_one({"tenant_id": tid, "id": book["id"]}, {"$inc": {"available": -1}})
                n += 1
        if not await db.library_requests.find_one({"tenant_id": tid, "student_id": s["id"]}):
            await db.library_requests.insert_one(T(tid, title="Sapiens: A Brief History of Humankind" if tid == CH else "The Alchemist", author="Yuval Noah Harari" if tid == CH else "Paulo Coelho",
                                                   note="For the reading project", student_id=s["id"], student_name=s["name"], status="Open", requested_by=s.get("parent_name") or s["name"]))
        # transport
        if not await db.transport_assignments.find_one({"tenant_id": tid, "student_id": s["id"]}):
            route = await db.transport_routes.find_one({"tenant_id": tid}, {"_id": 0})
            if route and route.get("stops"):
                await db.transport_assignments.insert_one(T(tid, student_id=s["id"], student_name=s["name"], section_id=sec_id, route_id=route["id"], route_name=route.get("name"),
                                                            stop=route["stops"][0].get("name") if isinstance(route["stops"][0], dict) else str(route["stops"][0]),
                                                            ))
        # forms
        if not await db.form_requests.find_one({"tenant_id": tid, "student_id": s["id"]}):
            for typ, st in (("Bonafide Certificate", "Issued"), ("Bus Pass Letter", "Pending")):
                who = s.get("parent_name") or s["name"]
                hist = [{"status": "Pending", "by": who, "at": iso_days_ago(4), "note": ""}] + ([{"status": "Issued", "by": admin.get("name", "Office"), "at": iso_days_ago(1), "note": "Collect from the office or download"}] if st == "Issued" else [])
                await db.form_requests.insert_one(T(tid, student_id=s["id"], student_name=s["name"], section_id=sec_id, type=typ,
                                                    details="Required for scholarship application." if typ.startswith("Bona") else "Needed for the new bus route.", attachments=[], status=st,
                                                    requested_by=who, requested_by_id=(s.get("parent_user_ids") or [s.get("user_id") or ""])[0], document_url="", history=hist, created_at=iso_days_ago(4)))
        # certificate (issued, printable)
        if not await db.certificates.find_one({"tenant_id": tid, "student_id": s["id"]}):
            from routes.institution import CERTS
            g = c["grades"].get((s.get("current") or {}).get("grade_id"), {})
            cls = f"{g.get('name', '')}-{next((x['name'] for x in c['sections'] if x['id'] == sec_id), '')}"
            body = render(CERTS["bonafide"][1], {"student_name": s["name"], "parent_name": s.get("parent_name", ""), "admission_no": s.get("admission_no", ""), "dob": s.get("dob", ""),
                                                  "class": cls, "academic_year": (c["ay"] or {}).get("name", ""), "institution": c["t"]["name"], "purpose": "scholarship application",
                                                  "admission_date": s.get("admission_date", ""), "apaar_id": s.get("apaar_id") or "—", "details": "", "date": TODAY.isoformat()})
            cnt = await db.certificates.count_documents({"tenant_id": tid})
            await db.certificates.insert_one(T(tid, number=f"{c['t']['code']}/CERT/{TODAY.year}/{cnt + 1:04d}", type="bonafide", title=CERTS["bonafide"][0], body=body,
                                               student_id=s["id"], student_name=s["name"], admission_no=s.get("admission_no", ""), issued_on=(TODAY - timedelta(days=3)).isoformat(),
                                               issued_by=admin.get("name", "Admin")))
        # class birthday in the next 30 days
        if sec_id:
            mates = [x for x in c["students"] if (x.get("current") or {}).get("section_id") == sec_id and x["id"] != s["id"]]
            soon = [(TODAY + timedelta(days=k)).strftime("%m-%d") for k in range(1, 30)]
            if mates and not any((m.get("dob") or "")[5:] in soon for m in mates):
                m = mates[0]
                bd = TODAY + timedelta(days=6)
                await db.students.update_one({"tenant_id": tid, "id": m["id"]}, {"$set": {"dob": f"{m['dob'][:4]}-{bd.strftime('%m-%d')}"}})
        # achievements in every workflow state
        if await db.achievements.count_documents({"tenant_id": tid, "student_id": s["id"]}) < 2:
            for title, cat, lvl, st in (("Best Speaker, Inter-school debate", "Cultural", "District", "Submitted"), ("1st place, Science quiz", "Academic", "School", "Verified")):
                await db.achievements.insert_one(T(tid, student_id=s["id"], student_name=s["name"], section_id=sec_id, title=title, category=cat, level=lvl,
                                                   date=(TODAY - timedelta(days=20)).isoformat(), description="", evidence_url="", status=st, hall_of_fame=False,
                                                   submitted_by=s.get("parent_name") or s["name"], history=[]))
            n += 1
        if not await db.activities.find_one({"tenant_id": tid, "student_id": s["id"]}):
            for kind, nm, lvl, pos in (("Internal", "Annual sports meet — 100 m", "School", "2nd"), ("External", "Inter-college hackathon" if tid == CH else "Inter-school quiz", "State", "Participant")):
                await db.activities.insert_one(T(tid, student_id=s["id"], kind=kind, category="Sports" if kind == "Internal" else "Academic", name=nm, level=lvl, position=pos,
                                                 date=(TODAY - timedelta(days=40)).isoformat(), academic_year=(c["ay"] or {}).get("name", ""), recorded_by=ct))
    # helpdesk ticket raised by each parent
    for u in [x for x in c["users"] if "parent" in (x.get("roles") or [])]:
        if not await db.helpdesk_tickets.find_one({"tenant_id": tid, "created_by_id": u["user_id"]}):
            await db.helpdesk_tickets.insert_one(T(tid, subject="Need a printed copy of last year's report card", category="Academics", status="In Progress",
                                                   created_by=u["name"], created_by_id=u["user_id"], created_by_role="parent", updated_at=iso_days_ago(1), created_at=iso_days_ago(2),
                                                   replies=[{"by": u["name"], "by_id": u["user_id"], "staff": False, "message": "Could you share a printed copy of last year's report card?", "at": iso_days_ago(2)},
                                                            {"by": admin.get("name", "Office"), "by_id": admin.get("user_id", ""), "staff": True, "message": "Sure — it will be sent home with the diary on Monday.", "at": iso_days_ago(1)}]))
    return n


async def fill_misc(c):
    tid, n = c["tid"], 0
    admin = c["admin"] or {}
    # more principal messages
    if await db.principal_messages.count_documents({"tenant_id": tid}) < 3:
        for k, (title, body, aud) in enumerate([("Exam preparation tips", "Revise a little every day, sleep well and reach out to your teachers with doubts. We are proud of your effort.", "students"),
                                               ("Thank you, parents", "Thank you for the overwhelming turnout at the parent-teacher meeting. Your feedback helps us improve every term.", "parents")]):
            await db.principal_messages.insert_one(T(tid, title=title, body=body, audio_url="", video_url="", audience=aud, target_ids=[],
                                                     author=(c["principal"] or admin).get("name", "Principal"), published_at=iso_days_ago(3 + k * 4), created_at=iso_days_ago(3 + k * 4)))
            n += 1
    # achievements waiting for action (dashboard)
    if not await db.achievements.find_one({"tenant_id": tid, "status": {"$in": ["Submitted", "Verified", "Approved"]}}):
        for k, st in enumerate(["Submitted", "Submitted", "Verified", "Approved"]):
            s = c["students"][(k * 5 + 3) % len(c["students"])]
            await db.achievements.insert_one(T(tid, student_id=s["id"], student_name=s["name"], section_id=(s.get("current") or {}).get("section_id"),
                                               title=["State-level chess — runner-up", "Art competition — 1st", "Coding contest — finalist", "Marathon (5 km) — finisher"][k],
                                               category=["Sports", "Arts", "Academic", "Sports"][k], level=["State", "District", "National", "School"][k],
                                               date=(TODAY - timedelta(days=10 + k)).isoformat(), description="", evidence_url="", status=st, hall_of_fame=False,
                                               submitted_by=s.get("parent_name") or s["name"], history=[]))
            n += 1
    # Biglyp support tickets
    if not await db.support_tickets.find_one({"tenant_id": tid}):
        for k, (title, pr, st) in enumerate([("Bulk SMS sender ID approval", "High", "In Progress"), ("Add a new report-card template", "Medium", "Open"), ("Training session for new staff", "Low", "Resolved")]):
            cnt = (await db.counters.find_one_and_update({"_id": "support_tickets"}, {"$inc": {"n": 1}}, upsert=True, return_document=True))["n"]
            await db.support_tickets.insert_one(T(tid, number=f"TKT-{cnt:05d}", title=title, description="Raised from the institution admin console.", priority=pr, status=st, assignee="Biglyp Ops",
                                                  escalated=False, raised_by=admin.get("name", "Admin"), sla_due=(datetime.now(timezone.utc) + timedelta(hours=[8, 24, 72][k])).isoformat(),
                                                  comments=[{"by": "Biglyp Ops", "text": "We're on it.", "at": iso_days_ago(1)}] if st != "Open" else [], created_at=iso_days_ago(2 + k)))
            n += 1
    # custom admission form fields
    if not c["t"].get("admission_form"):
        fields = [{"key": "hostel_required", "label": "Hostel required?", "type": "yesno", "options": [], "required": False, "hidden": False},
                  {"key": "how_did_you_hear", "label": "How did you hear about us?", "type": "dropdown", "options": ["Friends / family", "Website", "Newspaper", "Social media"], "required": False, "hidden": False},
                  {"key": "sibling_studying", "label": "Sibling already studying here (name)", "type": "text", "options": [], "required": False, "hidden": False}]
        await db.tenants.update_one({"id": tid}, {"$set": {"admission_form": fields}})
    # health officer + extra roles for Greenfield
    if tid == GF:
        await ensure_user("nurse@greenfield.demo", "Lata Pawar (School Nurse)", ["health_officer"], GF)
        await ensure_user("library@greenfield.demo", "Sudha Menon", ["librarian"], GF)
        await ensure_user("transport@greenfield.demo", "Harish Kale", ["transport_coordinator"], GF)
    return n


# ---------------------------------------------------------------- Apex coaching

async def fill_coaching():
    t = await db.tenants.find_one({"id": AP}, {"_id": 0})
    if not t or t.get("complete_seeded"):
        return
    await db.tenants.update_one({"id": AP}, {"$set": {"status": "Live", "kyc_status": "Verified", "motto": "Crack it with clarity.", "address": "Talwandi, Kota, Rajasthan 324005",
                                                    "phone": "+91 744 240 0000", "email": "office@apex.demo", "legal_name": "Apex Learning Pvt. Ltd. (demo)"}})
    admin = await db.users.find_one({"email": "admin@apex.demo"}, {"_id": 0})
    parent = await db.users.find_one({"email": "parent@apex.demo"}, {"_id": 0})
    studs = await db.students.find({"tenant_id": AP}, {"_id": 0}).to_list(500)
    kid = next((s for s in studs if s.get("parent_email") == "parent@apex.demo"), studs[0] if studs else None)
    stu_user = await ensure_user("student@apex.demo", kid["name"] if kid else "Aditya Verma", ["student"], AP)
    if kid:
        await db.students.update_one({"tenant_id": AP, "id": kid["id"]}, {"$set": {"user_id": stu_user["user_id"]}})
    await ensure_user("principal@apex.demo", "Dr. Kavita Saxena", ["principal"], AP)
    teacher3 = await ensure_user("physics@apex.demo", "Rakesh Tiwari", ["teacher"], AP)
    # fill missing student profile fields
    rr = random.Random(31)
    for i, s in enumerate(studs):
        upd = {k: v for k, v in {"gender": "Female" if s["name"].split()[0] in ("Riya", "Sneha", "Tanvi", "Pooja") else "Male", "blood_group": rr.choice(["A+", "B+", "O+", "AB+"]),
                                 "address": rr.choice(["Talwandi, Kota", "Vigyan Nagar, Kota", "Mahaveer Nagar, Kota", "Hostel — Landmark City"]), "nationality": "Indian",
                                 "emergency_contact": "+91 98290 55555", "medical": rr.choice(["", "", "Wears spectacles"]), "mother_tongue": rr.choice(["Hindi", "Rajasthani", "Gujarati"]),
                                 "email": f"{s['name'].split()[0].lower()}{i + 1}@apex.demo"}.items() if not s.get(k)}
        if upd:
            await db.students.update_one({"tenant_id": AP, "id": s["id"]}, {"$set": upd})
    # third course + batch with new students
    if await db.courses.count_documents({"tenant_id": AP}) < 3:
        crs = T(AP, name="Foundation (Class 9-10) — Olympiad & NTSE", duration_months=12, subjects=["Mathematics", "Science", "Mental Ability"], description="Weekend programme for school students")
        await db.courses.insert_one(dict(crs))
        b3 = T(AP, course_id=crs["id"], name="Foundation Weekend F1", days=["Sat", "Sun"], start_time="10:00", end_time="13:00", teacher_id=teacher3["user_id"], capacity=20, start_date="2026-06-06")
        await db.batches.insert_one(dict(b3))
        new = []
        for i, n_ in enumerate(["Ishaan Jain", "Kavya Agarwal", "Manan Goyal", "Nidhi Sharma", "Yash Mittal", "Aarohi Vyas"]):
            new.append(T(AP, admission_no=f"APEXKT/2026/{len(studs) + i + 1:04d}", name=n_, dob=f"2011-0{i + 2}-1{i}", gender="Female" if n_.split()[0] in ("Kavya", "Nidhi", "Aarohi") else "Male",
                         parent_name="Sunita Verma" if i == 0 else f"Parent of {n_.split()[0]}", parent_mobile=f"+91 98290 2{i:04d}", parent_email="parent@apex.demo" if i == 0 else "",
                         parent_user_ids=[parent["user_id"]] if (i == 0 and parent) else [], status="Active", admission_date="2026-06-01", batch_ids=[b3["id"]], current={}, enrolments=[],
                         blood_group=rr.choice(["A+", "B+", "O+"]), address="Kota", email=f"{n_.split()[0].lower()}@apex.demo", emergency_contact="+91 98290 66666", nationality="Indian"))
        await db.students.insert_many([dict(x) for x in new])
        await db.counters.update_one({"_id": f"{AP}:admission_no"}, {"$set": {"n": len(studs) + len(new)}}, upsert=True)
        for k in range(1, 29):
            d = TODAY - timedelta(days=k)
            if DAYS[d.weekday()] in b3["days"]:
                await db.batch_attendance.insert_one(T(AP, batch_id=b3["id"], date=d.isoformat(), marked_by="Seed", records={x["id"]: rr.choices(["P", "A", "L"], [85, 10, 5])[0] for x in new}))
    # comms, helpdesk, forms, achievements, director's desk
    a_name = (admin or {}).get("name", "Neeraj Jain")
    if not await db.circulars.find_one({"tenant_id": AP}):
        for k, (aud, title, content) in enumerate([("all", "All-India Test Series — schedule released", "AITS Phase 2 begins on Sunday. Admit cards are available at the front desk."),
                                                  ("parents", "Parent counselling session", "Monthly parent counselling session this Saturday at 5 PM in the auditorium."),
                                                  ("students", "Doubt-clearing counters extended", "Doubt counters will remain open till 9 PM during the test series.")]):
            await db.circulars.insert_one(T(AP, title=title, content=content, from_date="", to_date="", audience=aud, target_ids=[], attachments=[], author=a_name,
                                            author_id=(admin or {}).get("user_id", ""), reads=[], published_at=iso_days_ago(k * 3), created_at=iso_days_ago(k * 3)))
    if not await db.principal_messages.find_one({"tenant_id": AP}):
        await db.principal_messages.insert_one(T(AP, title="Consistency beats intensity", body="Dear students, attend every class, attempt every test and analyse every mistake. Your mentors are here to help.",
                                                 audio_url="", video_url="", audience="all", target_ids=[], author="Dr. Kavita Saxena", published_at=iso_days_ago(2)))
    if not await db.helpdesk_tickets.find_one({"tenant_id": AP}) and parent:
        await db.helpdesk_tickets.insert_one(T(AP, subject="Request batch change to evening", category="Academics", status="Open", created_by=parent["name"], created_by_id=parent["user_id"],
                                               created_by_role="parent", updated_at=now_iso(),
                                               replies=[{"by": parent["name"], "by_id": parent["user_id"], "staff": False, "message": "Aditya has school till 2 PM; can he move to an evening batch?", "at": now_iso()}]))
    if kid and not await db.form_requests.find_one({"tenant_id": AP}):
        who = (parent or {}).get("name", "Parent")
        await db.form_requests.insert_one(T(AP, student_id=kid["id"], student_name=kid["name"], section_id=None, type="Bonafide Certificate", details="Needed for school leave application.",
                                            attachments=[], status="Pending", requested_by=who, requested_by_id=(parent or {}).get("user_id", ""), document_url="",
                                            history=[{"status": "Pending", "by": who, "at": now_iso(), "note": ""}]))
    if kid and not await db.achievements.find_one({"tenant_id": AP}):
        await db.achievements.insert_one(T(AP, student_id=kid["id"], student_name=kid["name"], section_id=None, title="AITS Phase 1 — All-India Rank 412", category="Academic", level="National",
                                           date=(TODAY - timedelta(days=12)).isoformat(), description="Top 1% in Physics", evidence_url="", status="Published", hall_of_fame=True,
                                           submitted_by=a_name, history=[], published_at=now_iso()))
    if not await db.support_tickets.find_one({"tenant_id": AP}):
        cnt = (await db.counters.find_one_and_update({"_id": "support_tickets"}, {"$inc": {"n": 1}}, upsert=True, return_document=True))["n"]
        await db.support_tickets.insert_one(T(AP, number=f"TKT-{cnt:05d}", title="Enable test-series analytics", description="We'd like rank lists per test.", priority="Medium", status="Open",
                                              assignee="", escalated=False, raised_by=a_name, sla_due=(datetime.now(timezone.utc) + timedelta(hours=24)).isoformat(), comments=[]))
    if kid:
        n_notes = await db.notifications.count_documents({"tenant_id": AP})
        if n_notes < 5:
            await db.notifications.insert_many([T(AP, channel="in_app", event=ev, to=(parent or {}).get("name", ""), student_id=kid["id"], student_name=kid["name"], message=m, status="Delivered", created_at=iso_days_ago(k))
                                                for k, (ev, m) in enumerate([("batch.absent", f"{kid['name']} was absent from JEE Morning A1 today."),
                                                                             ("circular.published", "New circular: All-India Test Series — schedule released"),
                                                                             ("test.result", f"{kid['name']} scored 212/300 in AITS Phase 1.")])])
    if not await db.academic_years.find_one({"tenant_id": AP}):
        await db.academic_years.insert_one(T(AP, name="2026-27", start_date="2026-04-01", end_date="2027-03-31", is_current=True, status="Active"))
    if not await db.leads.find_one({"tenant_id": AP}):
        stages = ["Enquiry", "Enquiry", "Application", "Documents", "Test/Interview", "Offer", "Accepted", "Waitlisted", "Enquiry"]
        order = ["Enquiry", "Application", "Documents", "Verification", "Test/Interview", "Offer", "Accepted"]
        camp = await db.campuses.find_one({"tenant_id": AP}, {"_id": 0}) or {}
        for i, stg in enumerate(stages):
            nm = ["Harsh Vardhan", "Pihu Sharma", "Rudra Meena", "Anvi Joshi", "Dev Kumawat", "Siya Rathore", "Kabir Choudhary", "Mahi Soni", "Vedant Pareek"][i]
            upto = order[: order.index(stg) + 1] if stg in order else order[:5] + [stg]
            start = TODAY - timedelta(days=3 * len(upto) + i)
            hist = [{"stage": s_, "at": (start + timedelta(days=3 * k)).isoformat() + "T10:00:00+00:00", "by": a_name, "note": ""} for k, s_ in enumerate(upto)]
            await db.leads.insert_one(T(AP, ref=f"APX-2026-{i + 1:04d}", student_name=nm, dob=f"2010-0{i % 9 + 1}-1{i}", gender="Female" if nm.split()[0] in ("Pihu", "Anvi", "Siya", "Mahi") else "Male",
                                        parent_name=f"Parent of {nm.split()[0]}", parent_mobile=f"+91 98290 3{i:04d}", parent_email="", grade_id="", campus_id=camp.get("id", ""),
                                        source=["Website", "Walk-in", "Seminar", "Alumni Referral", "Social Media", "Phone", "Website", "Walk-in", "Seminar"][i], stage=stg, stage_history=hist,
                                        previous_school={"school": "Kota Public School", "board": "CBSE", "last_class": "Class 10", "reason": "JEE / NEET coaching"},
                                        documents=[{"name": dn, "status": "Submitted"} for dn in ["Class 10 marksheet", "Photograph", "ID proof"]],
                                        test_score=rnd.randint(50, 95) if stg in ("Test/Interview", "Offer", "Accepted", "Waitlisted") else None, interview_score=None,
                                        remarks=[], ai_score=None, assigned_to=a_name, medical="", created_at=hist[0]["at"]))
        await db.counters.update_one({"_id": f"{AP}:lead_ref"}, {"$set": {"n": len(stages)}}, upsert=True)
    if not await db.achievements.find_one({"tenant_id": AP, "status": {"$in": ["Submitted", "Verified"]}}):
        for k, st in enumerate(["Submitted", "Verified"]):
            s = studs[(k + 2) % len(studs)]
            await db.achievements.insert_one(T(AP, student_id=s["id"], student_name=s["name"], section_id=None, title=["NTSE Stage 1 — qualified", "KVPY interview call"][k], category="Academic",
                                               level="National", date=(TODAY - timedelta(days=6 + k)).isoformat(), description="", evidence_url="", status=st, hall_of_fame=False,
                                               submitted_by=s.get("parent_name") or s["name"], history=[]))
    await db.tenants.update_one({"id": AP}, {"$set": {"complete_seeded": True}})
    print("Apex coaching topped up")


# ---------------------------------------------------------------- year-on-year report card history (5 past years)

REMARKS = [(85, ["An outstanding year — {n} leads by example and shows real curiosity in every subject.", "Excellent, consistent work. {n} should now aim for depth through extra reading and olympiad practice."]),
           (70, ["A very good year. {n} is attentive and hard-working; more revision of weaker topics will lift results further.", "Good progress across subjects. {n} participates well — keep up the steady effort."]),
           (55, ["A satisfactory year. {n} understands the basics; regular practice and asking doubts in class will help.", "Fair performance. {n} needs to be more consistent with homework and revision."]),
           (0, ["{n} needs focused support. Daily practice and closer follow-up at home are strongly advised.", "Results show gaps in fundamentals; remedial classes have been recommended for {n}."])]
EXAMS_STD = [("Periodic Test 1", 20, 1), ("Half-Yearly Examination", 80, 2), ("Periodic Test 2", 20, 1), ("Annual Examination", 80, 3)]
EXAMS_BOARD = [("Periodic Test 1", 20, 1), ("Half-Yearly Examination", 80, 1), ("Pre-Board Examination", 80, 1), ("Board Examination", 100, 3)]


def subjects_for(cls_no, stream=None):
    if cls_no <= 5:
        return ["Computer Science", "English", "EVS", "Hindi", "Mathematics"]
    if cls_no <= 8:
        return ["English", "Hindi", "Mathematics", "Sanskrit", "Science", "Social Science"]
    if cls_no <= 10:
        return ["English", "Hindi", "Information Technology", "Mathematics", "Science", "Social Science"]
    if stream == "commerce":
        return ["Accountancy", "Business Studies", "Economics", "English", "Mathematics"]
    return ["Chemistry", "Computer Science", "English", "Mathematics", "Physics"]


def _remark(pct, name):
    for lo, opts in REMARKS:
        if pct >= lo:
            return rnd.choice(opts).format(n=name.split()[0])


def _hist_card(tid, s, year, cls_no, section, ability, aff, board_exam, class_teacher, sub_ids, stream=None, external=None):
    from core import grade_for
    exams = EXAMS_BOARD if board_exam else EXAMS_STD
    rows, pcts = [], []
    for sub in subjects_for(cls_no, stream):
        a = aff.setdefault(sub, rnd.gauss(0, 0.06))
        er, num, den = [], 0.0, 0.0
        for en, mx, w in exams:
            v = max(0.15, min(1.0, rnd.gauss(ability + a, 0.06)))
            mk = round(v * mx)
            er.append({"exam": en, "max": mx, "marks": mk, "absent": False})
            num += mk / mx * w
            den += w
        pct = round(100 * num / den, 1)
        g, gp, band = grade_for("CBSE", pct)
        rows.append({"subject": sub, "subject_id": sub_ids.get(sub, ""), "exams": er, "percentage": pct, "grade": g, "grade_point": gp, "band": band,
                     "result": "Pass" if pct >= 33 else "Fail", "incomplete": False})
        pcts.append(pct)
    overall = round(sum(pcts) / len(pcts), 1)
    og, _, oband = grade_for("CBSE", overall)
    total = rnd.randint(205, 224)
    att_p = max(0.78, min(0.99, rnd.gauss(0.93, 0.03)))
    absent = round(total * (1 - att_p))
    late, leave = rnd.randint(0, 6), rnd.randint(0, 4)
    present = total - absent - leave
    y0 = int(year[:4])
    doc = T(tid, subjects=rows, overall={"percentage": overall, "grade": og, "band": oband, "cgpa": round(sum(x["grade_point"] for x in rows) / len(rows), 1),
                                        "result": "Pass" if all(x["result"] == "Pass" for x in rows) else "Fail"},
            attendance={"counts": {"Present": present - late, "Late": late, "Absent": absent, "Leave": leave}, "total": total, "percentage": round(100 * (present + leave) / total, 1)},
            incomplete_subjects=[], student_id=s["id"], student_name=s["name"], admission_no=s.get("admission_no"), dob=s.get("dob"), parent_name=s.get("parent_name"),
            academic_year_id="", academic_year=year, grade=f"Class {cls_no}", section=section, section_id="", roll_no=(s.get("current") or {}).get("roll_no"),
            class_teacher=class_teacher, format="CBSE", board="CBSE", generated_at=f"{y0 + 1}-03-25T10:00:00+00:00", status="Published",
            teacher_remark=_remark(overall, s["name"]), ai_remark="", published_at=f"{y0 + 1}-03-31T10:00:00+00:00", published_by="Principal", historical=True)
    if external:
        doc.update(external=True, school=external, verification="Verified at admission", class_size=rnd.randint(36, 44))
        doc["rank"] = max(1, min(doc["class_size"], round((1 - ability) * doc["class_size"] * 1.6)))
    return doc


async def fill_report_history(c):
    tid = c["tid"]
    if await db.report_cards.find_one({"tenant_id": tid, "historical": True}):
        return 0
    cur_y = int(c["ay"]["name"][:4])
    years = [f"{cur_y - k}-{str(cur_y - k + 1)[2:]}" for k in range(5, 0, -1)]
    for y in years:
        if not await db.academic_years.find_one({"tenant_id": tid, "name": y}):
            await db.academic_years.insert_one(T(tid, name=y, start_date=f"{y[:4]}-04-01", end_date=f"{int(y[:4]) + 1}-03-31", is_current=False, status="Closed"))
    sub_ids = {x["name"]: x["id"] for x in c["subjects"]}
    existing = {(x["student_id"], x["academic_year"]): x for x in await db.report_cards.find({"tenant_id": tid}, {"_id": 0}).to_list(5000)}
    teachers = [u["name"] for u in c["users"] if "teacher" in (u.get("roles") or [])] or ["Class Teacher"]
    new, groups = [], {}
    for i, s in enumerate(c["students"]):
        cur = s.get("current") or {}
        gname = c["grades"].get(cur.get("grade_id"), {}).get("name", "")
        sec = next((x for x in c["sections"] if x["id"] == cur.get("section_id")), {})
        latest = existing.get((s["id"], years[-1]))
        base = (latest["overall"]["percentage"] / 100) if latest else rnd.uniform(0.5, 0.9)
        drift = rnd.uniform(-0.035, 0.035)
        aff = {}
        if tid == CH:
            yr = 2 if "Year 2" in gname else 1
            stream = "commerce" if gname.startswith("BBA") else "science"
            prev_school = ((s.get("previous_records") or [{}])[0]).get("school") or "DAV Public School, Chandigarh"
            for k, y in enumerate(reversed(years), start=1):  # k=1 → last year
                if (s["id"], y) in existing:
                    continue
                cls_no = 12 - (k - yr)  # Year-2 students did Class 12 two years ago
                if cls_no > 12:
                    continue
                d = _hist_card(tid, s, y, cls_no, rnd.choice("ABCD"), max(0.4, min(0.95, base - drift * k)), aff, cls_no in (10, 12), f"{rnd.choice(['Mrs.', 'Mr.'])} {rnd.choice(['Sharma', 'Gill', 'Arora', 'Bedi'])}",
                               {}, stream, external=prev_school)
                new.append(d)
                if cls_no == 12 and s.get("previous_records"):
                    await db.students.update_one({"tenant_id": tid, "id": s["id"]}, {"$set": {"previous_records.0.percentage": d["overall"]["percentage"],
                                                                                            "previous_records.0.academic_year": y}})
            continue
        try:
            n_now = int(gname.split()[-1])
        except ValueError:
            continue
        for k, y in enumerate(reversed(years), start=1):
            cls_no = n_now - k
            if cls_no < 1:
                continue
            if (s["id"], y) in existing:
                groups.setdefault((cur.get("section_id"), y), []).append(existing[(s["id"], y)])
                continue
            d = _hist_card(tid, s, y, cls_no, sec.get("name", "A"), max(0.35, min(0.96, base - drift * k)), aff, cls_no == 10,
                           teachers[(i // 10 + k) % len(teachers)], sub_ids)
            new.append(d)
            groups.setdefault((cur.get("section_id"), y), []).append(d)
    # class ranks for every historical class
    for grp in groups.values():
        ranked = sorted(grp, key=lambda x: -(x["overall"]["percentage"] or 0))
        for rk, d in enumerate(ranked, start=1):
            d["rank"], d["class_size"] = rk, len(ranked)
    if new:
        await db.report_cards.insert_many([dict(d) for d in new])
    for grp in groups.values():
        for d in grp:
            if not d.get("historical"):
                await db.report_cards.update_one({"tenant_id": tid, "id": d["id"]}, {"$set": {"rank": d["rank"], "class_size": d["class_size"]}})
    if tid == CH:  # current semester is still running → shown live as "in progress"
        await db.report_cards.update_many({"tenant_id": tid, "academic_year_id": c["ay"]["id"], "status": "Published"}, {"$set": {"status": "Draft"}})
    return len(new)


async def fill_staff_notifications_and_birthdays():
    non_staff = {"parent", "student", "alumni"}
    for tid in (GF, CH, AP):
        t = await db.tenants.find_one({"id": tid}, {"_id": 0, "name": 1})
        if not t:
            continue
        staff = await db.users.find({"tenant_id": tid, "active": {"$ne": False}, "roles": {"$nin": list(non_staff)}}, {"_id": 0, "user_id": 1, "name": 1, "roles": 1}).to_list(200)
        staff_notes = []
        for u in staff:
            if not set(u.get("roles") or []) - non_staff:
                continue
            if await db.notifications.find_one({"tenant_id": tid, "channel": "in_app", "user_id": u["user_id"]}):
                continue
            for k, (ev, msg) in enumerate([
                ("event.broadcast", f"Upcoming event on calendar at {t['name']}. Check Events & Calendar for schedule."),
                ("exam.datesheet", "Current session exam datesheets are published and ready for review."),
                ("circular.published", "New institutional circular published under Circulars."),
                ("attendance.summary", "Daily attendance summary is updated for your assigned classes."),
            ]):
                staff_notes.append(T(tid, channel="in_app", event=ev, to=u["name"], user_id=u["user_id"],
                                     student_id=None, student_name="Staff", message=msg, status="Delivered", created_at=iso_days_ago(k)))
        if staff_notes:
            await db.notifications.insert_many(staff_notes)
        # Ensure at least one student in every section has a birthday in the current month
        secs = await db.sections.find({"tenant_id": tid}, {"_id": 0, "id": 1}).to_list(100)
        mm = f"{TODAY.month:02d}"
        for idx, sec in enumerate(secs):
            studs = await db.students.find({"tenant_id": tid, "status": "Active", "current.section_id": sec["id"]}, {"_id": 0, "id": 1, "dob": 1}).to_list(50)
            if studs and not any((s.get("dob") or "")[5:7] == mm for s in studs):
                pick = studs[0]
                day = min(28, max(1, TODAY.day + (idx % 5)))
                yr = (pick.get("dob") or "2012")[:4]
                await db.students.update_one({"tenant_id": tid, "id": pick["id"]}, {"$set": {"dob": f"{yr}-{mm}-{day:02d}"}})
        if not await db.audit_logs.find_one({"tenant_id": tid}):
            admin = next((u for u in staff if "institution_admin" in (u.get("roles") or [])), None) or (staff[0] if staff else None)
            if admin:
                await db.audit_logs.insert_many([
                    {"id": new_id(), "tenant_id": tid, "user_id": admin["user_id"], "user_name": admin["name"], "action": "config.academic_year", "entity": "academic_year", "entity_id": "", "detail": "2026-27 active session configured", "at": iso_days_ago(5)},
                    {"id": new_id(), "tenant_id": tid, "user_id": admin["user_id"], "user_name": admin["name"], "action": "timetable.generate", "entity": "timetable", "entity_id": "", "detail": "Weekly timetable generated", "at": iso_days_ago(3)},
                    {"id": new_id(), "tenant_id": tid, "user_id": admin["user_id"], "user_name": admin["name"], "action": "exam.datesheet", "entity": "exam", "entity_id": "", "detail": "Exam datesheets published", "at": iso_days_ago(2)},
                    {"id": new_id(), "tenant_id": tid, "user_id": admin["user_id"], "user_name": admin["name"], "action": "syllabus.create", "entity": "syllabus_unit", "entity_id": "", "detail": "Syllabus units seeded", "at": iso_days_ago(1)},
                ])


async def main():
    created = await build_college()
    for tid in (GF, CH):
        await gen_timetable(tid)
    from scripts import seed_phase1, seed_phase2
    for tid in (GF, CH):
        await seed_phase1.main(tid)
        await seed_phase2.main(tid)
    for tid in (GF, CH):
        c = await ctx(tid)
        if not c or not c["ay"]:
            continue
        res = {"datesheets": await fill_datesheets(c), "syllabus": await fill_syllabus(c), "online": await fill_online_classes(c),
               "subs": await fill_substitutions(c), "staff": await fill_staff(c), "period_att": await fill_period_attendance(c),
               "chronic": await fill_chronic(c), "misc": await fill_misc(c)}
        c = await ctx(tid)  # refresh (nurse / users)
        res["health_visits"] = await fill_health(c)
        res["family"] = await fill_family_extras(c)
        res["report_history"] = await fill_report_history(c)
        print(tid, res)
    await fill_coaching()
    from scripts.seed_crm import main as seed_crm
    await seed_crm()
    from scripts.seed_family import main as seed_family
    await seed_family()
    from scripts.seed_papers import main as seed_papers
    await seed_papers()
    await fill_staff_notifications_and_birthdays()
    return created


if __name__ == "__main__":
    asyncio.run(main())
