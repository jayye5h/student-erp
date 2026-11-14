"""One-off demo data enrichment for Greenfield: tops up to 50 students and fills every profile field."""
import asyncio
import os
import random
import sys
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import db, new_id, now_iso  # noqa: E402

TID = "t_greenfield"
TARGET = 50
rnd = random.Random(2026)
BOYS = ["Advait", "Arnav", "Hrithik", "Pranav", "Rudra", "Tanmay", "Veer", "Yuvraj", "Aryan", "Devansh", "Harsh", "Laksh"]
GIRLS = ["Aarohi", "Bhavya", "Charvi", "Gauri", "Janhvi", "Mahi", "Prisha", "Shreya", "Tanvi", "Vaidehi", "Anvi", "Rhea"]
LAST = ["Agarwal", "Bhosale", "Chavan", "Dixit", "Gokhale", "Jadhav", "Khanna", "Mishra", "Pawar", "Sinha", "Thakur", "Wagh"]
MOTHERS = ["Priya", "Sneha", "Kavita", "Deepa", "Anjali", "Meenal", "Rupali", "Swati", "Neha", "Pallavi", "Shweta", "Madhuri"]
JOBS_F = ["Software Engineer", "Chartered Accountant", "Businessman", "Doctor", "Bank Manager", "Civil Engineer", "Government Officer", "Professor", "Architect", "Pharmacist"]
JOBS_M = ["Homemaker", "Teacher", "HR Manager", "Doctor", "Software Engineer", "Interior Designer", "Lawyer", "Banker", "Entrepreneur", "Nurse"]
AREAS = [("Baner", "411045"), ("Aundh", "411007"), ("Kothrud", "411038"), ("Wakad", "411057"), ("Pashan", "411021"), ("Balewadi", "411045"), ("Shivajinagar", "411005"), ("Hinjewadi", "411057")]
SOCIETIES = ["Sai Shraddha Residency", "Pristine Greens", "Kumar Pebble Park", "Rohan Mithila", "Kolte Patil Ivy Estate", "Gera Greensville", "Mont Vert Belair", "Paranjape Blue Ridge"]
ROUTES = ["Route 1 · Baner–Balewadi", "Route 2 · Aundh–Pashan", "Route 3 · Kothrud", "Route 4 · Wakad–Hinjewadi"]
MARKS = ["Mole on left cheek", "Scar on right elbow", "Birthmark on neck", "Mole above right eyebrow", "Small scar on chin"]
PREV = ["Vibgyor High, Balewadi", "Orchid School, Baner", "DPS Pune", "Bishop's School, Camp", "Kendriya Vidyalaya, Pashan", "Euro School, Wakad"]
ACTS = [("Internal", "Sports", "Inter-house athletics 100m", "School"), ("Internal", "Cultural", "Annual day dance", "School"), ("External", "Academic", "Maths Olympiad (SOF)", "National"),
        ("Internal", "Literary", "English debate", "School"), ("External", "Sports", "District chess championship", "District"), ("Internal", "Science", "Science exhibition", "School")]


def phone():
    return f"+91 9{rnd.randint(100000000, 999999999)}"


