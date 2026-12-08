"""Seed school events calendar and parent SMS / in-app notification history (demo)."""
import asyncio
import random
from datetime import date, datetime, timedelta, timezone

from core import db, new_id, now_iso

TODAY = date.today()


def ev(title, cat, start, end="", st="", et="", venue="", desc="", grades=None):
    return {"title": title, "category": cat, "start_date": start, "end_date": end, "start_time": st, "end_time": et,
            "venue": venue, "description": desc, "grade_ids": grades or []}


SCHOOL = [
    ev("School reopens after summer break", "School opening", "2026-06-15", st="08:00", venue="Main campus", desc="Classes resume for all grades. Regular timetable from day one."),
    ev("New session begins", "School opening", "2026-04-01", st="08:00", desc="Orientation for new students and parents in the auditorium."),
    ev("Summer vacation", "Vacation", "2026-05-01", "2026-06-14", desc="School closed for summer break."),
    ev("Independence Day celebration", "Celebration", "2026-08-15", st="08:00", et="10:00", venue="School ground", desc="Flag hoisting, march past and cultural programme."),
    ev("Independence Day", "Holiday", "2026-08-15"),
    ev("Raksha Bandhan celebration", "Celebration", "2026-08-27", st="11:00", venue="Classrooms"),
    ev("Teachers' Day", "Celebration", "2026-09-05", st="09:00", et="12:30", venue="Auditorium", desc="Students host the day; special assembly for teachers."),
    ev("Ganesh Chaturthi", "Holiday", "2026-09-14"),
    ev("Inter-house Quiz Championship", "Inter-house", "2026-09-19", st="10:00", et="13:00", venue="Auditorium", desc="Raman, Tagore, Bose and Kalam houses compete in 6 rounds."),
    ev("Gandhi Jayanti", "Holiday", "2026-10-02"),
    ev("Dussehra break", "Vacation", "2026-10-19", "2026-10-21"),
    ev("Diwali vacation", "Vacation", "2026-11-07", "2026-11-11", desc="School closed for Diwali."),
    ev("Children's Day carnival", "Celebration", "2026-11-14", st="09:00", et="14:00", venue="School ground", desc="Games, food stalls and a magic show."),
    ev("Annual Sports Day", "Sports", "2026-12-12", st="07:30", et="13:00", venue="Balewadi Stadium", desc="Track events, relays, house march past and prize distribution. Parents are welcome."),
    ev("Inter-house Football Finals", "Inter-house", "2026-12-05", st="15:00", et="17:00", venue="School ground"),
    ev("Science Exhibition", "Monthly activity", "2026-12-18", st="10:00", et="14:00", venue="Science block", desc="Working models by Classes 6-10."),
    ev("Christmas celebration", "Celebration", "2026-12-24", st="10:00", venue="Auditorium"),
    ev("Winter break", "Vacation", "2026-12-25", "2027-01-01", desc="School closed for winter break."),
    ev("Annual Concert - 'Rhythms of India'", "Cultural", "2027-01-16", st="17:30", et="20:30", venue="Ganesh Kala Krida Manch", desc="Music, dance and drama by all houses. Entry by pass."),
    ev("Republic Day", "Holiday", "2027-01-26"),
    ev("Republic Day parade", "Celebration", "2027-01-26", st="08:00", venue="School ground"),
    ev("Inter-house Debate", "Inter-house", "2027-01-22", st="11:00", venue="Auditorium"),
    ev("Basant Panchami - Saraswati Puja", "Celebration", "2027-02-11", st="09:00"),
    ev("Pre-board examinations (Class 10)", "Examination", "2027-01-05", "2027-01-16", st="09:30", desc="Pre-board papers for Class 10."),
    ev("Annual examinations", "Examination", "2027-03-02", "2027-03-14", st="09:30", desc="Annual exams for all classes. Date sheet published on the app."),
    ev("Result day & PTM", "Meeting", "2027-03-28", st="09:00", et="13:00", venue="Classrooms"),
    ev("Half-yearly examinations", "Examination", "2026-09-22", "2026-10-03", st="09:30"),
    ev("Unit Test 1", "Examination", "2026-07-15", "2026-07-20", st="10:00"),
    ev("Parent-Teacher Meeting", "Meeting", "2026-10-10", st="09:00", et="12:00", venue="Classrooms"),
    ev("Monthly birthday celebration", "Monthly activity", "2026-11-28", st="12:30", venue="Classrooms"),
    ev("Monthly birthday celebration", "Monthly activity", "2026-12-19", st="12:30", venue="Classrooms"),
    ev("Van Mahotsav - tree plantation", "Monthly activity", "2026-07-04", st="09:00", venue="School garden"),
    ev("International Yoga Day", "Sports", "2026-06-21", st="07:00", venue="School ground"),
    ev("Inter-school Athletics Meet", "Sports", "2026-11-21", st="08:00", venue="Shiv Chhatrapati Sports Complex"),
    ev("SOF International Maths Olympiad", "Competitive exam", "2026-12-10", st="10:00", et="11:00", venue="Exam hall", desc="Registered students only. Carry admit card."),
    ev("NTSE Stage 1", "Competitive exam", "2026-11-15", st="10:00", venue="Exam centre"),
    ev("National Science Olympiad", "Competitive exam", "2027-01-20", st="10:00", venue="Exam hall"),
    ev("Field trip - Science Park", "Monthly activity", "2026-08-08", st="08:30", et="15:00", venue="Pimpri Science Park"),
    ev("Holi", "Holiday", "2027-03-22"),
    ev("Annual Day rehearsal", "Cultural", "2027-01-12", "2027-01-15", st="14:00", venue="Auditorium"),
]
INSTITUTE = [
    ev("Odd semester begins", "School opening", "2026-07-20", st="09:00", desc="Classes resume for all programmes."),
    ev("Orientation for first-year students", "School opening", "2026-07-18", st="10:00", venue="Main auditorium"),
    ev("Independence Day", "Holiday", "2026-08-15"),
    ev("Techfest 'Innovate 2026'", "Cultural", "2026-10-15", "2026-10-17", st="10:00", venue="Exhibition block", desc="Hackathon, robotics and startup expo."),
    ev("Diwali break", "Vacation", "2026-11-07", "2026-11-11"),
    ev("Mid semester examinations", "Examination", "2026-09-21", "2026-09-26", st="10:00"),
    ev("End semester examinations", "Examination", "2026-12-01", "2026-12-15", st="10:00"),
    ev("Annual Sports Meet", "Sports", "2027-02-06", "2027-02-07", st="08:00", venue="Sports complex"),
    ev("Placement drive - TCS", "Other", "2026-12-18", st="09:00", venue="Placement cell"),
    ev("Winter break", "Vacation", "2026-12-24", "2027-01-03"),
    ev("Even semester begins", "School opening", "2027-01-04", st="09:00"),
    ev("Republic Day", "Holiday", "2027-01-26"),
    ev("Cultural fest 'Zeitgeist'", "Cultural", "2027-03-05", "2027-03-07", st="16:00", venue="Open air theatre"),
    ev("GATE 2027", "Competitive exam", "2027-02-01", desc="Exam centres as per admit card."),
    ev("Inter-department cricket league", "Inter-house", "2026-12-20", st="08:00", venue="Cricket ground"),
    ev("JEE Main session 1", "Competitive exam", "2027-01-22", "2027-01-30", desc="Mock test series runs alongside."),
    ev("Full-length mock test", "Examination", "2026-12-13", st="09:00", et="12:00", venue="Hall A"),
    ev("Parent-teacher meeting", "Meeting", "2026-12-19", st="10:00", venue="Seminar hall"),
]

