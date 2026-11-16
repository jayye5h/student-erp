"""Demo data for Part 4 modules (Library, Transport, Forms/Certificates, Helpdesk) for Greenfield.
Idempotent via tenant.phase2_seeded.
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
rnd = random.Random(44)


def iso(dt):
    return dt.replace(tzinfo=timezone.utc).isoformat()


BOOKS = [
    ("Wings of Fire", "A.P.J. Abdul Kalam", "9788173711466", "Biography", 4),
    ("The Secret Garden", "Frances Hodgson Burnett", "9780141321066", "Fiction", 3),
    ("A Brief History of Time", "Stephen Hawking", "9780553380163", "Science", 2),
    ("NCERT Mathematics X", "NCERT", "9788174506528", "Textbook", 10),
    ("The Diary of a Young Girl", "Anne Frank", "9780553296983", "Biography", 3),
    ("Harry Potter and the Philosopher's Stone", "J.K. Rowling", "9780747532699", "Fiction", 5),
    ("Indian Polity", "M. Laxmikanth", "9789390252275", "Reference", 2),
    ("Malgudi Days", "R.K. Narayan", "9780140185430", "Fiction", 4),
]
ROUTES = [
    ("Route 1 — North City", "KA-01-AB-1234", "Ramesh Kumar", "+919812345671", "Suresh Yadav", "+919812345672",
     [("Green Park", "07:10"), ("City Center", "07:25"), ("North Gate", "07:40"), ("School", "07:55")]),
    ("Route 2 — Lake View", "KA-01-CD-5678", "Mahesh Rao", "+919812345673", "Dinesh Patil", "+919812345674",
     [("Lake View Apartments", "07:00"), ("Market Square", "07:20"), ("Temple Road", "07:35"), ("School", "07:55")]),
    ("Route 3 — East Enclave", "KA-01-EF-9012", "Vijay Singh", "+919812345675", "Anil Verma", "+919812345676",
     [("East Enclave", "06:55"), ("Riverside", "07:15"), ("Old Town", "07:35"), ("School", "07:55")]),
]
FORM_TYPES = ["Bonafide Certificate", "Character Certificate", "Authority Letter", "Bus Pass Letter"]
TICKETS = [
    ("Unable to see report card", "Academics", "My child's term-1 report card is not visible in the portal."),
    ("Bus running late", "Transport", "The bus on Route 1 has been 20 minutes late for the past three days."),
    ("Library book renewal", "Library", "Can we renew 'Wings of Fire' for another week?"),
    ("App login issue", "Technical", "I am unable to log in on my phone, it shows invalid password."),
]


async def main(tid=TID):
    t = await db.tenants.find_one({"id": tid}, {"_id": 0})
    if not t:
        print("Greenfield tenant not found")
        return
    if t.get("phase2_seeded"):
        print("Phase 2 demo data already present; skipping")
        return

    students = await db.students.find({"tenant_id": tid, "status": "Active"}, {"_id": 0}).to_list(1000)
    if not students:
        print("No students; skipping")
        return

    # Library books
    books = []
    for title, author, isbn, cat, copies in BOOKS:
        books.append({"id": new_id(), "tenant_id": tid, "created_at": iso(datetime.utcnow()), "title": title,
                      "author": author, "isbn": isbn, "category": cat, "copies": copies, "available": copies})
    # Loans from some books to some students
    loans = []
    today = date.today()
    for st in rnd.sample(students, k=min(18, len(students))):
        bk = rnd.choice(books)
        if bk["available"] < 1:
            continue
        issued = today - timedelta(days=rnd.randint(2, 25))
        due = issued + timedelta(days=14)
        overdue = due < today and rnd.random() < 0.5
        returned = (not overdue) and rnd.random() < 0.4
        bk["available"] -= 0 if returned else 1
        if returned:
            fine = 0
        else:
            fine = max(0, (today - due).days) * 2
        loans.append({"id": new_id(), "tenant_id": tid, "created_at": iso(datetime.utcnow() - timedelta(days=rnd.randint(0, 20))),
                      "book_id": bk["id"], "book_title": bk["title"], "student_id": st["id"], "student_name": st["name"],
                      "section_id": (st.get("current") or {}).get("section_id"), "issued_on": issued.isoformat(),
                      "due_date": due.isoformat(), "status": "Returned" if returned else "Issued",
                      "returned_on": today.isoformat() if returned else "", "fine": fine, "issued_by": "Librarian", "renewals": []})
    # Book requests
    lib_reqs = []
    for st in rnd.sample(students, k=min(4, len(students))):
        lib_reqs.append({"id": new_id(), "tenant_id": tid, "created_at": iso(datetime.utcnow()),
                         "title": rnd.choice(["Percy Jackson", "The Alchemist", "Atomic Habits", "Sapiens"]),
                         "author": "", "note": "Requested by parent", "student_id": st["id"],
                         "student_name": st["name"], "status": "Open", "requested_by": st.get("parent_name") or st["name"]})

    # Transport routes + assignments
    routes = []
    for name, veh, dn, dp, hn, hp, stops in ROUTES:
        routes.append({"id": new_id(), "tenant_id": tid, "created_at": iso(datetime.utcnow()), "name": name,
                       "vehicle_no": veh, "driver_name": dn, "driver_phone": dp, "helper_name": hn, "helper_phone": hp,
                       "stops": [{"name": s, "time": tm} for s, tm in stops]})
    assigns = []
    for st in rnd.sample(students, k=min(20, len(students))):
        rt = rnd.choice(routes)
        stop = rnd.choice(rt["stops"][:-1])["name"]
        assigns.append({"id": new_id(), "tenant_id": tid, "created_at": iso(datetime.utcnow()), "student_id": st["id"],
                        "student_name": st["name"], "section_id": (st.get("current") or {}).get("section_id"),
                        "route_id": rt["id"], "route_name": rt["name"], "stop": stop})

    # Form / certificate requests
    forms = []
    statuses = ["Pending", "Pending", "Approved", "Issued", "Rejected"]
    for st in rnd.sample(students, k=min(8, len(students))):
        typ = rnd.choice(FORM_TYPES)
        status = rnd.choice(statuses)
        hist = [{"status": "Pending", "by": st.get("parent_name") or st["name"], "at": iso(datetime.utcnow() - timedelta(days=5)), "note": ""}]
        if status in ("Approved", "Issued"):
            hist.append({"status": "Approved", "by": "Anita Rao", "at": iso(datetime.utcnow() - timedelta(days=3)), "note": "Verified"})
        if status == "Issued":
            hist.append({"status": "Issued", "by": "Anita Rao", "at": iso(datetime.utcnow() - timedelta(days=1)), "note": "Collected from office"})
        if status == "Rejected":
            hist.append({"status": "Rejected", "by": "Anita Rao", "at": iso(datetime.utcnow() - timedelta(days=2)), "note": "Incomplete details"})
        forms.append({"id": new_id(), "tenant_id": tid, "created_at": iso(datetime.utcnow() - timedelta(days=5)),
                      "student_id": st["id"], "student_name": st["name"], "section_id": (st.get("current") or {}).get("section_id"),
                      "type": typ, "details": f"Required for {rnd.choice(['passport', 'scholarship', 'bank account', 'visa'])} application.",
                      "attachments": [], "status": status, "requested_by": st.get("parent_name") or st["name"],
                      "requested_by_id": (st.get("parent_user_ids") or [""])[0], "document_url": "", "history": hist})

    # Helpdesk tickets
    tickets = []
    for subj, cat, msg in TICKETS:
        st = rnd.choice(students)
        created = datetime.utcnow() - timedelta(days=rnd.randint(0, 6))
        status = rnd.choice(["Open", "In Progress", "Resolved"])
        replies = [{"by": st.get("parent_name") or "Parent", "by_id": (st.get("parent_user_ids") or [""])[0], "staff": False, "message": msg, "at": iso(created)}]
        if status != "Open":
            replies.append({"by": "Anita Rao", "by_id": "", "staff": True, "message": "Thank you for reaching out, we're looking into this.", "at": iso(created + timedelta(hours=4))})
        tickets.append({"id": new_id(), "tenant_id": tid, "created_at": iso(created), "subject": subj, "category": cat,
                        "status": status, "created_by": st.get("parent_name") or "Parent",
                        "created_by_id": (st.get("parent_user_ids") or [""])[0], "created_by_role": "parent",
                        "updated_at": iso(created + timedelta(hours=4)), "replies": replies})

    if books:
        await db.library_books.insert_many([dict(x) for x in books])
    if loans:
        await db.library_loans.insert_many([dict(x) for x in loans])
    if lib_reqs:
        await db.library_requests.insert_many([dict(x) for x in lib_reqs])
    if routes:
        await db.transport_routes.insert_many([dict(x) for x in routes])
    if assigns:
        await db.transport_assignments.insert_many([dict(x) for x in assigns])
    if forms:
        await db.form_requests.insert_many([dict(x) for x in forms])
    if tickets:
        await db.helpdesk_tickets.insert_many([dict(x) for x in tickets])
    await db.tenants.update_one({"id": tid}, {"$set": {"phase2_seeded": True}})
    print(f"Seeded: {len(books)} books, {len(loans)} loans, {len(lib_reqs)} book-requests, {len(routes)} routes, "
          f"{len(assigns)} transport assignments, {len(forms)} form requests, {len(tickets)} tickets")


if __name__ == "__main__":
    asyncio.run(main())
