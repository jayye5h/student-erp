import os
import random
from datetime import date, timedelta
from core import db, new_id, now_iso, hash_password, verify_password, Principal

TID = "t_greenfield"
TID2 = "t_apex"
_BG = set()
FIRST_B = ["Aarav", "Vihaan", "Arjun", "Reyansh", "Kabir", "Ishaan", "Atharv", "Dhruv", "Aditya", "Rohan", "Krish", "Shaurya", "Vivaan", "Ayaan", "Om", "Parth", "Yash", "Neel", "Siddharth", "Kunal"]
FIRST_G = ["Ananya", "Diya", "Saanvi", "Aadhya", "Myra", "Kiara", "Ira", "Anika", "Navya", "Riya", "Sara", "Tara", "Meher", "Avni", "Pari", "Ishita", "Kavya", "Nisha", "Pooja", "Zara"]
LAST = ["Sharma", "Patel", "Iyer", "Reddy", "Kulkarni", "Deshpande", "Nair", "Joshi", "Mehta", "Gupta", "Kapoor", "Menon", "Bhat", "Chopra", "Rao", "Shah", "Pillai", "Banerjee", "Malhotra", "Saxena"]


async def seed_superadmin():
    email = (os.environ.get("SUPERADMIN_EMAIL") or "superadmin@biglyp.demo").lower()
    pw = os.environ.get("SUPERADMIN_PASSWORD") or "SuperAdmin@1234"
    u = await db.users.find_one({"email": email}, {"_id": 0})
    if not u:
        await db.users.insert_one({"user_id": new_id("user_"), "email": email, "name": "Chaitanya Mehta", "platform_role": "super_admin",
                                   "tenant_id": TID, "roles": ["institution_admin"], "active": True, "password_hash": hash_password(pw), "created_at": now_iso()})
    elif not u.get("password_hash") or not verify_password(pw, u["password_hash"]):
        await db.users.update_one({"email": email}, {"$set": {"password_hash": hash_password(pw)}})


def _user(email, name, roles, tid=TID):
    return {"user_id": new_id("user_"), "email": email, "name": name, "tenant_id": tid, "roles": roles, "active": True,
            "password_hash": hash_password(os.environ.get("DEMO_PASSWORD") or "Demo@1234"), "created_at": now_iso()}


def school_days(start, end):
    d, out = start, []
    while d <= end:
        if d.weekday() != 6:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