SMS = [
    ("fee.reminder", "Dear Parent, Term 3 fee of Rs {amt} for {name} is due on {due}. Pay on the Biglyp app to avoid late fee. [{code}]"),
    ("fee.payment", "Payment of Rs {amt} received towards {name}'s Term 2 fee. Receipt no. RCPT-{rno}. Thank you. [{code}]"),
    ("activity.payment", "Rs 1,500 received for {name}'s inter-school athletics registration. Thank you. [{code}]"),
    ("activity.reminder", "Reminder: the Annual Concert costume fee of Rs 800 for {name} is due by Friday. [{code}]"),
    ("announcement", "School will remain closed tomorrow due to heavy rain. Online classes will be held as per timetable. [{code}]"),
    ("event", "Annual Sports Day on 12 Dec at Balewadi Stadium, 7:30 AM. {name} should report in house T-shirt. [{code}]"),
    ("holiday", "Diwali vacation from 7 to 11 Nov. School reopens on 12 Nov. Happy Diwali! [{code}]"),
    ("exam.datesheet", "Half-yearly exam date sheet for {name} is published on the app. Exams start 22 Sep. [{code}]"),
    ("attendance.absent", "{name} was marked absent today. Please submit a leave request on the app if not already done. [{code}]"),
    ("event", "PTM on Saturday 9 AM to 12 PM. Please meet the class teacher for {name}'s progress review. [{code}]"),
    ("fee.reminder", "Final reminder: transport fee for {name} is overdue. Please clear the dues by 30 Nov. [{code}]"),
    ("announcement", "New uniform guidelines from 1 Dec are now on the app under Circulars. [{code}]"),
]
INAPP = [
    ("event.broadcast", "Annual Sports Day on 12 Dec at Balewadi Stadium. Parents are welcome."),
    ("holiday.broadcast", "Winter break from 25 Dec to 1 Jan. School reopens on 2 Jan."),
    ("exam.broadcast", "Annual examinations from 2 Mar. The date sheet is available on the app."),
    ("fee.broadcast", "Term 3 fee is due on 10 Jan. Pay via the Biglyp app."),
    ("announcement.broadcast", "The school bus timings change from Monday. Check the Transport section."),
]