def profile(s):
    first, last = s["name"].split()[0], s["name"].split()[-1]
    father = s.get("parent_name") or f"{rnd.choice(['Rajesh', 'Amit', 'Sunil', 'Vikas', 'Manoj', 'Nitin'])} {last}"
    mother = f"{rnd.choice(MOTHERS)} {last}"
    area, pin = rnd.choice(AREAS)
    transport = rnd.choice(["School bus", "School bus", "Parent drop", "Private van"])
    return {
        "father_name": father, "mother_name": mother, "father_occupation": rnd.choice(JOBS_F), "mother_occupation": rnd.choice(JOBS_M),
        "father_mobile": s.get("parent_mobile") or phone(), "mother_mobile": phone(), "guardian_relation": "Father",
        "parent_email": s.get("parent_email") or f"{father.split()[0].lower()}.{last.lower()}@example.com",
        "address": f"Flat {rnd.randint(101, 1204)}, {rnd.choice(SOCIETIES)}, {area}, Pune, Maharashtra {pin}", "pincode": pin, "city": "Pune", "state": "Maharashtra",
        "apaar_id": s.get("apaar_id") or str(rnd.randint(10 ** 11, 10 ** 12 - 1)), "aadhaar_masked": f"XXXX-XXXX-{rnd.randint(1000, 9999)}",
        "category": rnd.choice(["General", "General", "OBC", "SC", "ST", "EWS"]), "religion": rnd.choice(["Hindu", "Hindu", "Hindu", "Muslim", "Christian", "Sikh", "Jain", "Buddhist"]),
        "mother_tongue": s.get("mother_tongue") or rnd.choice(["Marathi", "Hindi", "Gujarati", "Tamil", "Bengali"]), "nationality": "Indian",
        "blood_group": s.get("blood_group") or rnd.choice(["A+", "B+", "O+", "AB+", "O-", "A-"]), "identification_mark": rnd.choice(MARKS),
        "transport_mode": transport, "bus_route": rnd.choice(ROUTES) if transport == "School bus" else "",
        "previous_school": s.get("previous_school") or rnd.choice(PREV), "preferred_language": rnd.choice(["en", "en", "hi", "mr"]),
        "emergency_contact": s.get("emergency_contact") or f"{mother} · {phone()}", "annual_income_band": rnd.choice(["5-10 LPA", "10-20 LPA", "20+ LPA"]),
        "medical": s.get("medical") or rnd.choice(["No known conditions", "No known conditions", "Allergic to peanuts", "Wears spectacles", "Mild asthma — inhaler in bag"]),
        "house": s.get("house") or rnd.choice(["Raman", "Tagore", "Kalam", "Bose"]), "gender": s.get("gender"),
    }


async def main():
    await enrich_v1()
    await enrich_v2()


async def enrich_v2():
    t = await db.tenants.find_one({"id": TID})
    if not t or t.get("demo_enriched_v2"):
        return
    ay = await db.academic_years.find_one({"tenant_id": TID, "is_current": True})
    students = await db.students.find({"tenant_id": TID, "status": "Active"}, {"_id": 0}).to_list(500)
    seen = {}
    for s in students:
        e = (s.get("parent_email") or "").lower()
        if e.endswith("@example.com"):
            base = e.split("@")[0]
            seen[base] = seen.get(base, 0) + 1
            if seen[base] > 1:
                await db.students.update_one({"id": s["id"]}, {"$set": {"parent_email": f"{base}{seen[base]}@example.com"}})
    for ex in await db.exams.find({"tenant_id": TID, "academic_year_id": ay["id"]}).to_list(50):
        subs = [x["id"] for x in await db.subjects.find({"tenant_id": TID, "grade_ids": ex["grade_id"]}).to_list(50)] or \
            [x["id"] for x in await db.subjects.find({"tenant_id": TID}).to_list(50)]
        mx = ex.get("max_marks", 25)
        for s in [x for x in students if x["current"]["grade_id"] == ex["grade_id"]]:
            have = set(await db.marks.distinct("subject_id", {"tenant_id": TID, "exam_id": ex["id"], "student_id": s["id"]}))
            ms = [{"id": new_id(), "tenant_id": TID, "exam_id": ex["id"], "subject_id": su, "student_id": s["id"], "section_id": s["current"]["section_id"],
                   "marks": round(mx * rnd.uniform(0.45, 0.98)), "absent": False, "entered_by": "Seed", "entered_at": now_iso()} for su in subs if su not in have]
            if ms:
                await db.marks.insert_many(ms)
    d, end = date(2026, 4, 6), date.today() - timedelta(days=1)
    days = []
    while d <= end:
        if d.weekday() < 5 and not (date(2026, 5, 1) <= d <= date(2026, 6, 7)):
            days.append(d.isoformat())
        d += timedelta(days=1)
    for s in students:
        have = set(await db.attendance.distinct("date", {"tenant_id": TID, "student_id": s["id"]}))
        start = max(s.get("admission_date") or "2026-04-06", "2026-04-06")
        recs = [{"id": new_id(), "tenant_id": TID, "student_id": s["id"], "date": x, "status": rnd.choices(["Present", "Absent", "Late"], [91, 5, 4])[0],
                 "section_id": s["current"]["section_id"], "academic_year_id": ay["id"], "marked_by": "Seed", "marked_at": now_iso(), "note": ""}
                for x in days if x not in have and x >= start]
        if recs:
            await db.attendance.insert_many(recs)
    await db.tenants.update_one({"id": TID}, {"$set": {"demo_enriched_v2": True}})
    print("v2 enrichment done", len(days), "school days")