async def seed_demo():
    if await db.tenants.find_one({"id": TID}):
        return
    random.seed(42)
    await db.tenants.insert_one({"id": TID, "name": "Greenfield International School", "legal_name": "Greenfield Education Trust",
                                 "registration_no": "MH/PUNE/EDU/2009/1142", "type": "School", "board": "CBSE", "city": "Pune",
                                 "address": "Survey No. 42, Baner Road, Pune 411045", "phone": "+91 20 4000 1234", "email": "office@greenfield.demo",
                                 "website": "greenfield.demo", "motto": "Learn. Lead. Leap.", "code": "GISPUN", "status": "Live", "kyc_status": "Verified",
                                 "spoc": {"name": "Dr. Sunita Kulkarni", "email": "principal@greenfield.demo", "mobile": "+91 98200 11111"},
                                 "subscription": ["Admissions", "SIS", "Attendance", "Exams"], "settings": {"attendance_threshold": 75}, "created_at": now_iso()})
    users = {
        "admin": _user("admin@greenfield.demo", "Rakesh Bansal", ["institution_admin"]),
        "principal": _user("principal@greenfield.demo", "Dr. Sunita Kulkarni", ["principal"]),
        "admissions": _user("admissions@greenfield.demo", "Pooja Nair", ["admission_staff"]),
        "anita": _user("teacher@greenfield.demo", "Anita Rao", ["teacher"]),
        "vikram": _user("vikram.singh@greenfield.demo", "Vikram Singh", ["teacher"]),
        "meera": _user("meera.iyer@greenfield.demo", "Meera Iyer", ["teacher"]),
        "rahul": _user("rahul.verma@greenfield.demo", "Rahul Verma", ["teacher"]),
        "parent": _user("parent@greenfield.demo", "Sanjay Mehta", ["parent"]),
        "student": _user("student@greenfield.demo", "Aarav Mehta", ["student"]),
    }
    await db.users.insert_many([dict(u) for u in users.values()])
    T = lambda d: {**d, "tenant_id": TID, "id": d.get("id", new_id()), "created_at": now_iso()}
    campus = T({"name": "Baner Campus", "address": "Baner Road, Pune", "phone": "+91 20 4000 1234"})
    ay_prev = T({"name": "2025-26", "start_date": "2025-04-01", "end_date": "2026-03-31", "is_current": False})
    ay = T({"name": "2026-27", "start_date": "2026-04-01", "end_date": "2027-03-31", "is_current": True})
    g8, g9, g10 = (T({"name": f"Class {n}", "order": n, "band": "Middle" if n == 8 else "Secondary"}) for n in (8, 9, 10))
    await db.campuses.insert_one(dict(campus))
    await db.academic_years.insert_many([dict(ay_prev), dict(ay)])
    await db.grades.insert_many([dict(g8), dict(g9), dict(g10)])
    ct = {("10", "A"): "anita", ("10", "B"): "vikram", ("9", "A"): "meera", ("9", "B"): "rahul", ("8", "A"): "rahul"}
    sections = {}
    for g, n in ((g8, "A"), (g9, "A"), (g9, "B"), (g10, "A"), (g10, "B")):
        sections[(g["name"][6:], n)] = T({"grade_id": g["id"], "name": n, "campus_id": campus["id"], "capacity": 40,
                                          "class_teacher_id": users[ct[(g["name"][6:], n)]]["user_id"]})
    await db.sections.insert_many([dict(s) for s in sections.values()])
    subs = {n: T({"name": n, "code": c, "type": t, "grade_ids": [g8["id"], g9["id"], g10["id"]]})
            for n, c, t in (("English", "ENG", "Language"), ("Hindi", "HIN", "Language"), ("Mathematics", "MAT", "Core"),
                            ("Science", "SCI", "Core"), ("Social Science", "SST", "Core"))}
    await db.subjects.insert_many([dict(s) for s in subs.values()])
    teach = {"Mathematics": "anita", "Science": "vikram", "English": "meera", "Social Science": "rahul", "Hindi": "rahul"}
    assigns = [T({"section_id": s["id"], "subject_id": subs[sub]["id"], "teacher_id": users[t]["user_id"]})
               for s in sections.values() for sub, t in teach.items()]
    await db.assignments.insert_many([dict(a) for a in assigns])

    prev_grade = {g9["id"]: g8["id"], g10["id"]: g9["id"]}
    prev_sec = {}
    students, used = [], set()
    for (gn, sn), sec in sections.items():
        for i in range(8):
            while True:
                girl = random.random() < 0.5
                name = f"{random.choice(FIRST_G if girl else FIRST_B)} {random.choice(LAST)}"
                if name not in used:
                    used.add(name)
                    break
            students.append({"sec": sec, "gn": gn, "name": name, "gender": "Female" if girl else "Male"})
    students[24]["name"], students[24]["gender"] = "Aarav Mehta", "Male"
    students[8]["name"], students[8]["gender"] = "Myra Mehta", "Female"
    docs = []
    for idx, st in enumerate(students):
        sec = st["sec"]
        yob = 2026 - int(st["gn"]) - 5
        roll = sum(1 for d in docs if d["current"]["section_id"] == sec["id"]) + 1
        cur = {"academic_year_id": ay["id"], "academic_year": ay["name"], "grade_id": sec["grade_id"], "section_id": sec["id"], "roll_no": roll, "status": "Active"}
        enrol = []
        prev_records = []
        if sec["grade_id"] in prev_grade:
            key = (str(int(st["gn"]) - 1), sec["name"] if st["gn"] != "9" or sec["name"] == "A" else "A")
            ps = sections.get(key)
            enrol.append({"academic_year_id": ay_prev["id"], "academic_year": ay_prev["name"], "grade_id": prev_grade[sec["grade_id"]],
                          "section_id": ps["id"], "roll_no": roll, "status": "Promoted"})
            prev_sec[idx] = ps["id"]
        else:
            prev_records.append({"id": new_id(), "school": "Little Flower Public School, Aundh", "board": "CBSE", "academic_year": "2025-26",
                                 "grade": "Class 7", "record_type": "Report card", "source": "Imported", "verification": "Verified", "percentage": round(random.uniform(62, 94), 1),
                                 "details": "Imported from previous school CSV", "at": now_iso(), "by": "Pooja Nair"})
        is_parent_kid = idx in (8, 24)
        parent_name = "Sanjay Mehta" if is_parent_kid else f"{random.choice(FIRST_B)} {st['name'].split()[1]}"
        d = {"id": new_id("stu_"), "tenant_id": TID, "admission_no": f"GISPUN/{2026 - len(enrol)}/{idx + 1:04d}", "name": st["name"],
             "dob": f"{yob}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}", "gender": st["gender"],
             "blood_group": random.choice(["A+", "B+", "O+", "AB+", "O-"]), "mother_tongue": random.choice(["Marathi", "Hindi", "Tamil", "Gujarati", "Kannada"]),
             "nationality": "Indian", "parent_name": parent_name, "parent_mobile": "+91 98200 22222" if is_parent_kid else f"+91 9{random.randint(100000000, 999999999)}",
             "parent_email": "parent@greenfield.demo" if is_parent_kid else "", "parent_user_ids": [users["parent"]["user_id"]] if is_parent_kid else [],
             "user_id": users["student"]["user_id"] if idx == 24 else None, "address": "Baner, Pune",
             "medical": random.choice(["", "", "Mild asthma — inhaler in bag", "Peanut allergy"]), "emergency_contact": "+91 98200 33333",
             "status": "Active", "admission_date": f"{2026 - len(enrol)}-04-05", "current": cur, "enrolments": enrol + [cur],
             "previous_records": prev_records, "house": random.choice(["Tagore", "Raman", "Kalam", "Bose"]),
             "onboarding": [{"item": i, "done": True} for i in ["Pending document uploads", "Health declaration & emergency contact", "Transport opt-in",
                                                                  "Uniform & book list", "Parent portal activation", "Code of conduct acknowledgement"]],
             "created_at": now_iso()}
        docs.append(d)
    # one Class 8 joiner with four years of imported/manual history
    j = docs[2]
    j["previous_records"] = [{"id": new_id(), "school": "St. Mary's Convent, Nashik", "board": "State Board", "academic_year": y, "grade": g,
                              "record_type": "Report card", "source": src, "verification": ver, "percentage": pct, "details": det, "at": now_iso(), "by": "Pooja Nair"}
                             for y, g, src, ver, pct, det in (("2022-23", "Class 4", "Manual entry", "Verified", 81.0, "Entered from printed report card"),
                                                              ("2023-24", "Class 5", "Uploaded document", "Verified", 84.5, "Scanned PDF uploaded"),
                                                              ("2024-25", "Class 6", "Imported", "Verified", 86.0, "CSV import"),
                                                              ("2025-26", "Class 7", "Imported", "Unverified", 88.2, "CSV import — awaiting verification"))]
    j["onboarding"][2]["done"] = False
    await db.students.insert_many([dict(d) for d in docs])

    # attendance
    chronic = {docs[5]["id"], docs[30]["id"], docs[19]["id"]}
    today = date.today()
    cur_days = school_days(today - timedelta(days=42), today)
    prev_days = school_days(date(2026, 1, 5), date(2026, 2, 7))
    att = []
    for i, d in enumerate(docs):
        p_abs = 0.32 if d["id"] in chronic else 0.05
        for day in cur_days:
            if day == today.isoformat() and d["current"]["section_id"] == sections[("10", "A")]["id"]:
                continue
            rnd = random.random()
            status = "Absent" if rnd < p_abs else ("Late" if rnd < p_abs + 0.04 else "Present")
            att.append({"id": new_id(), "tenant_id": TID, "student_id": d["id"], "date": day, "status": status, "section_id": d["current"]["section_id"],
                        "academic_year_id": ay["id"], "marked_by": "Seed", "marked_at": now_iso(), "note": ""})
        if i in prev_sec:
            for day in prev_days:
                status = "Absent" if random.random() < 0.06 else "Present"
                att.append({"id": new_id(), "tenant_id": TID, "student_id": d["id"], "date": day, "status": status, "section_id": prev_sec[i],
                            "academic_year_id": ay_prev["id"], "marked_by": "Seed", "marked_at": now_iso(), "note": ""})
    await db.attendance.insert_many(att)

    # exams + marks
    exams = []
    for g in (g9, g10):
        exams.append(T({"name": "Unit Test 1", "type": "Unit Test", "grade_id": g["id"], "academic_year_id": ay["id"], "max_marks": 25, "weightage": 1, "start_date": "2026-07-15", "status": "Locked"}))
        exams.append(T({"name": "Mid-Term", "type": "Mid-Term", "grade_id": g["id"], "academic_year_id": ay["id"], "max_marks": 80, "weightage": 2, "start_date": "2026-09-21", "status": "Open"}))
    for g in (g8, g9):
        exams.append(T({"name": "Annual Examination", "type": "Final", "grade_id": g["id"], "academic_year_id": ay_prev["id"], "max_marks": 100, "weightage": 1, "start_date": "2026-03-02", "status": "Locked"}))
    exams.append(T({"name": "Unit Test 1", "type": "Unit Test", "grade_id": g8["id"], "academic_year_id": ay["id"], "max_marks": 25, "weightage": 1, "start_date": "2026-07-15", "status": "Open"}))
    await db.exams.insert_many([dict(e) for e in exams])
    ability = {d["id"]: random.uniform(0.38, 0.95) for d in docs}
    ability[docs[30]["id"]] = 0.3
    marks = []
    for i, d in enumerate(docs):
        for ex in exams:
            if ex["academic_year_id"] == ay["id"]:
                if ex["grade_id"] != d["current"]["grade_id"]:
                    continue
                sec_id = d["current"]["section_id"]
            else:
                if i not in prev_sec or ex["grade_id"] != prev_grade.get(d["current"]["grade_id"]):
                    continue
                sec_id = prev_sec[i]
            for sname, sub in subs.items():
                if ex["name"] == "Mid-Term" and sec_id == sections[("10", "A")]["id"] and sname == "Mathematics":
                    continue
                if ex["grade_id"] == g8["id"] and ex["academic_year_id"] == ay["id"]:
                    continue
                v = max(0, min(1, random.gauss(ability[d["id"]], 0.08)))
                marks.append({"id": new_id(), "tenant_id": TID, "exam_id": ex["id"], "subject_id": sub["id"], "student_id": d["id"], "section_id": sec_id,
                              "marks": round(v * ex["max_marks"]), "absent": False, "entered_by": "Seed", "entered_at": now_iso()})
    await db.marks.insert_many(marks)

    # report cards: previous year published, current year draft for 10-B
    from routes.exams import generate, publish, GenerateIn, PublishIn
    admin_p = Principal({**users["admin"]})
    for key in (("8", "A"), ("9", "A")):
        await generate(GenerateIn(section_id=sections[key]["id"], academic_year_id=ay_prev["id"]), p=admin_p)
    prev_ids = [c["id"] for c in await db.report_cards.find({"tenant_id": TID, "academic_year_id": ay_prev["id"]}, {"_id": 0, "id": 1}).to_list(500)]
    await db.report_cards.update_many({"tenant_id": TID, "academic_year_id": ay_prev["id"]}, {"$set": {"teacher_remark": "Consistent effort through the year. Keep reading widely."}})
    await publish(PublishIn(ids=prev_ids), p=admin_p)
    await generate(GenerateIn(section_id=sections[("10", "B")]["id"], academic_year_id=ay["id"]), p=admin_p)

    # leaves
    t = date.today()
    lv = [(docs[24], 2, 3, "Pending", "Family wedding in Nagpur"), (docs[12], 1, 1, "Pending", "Dental appointment"),
          (docs[8], -9, -8, "Approved", "Fever")]
    for s, a, b, status, reason in lv:
        await db.leaves.insert_one({"id": new_id(), "tenant_id": TID, "student_id": s["id"], "student_name": s["name"], "section_id": s["current"]["section_id"],
                                    "from_date": (t + timedelta(days=a)).isoformat(), "to_date": (t + timedelta(days=b)).isoformat(), "type": "Casual",
                                    "reason": reason, "status": status, "applied_by": s["parent_name"], "created_at": now_iso(),
                                    **({"decided_by": "Meera Iyer"} if status == "Approved" else {})})
        if status == "Approved":
            for k in range(a, b + 1):
                await db.attendance.update_one({"tenant_id": TID, "student_id": s["id"], "date": (t + timedelta(days=k)).isoformat()},
                                               {"$set": {"status": "Leave", "note": "Approved leave"}})

    # admission leads
    stages = ["Enquiry", "Enquiry", "Application", "Application", "Documents", "Verification", "Test/Interview", "Test/Interview",
              "Offer", "Accepted", "Waitlisted", "Waitlisted", "Rejected", "Enquiry"]
    srcs = ["Walk-in", "Website", "Biglyp Referral", "Staff Referral", "Google/Meta Ads", "Open Day", "Alumni Referral", "Phone",
            "Feeder School", "Website", "Social Media", "Newspaper", "Walk-in", "Partner Bank"]
    order = ["Enquiry", "Application", "Documents", "Verification", "Test/Interview", "Offer", "Accepted"]
    for i, stg in enumerate(stages):
        girl = i % 2 == 0
        nm = f"{random.choice(FIRST_G if girl else FIRST_B)} {random.choice(LAST)}"
        g = [g8, g9, g10][i % 3]
        upto = order[: order.index(stg) + 1] if stg in order else order[:5] + [stg]
        start = date.today() - timedelta(days=4 * len(upto) + random.randint(0, 6))
        hist = [{"stage": s_, "at": (start + timedelta(days=4 * k + random.randint(0, 2))).isoformat() + "T10:00:00+00:00", "by": "Pooja Nair", "note": ""} for k, s_ in enumerate(upto)]
        late = stg in order and order.index(stg) >= 4
        await db.leads.insert_one({"id": new_id(), "tenant_id": TID, "ref": f"APP-2026-{i + 1:04d}", "student_name": nm,
                                   "dob": f"{2026 - int(g['name'][6:]) - 5}-0{random.randint(1, 9)}-1{random.randint(0, 9)}", "gender": "Female" if girl else "Male",
                                   "parent_name": f"{random.choice(FIRST_B)} {nm.split()[1]}", "parent_mobile": f"+91 9{random.randint(100000000, 999999999)}",
                                   "parent_email": "", "grade_id": g["id"], "campus_id": campus["id"], "source": srcs[i], "stage": stg, "stage_history": hist,
                                   "previous_school": {"school": random.choice(["Vibgyor High, Balewadi", "DPS Pune", "Bishop's School", "Podar International"]), "board": "CBSE", "last_class": f"Class {int(g['name'][6:]) - 1}", "reason": "Relocation"},
                                   "documents": [{"name": dn, "status": ("Verified" if late else random.choice(["Pending", "Submitted"]))} for dn in ["Birth Certificate", "Aadhaar (optional)", "Previous Report Card", "Transfer Certificate", "Photograph", "Address Proof"]],
                                   "test_score": random.randint(55, 95) if late or stg in ("Waitlisted", "Rejected") else None,
                                   "interview_score": random.randint(60, 95) if late or stg in ("Waitlisted",) else None,
                                   "remarks": [], "ai_score": None, "assigned_to": "Pooja Nair", "medical": "", "created_at": hist[0]["at"]})

    # second tenant for isolation
    await db.tenants.insert_one({"id": TID2, "name": "Apex Competitive Academy", "type": "Coaching Institute", "board": "None", "city": "Kota", "code": "APEXKT",
                                 "status": "Onboarding", "kyc_status": "Under Review", "subscription": ["Admissions", "SIS"], "settings": {"attendance_threshold": 80},
                                 "spoc": {"name": "Neeraj Jain", "email": "admin@apex.demo", "mobile": "+91 99280 00000"}, "created_at": now_iso()})
    await db.users.insert_one(_user("admin@apex.demo", "Neeraj Jain", ["institution_admin"], TID2))
    await db.campuses.insert_one({"id": new_id(), "tenant_id": TID2, "name": "Kota Centre", "address": "Talwandi, Kota", "created_at": now_iso()})


