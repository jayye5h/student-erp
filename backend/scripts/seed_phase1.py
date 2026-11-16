"""Demo data for Part 3 Phase 1 (Daily Academics & Parent Comms) for Greenfield.
Idempotent: safe to re-run; skips if already seeded (tenant.phase1_seeded).
Creates homework (+ submissions/evaluations), diary entries, circulars and in-app notifications.
"""
import asyncio
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import db, new_id  # noqa: E402

TID = "t_greenfield"
rnd = random.Random(2026)


def iso(dt):
    return dt.replace(tzinfo=timezone.utc).isoformat()


def dstr(d):
    return d.isoformat()


HW = {
    "Mathematics": [("Algebra worksheet 4", "Solve Q1–Q15 from the worksheet. Show all steps clearly.", 20),
                    ("Trigonometry practice set", "Complete the practice set on heights & distances.", 15)],
    "Science": [("Chapter 6: Light — diagram", "Draw and label a ray diagram for a convex lens. Submit a photo.", 10),
                ("Periodic table quiz prep", "Revise groups 1–2 and halogens for Friday's quiz.", None)],
    "English": [("Essay: My role model", "Write a 250-word essay. Upload as PDF or type below.", 10),
                ("Reading log — Week 3", "Log the chapters you read and one line about each.", None)],
    "Social Science": [("Map work: Rivers of India", "Mark 10 major rivers on the outline map.", 10)],
    "Hindi": [("व्याकरण अभ्यास", "पाठ 4 के प्रश्न 1-8 हल करें।", 10)],
}
DIARY = [
    ("Homework summary", "Today's homework", "Maths worksheet 4 and Science ray-diagram. Due in 2 days."),
    ("Class notes", "Covered in class", "Completed Light — reflection & refraction. Notes shared on board."),
    ("Teacher remark", "Great participation", "The class did very well in today's group activity."),
    ("Behaviour observation", "Please note", "A few students were late after lunch. Kindly ensure punctuality."),
    ("Reminder", "PTM on Saturday", "Parent-teacher meeting this Saturday 10 AM. Please confirm attendance."),
]
CIRCULARS = [
    ("all", "Annual Sports Day — 15th July", "Dear parents and students, our Annual Sports Day will be held on 15th July at the main ground from 8 AM. All students must report in their house T-shirts. Refreshments will be provided."),
    ("parents", "Fee-free summer reading challenge", "We are excited to launch a summer reading challenge. Encourage your child to read at least 5 books over the break and log them in the diary."),
    ("staff", "Staff meeting — Monday 8 AM", "All teaching staff are requested to attend the monthly review meeting in the conference room."),
    ("students", "Science exhibition registrations open", "Register for the inter-house science exhibition by this Friday with your class teacher."),
]