async def enrich_v1():
    t = await db.tenants.find_one({"id": TID})
    if not t or t.get("demo_enriched"):
        print("nothing to do")
        return
    ay = await db.academic_years.find_one({"tenant_id": TID, "is_current": True})
    sections = await db.sections.find({"tenant_id": TID}, {"_id": 0}).to_list(50)
    att_dates = sorted(await db.attendance.distinct("date", {"tenant_id": TID, "academic_year_id": ay["id"]}))
    active = await db.students.count_documents({"tenant_id": TID, "status": "Active"})
    new_ids = []
    for i in range(max(0, TARGET - active)):
        counts = {s["id"]: await db.students.count_documents({"tenant_id": TID, "status": "Active", "current.section_id": s["id"]}) for s in sections}
        sec = min(sections, key=lambda s: counts[s["id"]])
        last_roll = await db.students.find({"tenant_id": TID, "current.section_id": sec["id"]}).sort("current.roll_no", -1).limit(1).to_list(1)
        roll = (last_roll[0]["current"].get("roll_no") or 0) + 1 if last_roll else 1
        girl = i % 2 == 0
        name = f"{rnd.choice(GIRLS if girl else BOYS)} {rnd.choice(LAST)}"
        grade = await db.grades.find_one({"id": sec["grade_id"]})
        age = 15 if "10" in grade["name"] else 14 if "9" in grade["name"] else 13
        dob = date(2026 - age, rnd.randint(1, 12), rnd.randint(1, 28)).isoformat()
        n = (await db.counters.find_one_and_update({"_id": f"{TID}:admission_no"}, {"$inc": {"n": 1}}, upsert=True, return_document=True))["n"]
        enr = {"academic_year_id": ay["id"], "academic_year": ay["name"], "grade_id": sec["grade_id"], "section_id": sec["id"], "roll_no": roll, "status": "Active"}
        sid = new_id("stu_")
        await db.students.insert_one({
            "id": sid, "tenant_id": TID, "created_at": now_iso(), "admission_no": f"{t['code']}/2026/{n:04d}", "name": name, "dob": dob,
            "gender": "Female" if girl else "Male", "parent_name": f"{rnd.choice(['Rajesh', 'Amit', 'Sunil', 'Vikas', 'Manoj', 'Nitin'])} {name.split()[1]}",
            "parent_mobile": phone(), "parent_email": "", "parent_user_ids": [], "user_id": None, "status": "Active", "admission_date": "2026-04-06",
            "current": enr, "enrolments": [enr], "previous_records": [], "onboarding": [{"item": k, "done": True} for k in ("Pending document uploads", "Health declaration & emergency contact", "Transport opt-in", "Uniform & books")]})
        new_ids.append(sid)
        recs = [{"id": new_id(), "tenant_id": TID, "student_id": sid, "date": d, "status": rnd.choices(["Present", "Absent", "Late"], [90, 6, 4])[0],
                 "section_id": sec["id"], "academic_year_id": ay["id"], "marked_by": "Seed", "marked_at": now_iso(), "note": ""} for d in att_dates if d >= "2026-04-06"]
        if recs:
            await db.attendance.insert_many(recs)
        for ex in await db.exams.find({"tenant_id": TID, "grade_id": sec["grade_id"], "academic_year_id": ay["id"]}).to_list(20):
            subs = await db.marks.distinct("subject_id", {"tenant_id": TID, "exam_id": ex["id"]})
            mx = ex.get("max_marks", 25)
            ms = [{"id": new_id(), "tenant_id": TID, "exam_id": ex["id"], "subject_id": su, "student_id": sid, "section_id": sec["id"],
                   "marks": round(mx * rnd.uniform(0.45, 0.98)), "absent": False, "entered_by": "Seed", "entered_at": now_iso()} for su in subs]
            if ms:
                await db.marks.insert_many(ms)
    all_students = await db.students.find({"tenant_id": TID, "status": "Active"}, {"_id": 0}).sort("admission_no", 1).to_list(200)
    for k, s in enumerate(all_students, 1):
        await db.students.update_one({"id": s["id"]}, {"$set": {**profile(s), "student_code": s.get("student_code") or f"STU{k:05d}"}})
        if not await db.health_records.find_one({"tenant_id": TID, "student_id": s["id"], "academic_year": ay["name"]}):
            h = rnd.uniform(140, 172)
            w = rnd.uniform(35, 62)
            await db.health_records.insert_one({"id": new_id(), "tenant_id": TID, "student_id": s["id"], "date": "2026-07-15", "height_cm": round(h, 1), "weight_kg": round(w, 1),
                                                "bmi": round(w / (h / 100) ** 2, 1), "vision": rnd.choice(["6/6", "6/6", "6/9"]), "notes": "Annual check-up", "academic_year": ay["name"],
                                                "recorded_by": "School Nurse", "created_at": now_iso()})
        if not await db.activities.find_one({"tenant_id": TID, "student_id": s["id"]}):
            kind, cat, nm, lvl = rnd.choice(ACTS)
            await db.activities.insert_one({"id": new_id(), "tenant_id": TID, "student_id": s["id"], "kind": kind, "category": cat, "name": nm, "level": lvl,
                                            "position": rnd.choice(["Participant", "Winner", "Runner-up", "3rd", "Merit"]), "date": f"2026-0{rnd.randint(7, 9)}-{rnd.randint(10, 28)}",
                                            "academic_year": ay["name"], "recorded_by": "Class Teacher", "created_at": now_iso()})
    for s in rnd.sample(all_students, 6):
        d0 = date(2026, rnd.randint(7, 10), rnd.randint(1, 20))
        await db.leaves.insert_one({"id": new_id(), "tenant_id": TID, "student_id": s["id"], "student_name": s["name"], "section_id": s["current"]["section_id"],
                                    "from_date": d0.isoformat(), "to_date": (d0 + timedelta(days=rnd.randint(0, 2))).isoformat(),
                                    "type": rnd.choice(["Medical", "Family emergency", "Casual"]), "reason": rnd.choice(["Viral fever", "Family wedding", "Dental appointment"]),
                                    "status": rnd.choice(["Approved", "Approved", "Pending"]), "applied_by": s["parent_name"], "created_at": now_iso()})
    staff = await db.users.find({"tenant_id": TID, "roles": {"$nin": ["parent", "student", "alumni"]}, "staff_id": {"$exists": False}}, {"_id": 0}).sort("created_at", 1).to_list(200)
    for k, u in enumerate(staff, 1):
        await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"staff_id": f"EMP{k:04d}"}})
    await db.counters.update_one({"_id": f"{TID}:staff_id"}, {"$set": {"n": len(staff)}}, upsert=True)
    await db.counters.update_one({"_id": f"{TID}:student_id"}, {"$set": {"n": len(all_students)}}, upsert=True)
    await db.tenants.update_one({"id": TID}, {"$set": {"demo_enriched": True}})
    print("added", len(new_ids), "students; enriched", len(all_students))


if __name__ == "__main__":
    asyncio.run(main())