async def seed_timetable():
    if not await db.tenants.find_one({"id": TID}) or await db.timetable_slots.find_one({"tenant_id": TID}):
        return
    from routes.timetable import DEFAULT
    extra = [("priya.nair@greenfield.demo", "Priya Nair", "Mathematics"), ("sameer.khan@greenfield.demo", "Sameer Khan", "Science"),
             ("kavita.joshi@greenfield.demo", "Kavita Joshi", "English"), ("deepak.rao@greenfield.demo", "Deepak Rao", "Hindi")]
    grades = {g["id"]: g["name"][6:] for g in await db.grades.find({"tenant_id": TID}, {"_id": 0}).to_list(50)}
    secs = await db.sections.find({"tenant_id": TID}, {"_id": 0}).to_list(100)
    target = [s["id"] for s in secs if (grades.get(s["grade_id"]), s["name"]) in (("8", "A"), ("10", "B"), ("9", "A"))]
    for email, name, subject in extra:
        if await db.users.find_one({"email": email}):
            continue
        u = _user(email, name, ["teacher"])
        await db.users.insert_one(dict(u))
        sub = await db.subjects.find_one({"tenant_id": TID, "name": subject}, {"_id": 0})
        if sub:
            await db.assignments.update_many({"tenant_id": TID, "subject_id": sub["id"], "section_id": {"$in": target}}, {"$set": {"teacher_id": u["user_id"]}})
    rnd = random.Random(7)
    days = DEFAULT["days"]
    periods = [x["id"] for x in DEFAULT["periods"] if x["type"] == "class"]
    sections = secs
    assigns = await db.assignments.find({"tenant_id": TID}, {"_id": 0}).to_list(500)
    busy, docs, load = set(), [], {}
    for sec in sections:
        mine = [a for a in assigns if a["section_id"] == sec["id"]]
        for d in days:
            order = mine[:]
            rnd.shuffle(order)
            k = 0
            for pid in periods:
                placed = None
                for _ in range(len(order)):
                    a = order[k % len(order)]
                    k += 1
                    if (a["teacher_id"], d, pid) not in busy and load.get((a["teacher_id"], d), 0) < 7:
                        placed = a
                        break
                doc = {"id": new_id(), "tenant_id": TID, "section_id": sec["id"], "day": d, "period_id": pid, "room": f"R-{grades.get(sec['grade_id'], '')}{sec['name']}",
                       "updated_by": "Seed", "updated_at": now_iso()}
                if placed:
                    busy.add((placed["teacher_id"], d, pid))
                    load[(placed["teacher_id"], d)] = load.get((placed["teacher_id"], d), 0) + 1
                    doc.update({"subject_id": placed["subject_id"], "teacher_id": placed["teacher_id"], "label": None})
                else:
                    doc.update({"subject_id": None, "teacher_id": None, "label": rnd.choice(["Library", "Games", "Art & Craft", "Music"])})
                docs.append(doc)
    await db.timetable_slots.insert_many(docs)