async def main(tid=TID):
    t = await db.tenants.find_one({"id": tid}, {"_id": 0})
    if not t:
        print("Greenfield tenant not found; nothing seeded")
        return
    if t.get("phase1_seeded"):
        print("Phase 1 demo data already present; skipping")
        return

    sections = await db.sections.find({"tenant_id": tid}, {"_id": 0}).to_list(200)
    subjects = {s["id"]: s["name"] for s in await db.subjects.find({"tenant_id": tid}, {"_id": 0}).to_list(200)}
    name_to_subject = {v: k for k, v in subjects.items()}
    assignments = await db.assignments.find({"tenant_id": tid}, {"_id": 0}).to_list(500)
    teachers = {u["user_id"]: u["name"] for u in await db.users.find({"tenant_id": tid, "roles": "teacher"}, {"_id": 0}).to_list(200)}
    sec_by_id = {s["id"]: s for s in sections}
    students = await db.students.find({"tenant_id": tid, "status": "Active"}, {"_id": 0}).to_list(1000)
    by_sec = {}
    for s in students:
        by_sec.setdefault((s.get("current") or {}).get("section_id"), []).append(s)

    today = date.today()
    hw_docs, sub_docs, notif_docs = [], [], []

    # Homework per assignment (limit to a handful of sections to keep it readable)
    target_secs = [a for a in assignments if a["section_id"] in sec_by_id][:14]
    for a in target_secs:
        subj_name = subjects.get(a["subject_id"])
        if subj_name not in HW:
            HW[subj_name] = [(f"{subj_name}: problem set 1", "Solve the problem set discussed in class and submit before the due date.", 20),
                             (f"{subj_name}: reading & notes", "Read the next chapter and prepare short notes for discussion.", None)]
        sec = sec_by_id[a["section_id"]]
        tname = teachers.get(a["teacher_id"], "Teacher")
        for i, (title, desc, mx) in enumerate(HW[subj_name]):
            due = today + timedelta(days=rnd.choice([-3, -1, 2, 4, 6]))
            status = "Closed" if due < today and rnd.random() < 0.4 else "Open"
            hid = new_id()
            created = datetime.utcnow() - timedelta(days=rnd.randint(1, 6))
            hw_docs.append({
                "id": hid, "tenant_id": tid, "created_at": iso(created), "section_id": a["section_id"],
                "grade_id": sec["grade_id"], "subject_id": a["subject_id"], "title": title, "description": desc,
                "due_date": dstr(due), "max_marks": mx, "attachments": [], "recurring": "None",
                "status": status, "teacher_id": a["teacher_id"], "teacher": tname,
            })
            # submissions from ~60% of students in the section
            kids = by_sec.get(a["section_id"], [])
            for st in kids:
                if rnd.random() > 0.6:
                    continue
                late = due < today and rnd.random() < 0.3
                sstatus = rnd.choice(["Submitted", "Submitted", "Evaluated"])
                sd = {
                    "id": new_id(), "tenant_id": tid, "created_at": iso(created + timedelta(days=1)),
                    "homework_id": hid, "student_id": st["id"], "student_name": st["name"],
                    "section_id": a["section_id"], "text": "Completed as instructed.", "link": "",
                    "attachments": [], "submitted_at": iso(created + timedelta(days=1)),
                    "status": sstatus, "late": late, "submitted_by": st.get("parent_name") or st["name"],
                }
                if sstatus == "Evaluated":
                    sd["marks"] = round(rnd.uniform(0.6, 1.0) * (mx or 10), 1)
                    sd["comments"] = rnd.choice(["Well done!", "Good effort.", "Neat work.", "Revise steps."])
                    sd["evaluated_by"] = tname
                    sd["evaluated_at"] = iso(created + timedelta(days=2))
                sub_docs.append(sd)
            # in-app notification to students
            for st in kids:
                notif_docs.append({
                    "id": new_id(), "tenant_id": tid, "channel": "in_app", "event": "homework.assigned",
                    "to": st.get("parent_name") or "", "student_id": st["id"], "student_name": st["name"],
                    "message": f'New homework "{title}" assigned, due {dstr(due)}.', "status": "Delivered",
                    "created_at": iso(created),
                })

    # Diary entries for class-teacher sections
    diary_docs = []
    class_secs = [s for s in sections if s.get("class_teacher_id")][:8]
    for sec in class_secs:
        tname = teachers.get(sec["class_teacher_id"], "Class Teacher")
        for cat, title, content in rnd.sample(DIARY, k=min(3, len(DIARY))):
            d = today - timedelta(days=rnd.randint(0, 5))
            entry_id = new_id()
            kids = by_sec.get(sec["id"], [])
            acks = [{"student_id": k["id"], "by": k.get("parent_name") or k["name"],
                     "at": iso(datetime.utcnow() - timedelta(hours=rnd.randint(1, 40)))}
                    for k in kids if rnd.random() < 0.4]
            diary_docs.append({
                "id": entry_id, "tenant_id": tid, "created_at": iso(datetime.utcnow() - timedelta(days=rnd.randint(0, 5))),
                "section_id": sec["id"], "grade_id": sec["grade_id"], "date": dstr(d), "category": cat,
                "title": title, "content": content, "subject_id": "", "teacher_id": sec["class_teacher_id"],
                "teacher": tname, "acks": acks,
            })

    # Circulars (admin author) + one teacher circular
    admin = await db.users.find_one({"tenant_id": tid, "roles": "institution_admin"}, {"_id": 0})
    princ = await db.users.find_one({"tenant_id": tid, "roles": "principal"}, {"_id": 0})
    author = admin or princ
    circ_docs = []
    if author:
        for aud, title, content in CIRCULARS:
            circ_docs.append({
                "id": new_id(), "tenant_id": tid, "created_at": iso(datetime.utcnow() - timedelta(days=rnd.randint(0, 10))),
                "title": title, "content": content, "from_date": "", "to_date": "", "audience": aud,
                "target_ids": [], "attachments": [], "author": author["name"], "author_id": author["user_id"],
                "reads": [], "published_at": iso(datetime.utcnow() - timedelta(days=rnd.randint(0, 10))),
            })
    # a section-targeted circular by a class teacher
    if class_secs:
        sec = class_secs[0]
        tname = teachers.get(sec["class_teacher_id"], "Class Teacher")
        circ_docs.append({
            "id": new_id(), "tenant_id": tid, "created_at": iso(datetime.utcnow() - timedelta(days=1)),
            "title": "Class notice: bring colour pencils tomorrow",
            "content": "Please ensure your child brings a set of colour pencils for tomorrow's art-integrated activity.",
            "from_date": "", "to_date": "", "audience": "section", "target_ids": [sec["id"]], "attachments": [],
            "author": tname, "author_id": sec["class_teacher_id"], "reads": [], "published_at": iso(datetime.utcnow() - timedelta(days=1)),
        })

    if hw_docs:
        await db.homework.insert_many([dict(d) for d in hw_docs])
    if sub_docs:
        await db.homework_submissions.insert_many([dict(d) for d in sub_docs])
    if diary_docs:
        await db.diary_entries.insert_many([dict(d) for d in diary_docs])
    if circ_docs:
        await db.circulars.insert_many([dict(d) for d in circ_docs])
    if notif_docs:
        await db.notifications.insert_many([dict(d) for d in notif_docs])
    await db.tenants.update_one({"id": tid}, {"$set": {"phase1_seeded": True}})
    print(f"Seeded: {len(hw_docs)} homework, {len(sub_docs)} submissions, {len(diary_docs)} diary, {len(circ_docs)} circulars, {len(notif_docs)} notifications")


if __name__ == "__main__":
    asyncio.run(main())