async def seed_events(tid, rows):
    if await db.events.count_documents({"tenant_id": tid}):
        return 0
    await db.events.insert_many([{**e, "id": new_id(), "tenant_id": tid, "created_by": "Seed", "is_deleted": False, "created_at": now_iso()} for e in rows])
    return len(rows)


async def seed_messages(tid):
    if await db.notifications.count_documents({"tenant_id": tid, "seed": "family"}):
        return 0
    t = await db.tenants.find_one({"id": tid}, {"_id": 0, "code": 1})
    code = (t or {}).get("code", "BIGLYP")
    studs = await db.students.find({"tenant_id": tid, "parent_user_ids.0": {"$exists": True}}, {"_id": 0}).to_list(500)
    docs = []
    for s in studs:
        random.seed(s["id"])
        for i, (evn, tpl) in enumerate(random.sample(SMS, 9)):
            at = datetime.now(timezone.utc) - timedelta(days=random.randint(1, 150), hours=random.randint(0, 10))
            st = "Failed: number unreachable" if random.random() < 0.12 else "Delivered"
            docs.append({"id": new_id(), "tenant_id": tid, "channel": "sms", "event": evn, "to": s.get("parent_mobile", ""),
                         "student_id": s["id"], "student_name": s["name"], "status": st, "seed": "family", "created_at": at.isoformat(),
                         "message": tpl.format(name=s["name"].split()[0], amt=random.choice(["18,500", "12,000", "9,750"]), due="10 Jan", rno=random.randint(10000, 99999), code=code)})
        for evn, msg in INAPP:
            at = datetime.now(timezone.utc) - timedelta(days=random.randint(0, 20), hours=random.randint(0, 10))
            docs.append({"id": new_id(), "tenant_id": tid, "channel": "in_app", "event": evn, "to": s.get("parent_name", ""), "student_id": s["id"],
                         "student_name": s["name"], "status": "Delivered", "seed": "family", "created_at": at.isoformat(), "message": msg})
    if docs:
        await db.notifications.insert_many(docs)
    return len(docs)


async def main():
    for tid, rows in (("t_greenfield", SCHOOL), ("t_chitkara", INSTITUTE), ("t_apex", INSTITUTE[5:])):
        print(tid, "events", await seed_events(tid, rows), "messages", await seed_messages(tid))


if __name__ == "__main__":
    asyncio.run(main())