async def seed_engagement():
    if not await db.tenants.find_one({"id": TID}) or await db.health_records.find_one({"tenant_id": TID}):
        return
    rnd = random.Random(11)
    for s in await db.students.find({"tenant_id": TID}, {"_id": 0}).to_list(100):
        g = int(s["dob"][:4])
        for i, y in enumerate(["2024-25", "2025-26", "2026-27"]):
            age = int(y[:4]) - g
            h = round(100 + age * 5.2 + rnd.uniform(-4, 4), 1)
            w = round(14 + age * 2.6 + rnd.uniform(-3, 3), 1)
            await db.health_records.insert_one({"id": new_id(), "tenant_id": TID, "student_id": s["id"], "date": f"{y[:4]}-07-1{i}", "height_cm": h, "weight_kg": w,
                                                "bmi": round(w / ((h / 100) ** 2), 1), "vision": "6/6", "notes": "Annual check-up", "academic_year": y, "recorded_by": "School Nurse", "created_at": now_iso()})
    kid = await db.students.find_one({"tenant_id": TID, "parent_email": "parent@greenfield.demo", "user_id": {"$ne": None}}, {"_id": 0})
    if kid:
        for kind, nm, pos in (("Internal", "Inter-house football", "Winner"), ("External", "District athletics 400m", "2nd")):
            await db.activities.insert_one({"id": new_id(), "tenant_id": TID, "student_id": kid["id"], "kind": kind, "category": "Sports", "name": nm, "level": "School" if kind == "Internal" else "District",
                                            "position": pos, "date": "2026-08-20", "academic_year": "2026-27", "recorded_by": "Anita Rao", "created_at": now_iso()})
        await db.achievements.insert_one({"id": new_id(), "tenant_id": TID, "student_id": kid["id"], "student_name": kid["name"], "section_id": kid["current"]["section_id"], "title": "Gold medal, National Science Olympiad (Level 1)",
                                          "category": "Olympiad", "level": "National", "date": "2026-02-10", "description": "Top 1% nationally", "evidence_url": "", "status": "Published", "hall_of_fame": True,
                                          "submitted_by": "Sanjay Mehta", "history": [], "published_at": now_iso(), "created_at": now_iso()})
    await db.principal_messages.insert_one({"id": new_id(), "tenant_id": TID, "title": "Welcome to Term 2", "body": "Dear families, Term 2 begins with the Mid-Term reviews. Please check the timetable and attendance on the portal regularly.",
                                            "audio_url": "", "video_url": "", "audience": "all", "target_ids": [], "author": "Dr. Sunita Kulkarni", "published_at": now_iso(), "created_at": now_iso()})


async def seed_coaching():
    from datetime import date as _d
    if not await db.tenants.find_one({"id": TID2}) or await db.courses.find_one({"tenant_id": TID2}):
        return
    T2 = lambda doc: {"id": new_id(), "tenant_id": TID2, "created_at": now_iso(), **doc}
    teachers = []
    for email, name in [("teacher@apex.demo", "Rohit Sharma"), ("meera.iyer@apex.demo", "Meera Iyer")]:
        u = await db.users.find_one({"email": email}, {"_id": 0}) or _user(email, name, ["teacher"], TID2)
        if not await db.users.find_one({"email": email}):
            await db.users.insert_one(dict(u))
        teachers.append(u["user_id"])
    parent = await db.users.find_one({"email": "parent@apex.demo"}, {"_id": 0}) or _user("parent@apex.demo", "Sunita Verma", ["parent"], TID2)
    if not await db.users.find_one({"email": "parent@apex.demo"}):
        await db.users.insert_one(dict(parent))
    jee = T2({"name": "JEE Main + Advanced (2 years)", "duration_months": 24, "subjects": ["Physics", "Chemistry", "Mathematics"], "description": "Classroom programme for Class 11-12 students"})
    neet = T2({"name": "NEET Foundation", "duration_months": 12, "subjects": ["Physics", "Chemistry", "Biology"], "description": "One-year medical entrance preparation"})
    await db.courses.insert_many([dict(jee), dict(neet)])
    b1 = T2({"course_id": jee["id"], "name": "JEE Morning A1", "days": ["Mon", "Wed", "Fri"], "start_time": "07:00", "end_time": "09:00", "teacher_id": teachers[0], "capacity": 30, "start_date": "2026-04-06"})
    b2 = T2({"course_id": neet["id"], "name": "NEET Evening N1", "days": ["Tue", "Thu", "Sat"], "start_time": "17:00", "end_time": "19:00", "teacher_id": teachers[1], "capacity": 25, "start_date": "2026-04-07"})
    await db.batches.insert_many([dict(b1), dict(b2)])
    names = ["Aditya Verma", "Riya Kapoor", "Karan Singh", "Sneha Gupta", "Arjun Patel", "Tanvi Shah", "Rahul Meena", "Pooja Saini"]
    rnd = random.Random(5)
    studs = []
    for i, n in enumerate(names):
        s = T2({"admission_no": f"APEXKT/2026/{i + 1:04d}", "name": n, "dob": f"2009-0{i % 9 + 1}-1{i}", "parent_name": "Sunita Verma" if i == 0 else f"Parent of {n.split()[0]}",
                "parent_mobile": f"+91 98290 1{i:04d}", "parent_email": "parent@apex.demo" if i == 0 else "", "parent_user_ids": [parent["user_id"]] if i == 0 else [],
                "status": "Active", "admission_date": "2026-04-01", "batch_ids": [b1["id"] if i < 5 else b2["id"]], "current": {}, "enrolments": []})
        studs.append(s)
    await db.students.insert_many([dict(s) for s in studs])
    await db.counters.update_one({"_id": f"{TID2}:admission_no"}, {"$set": {"n": len(studs)}}, upsert=True)
    day_codes = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for b in (b1, b2):
        roster = [s["id"] for s in studs if b["id"] in s["batch_ids"]]
        for k in range(1, 22):
            d = _d.today() - timedelta(days=k)
            if day_codes[d.weekday()] in b["days"]:
                await db.batch_attendance.insert_one(T2({"batch_id": b["id"], "date": d.isoformat(), "marked_by": "Seed",
                                                         "records": {sid: rnd.choices(["P", "A", "L"], [85, 10, 5])[0] for sid in roster}}))


async def seed_part1():
    if await db.prospects.find_one({}):
        return
    await db.academic_years.update_many({"is_current": True}, {"$set": {"status": "Active"}})
    await db.prospects.insert_many([
        {"id": new_id(), "name": "Sunrise Public School", "type": "School", "city": "Nashik", "spoc_name": "Rakesh Jain", "spoc_email": "principal@sunrise.example",
         "spoc_mobile": "+91 98220 11111", "stage": "Demo", "services": ["Admissions", "SIS"], "notes": "Demo scheduled with management", "next_follow_up": "2026-11-05", "owner": "Seed", "created_at": now_iso()},
        {"id": new_id(), "name": "Vidya College of Commerce", "type": "College", "city": "Indore", "spoc_name": "Dr. Anjali Rao", "spoc_email": "office@vidya.example",
         "spoc_mobile": "+91 98260 22222", "stage": "Proposal", "services": ["Full ERP"], "notes": "Proposal sent", "next_follow_up": "2026-11-12", "owner": "Seed", "created_at": now_iso()}])
    camp = await db.campuses.find_one({"tenant_id": TID}, {"_id": 0})
    if camp and not await db.users.find_one({"email": "campus@greenfield.demo"}):
        await db.users.insert_one({**_user("campus@greenfield.demo", "Nisha Kapoor", ["campus_admin"]), "campus_ids": [camp["id"]]})
    await db.tenants.update_one({"id": TID}, {"$set": {"agreement": {"status": "Signed", "signatory": "Dr. Sunita Kulkarni", "signed_on": "2026-04-01"},
                                                     "billing": {"setup_fee": 50000, "monthly_fee": 18000, "cycle": "Monthly"}, "data_import": "Done", "comm_tested": True,
                                                     "compliance": {"dpdpa": True, "rte": True, "ugc_aicte": False, "notes": ""}}})


async def seed_all():
    await seed_demo()
    await seed_superadmin()
    await seed_timetable()
    await seed_engagement()
    await seed_coaching()
    await seed_part1()
    from scripts.enrich_demo import main as enrich_demo
    await enrich_demo()
    import asyncio
    import logging
    from scripts.seed_complete import main as seed_complete

    async def _complete():
        try:
            await seed_complete()
        except Exception:  # demo data must never block start-up
            logging.getLogger("biglyp").exception("Complete demo seed failed")
    _BG.add(asyncio.get_running_loop().create_task(_complete()))
