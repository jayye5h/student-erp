"""Demo data for Admission CRM, Student Adoption and Meals (Greenfield + Chitkara). Idempotent."""
import random
from datetime import date, timedelta, datetime, timezone
from core import db, new_id, now_iso
from scripts.seed_complete import ensure_user, T, TODAY, school_days

rr = random.Random(4242)
FIRST = ["Aarohi", "Vihaan", "Anaya", "Reyansh", "Kiara", "Atharv", "Saanvi", "Kabir", "Myra", "Arnav", "Ira", "Shaurya", "Navya", "Advait", "Pari", "Dhruv",
         "Aadhya", "Rudra", "Siya", "Ayaan", "Tara", "Krish", "Zara", "Om", "Riya", "Neel", "Avni", "Yash"]
LAST = ["Joshi", "Kulkarni", "Deshpande", "Patil", "Shah", "Iyer", "Nair", "Rao", "Kapoor", "Gupta", "Bhat", "Menon"]
DISHES = {"breakfast": [("Poha with peanuts", "Veg", ["Nuts"]), ("Idli sambar", "Veg", []), ("Masala omelette & toast", "Egg", ["Egg", "Gluten"]), ("Upma", "Veg", ["Gluten"]),
                        ("Aloo paratha & curd", "Veg", ["Gluten", "Dairy"]), ("Vegetable sandwich", "Veg", ["Gluten", "Dairy"])],
          "snack": [("Fruit bowl", "Veg", []), ("Sprouts chaat", "Veg", []), ("Banana & milk", "Veg", ["Dairy"]), ("Peanut chikki", "Veg", ["Nuts"]), ("Dhokla", "Veg", ["Gluten"]), ("Boiled egg", "Egg", ["Egg"])],
          "lunch": [("Dal, rice, bhindi, roti", "Veg", ["Gluten"]), ("Rajma chawal & salad", "Veg", []), ("Chicken curry, rice, roti", "Non-veg", ["Gluten", "Dairy"]),
                    ("Veg pulao & raita", "Veg", ["Dairy"]), ("Paneer butter masala, roti", "Veg", ["Dairy", "Gluten", "Nuts"]), ("Chole, rice, salad", "Veg", []),
                    ("Egg curry & jeera rice", "Egg", ["Egg"])]}


async def seed_crm(tid, domain):
    from routes import crm
    if await db.applicants.find_one({"tenant_id": tid}):
        return
    grades = await db.grades.find({"tenant_id": tid}, {"_id": 0}).sort("order", 1).to_list(20)
    if not grades:
        return
    head = await ensure_user(f"admissionhead@{domain}", "Rekha Iyer (Admission Head)", ["admission_head"], tid)
    c1 = await ensure_user(f"counsellor@{domain}", "Nikhil Bhat", ["counsellor"], tid)
    await ensure_user(f"counsellor2@{domain}", "Pooja Menon", ["counsellor"], tid)
    await ensure_user(f"coordinator@{domain}", "Sameer Rao", ["admission_coordinator"], tid)
    await ensure_user(f"accounts@{domain}", "Farah Shaikh", ["accounts_staff"], tid)
    await ensure_user(f"kitchen@{domain}", "Ramesh Pawar (Kitchen)", ["kitchen_staff"], tid)
    st = await crm.settings(tid)
    seats = {g["id"]: 45 if tid != "t_chitkara" else 120 for g in grades}
    await db.crm_settings.update_one({"tenant_id": tid}, {"$set": {"seats": seats, "bank": {"account_name": "Greenfield Education Trust" if "green" in domain else "Chitkara Educational Trust",
                                                                                          "account_no": "50200012345678", "ifsc": "HDFC0000123", "bank": "HDFC Bank"}}})
    for i, g in enumerate(grades):
        if not await db.fee_structures.find_one({"tenant_id": tid, "grade_id": g["id"]}):
            base = 60000 + i * 8000 if tid != "t_chitkara" else 180000 + i * 10000
            await db.fee_structures.insert_one(T(tid, grade_id=g["id"], grade_name=g["name"], plans=["Annual", "Semester", "Quarterly", "Monthly"],
                                                 heads=[{"name": "Admission fee", "amount": 15000 if tid != "t_chitkara" else 25000, "type": "one_time"},
                                                        {"name": "Caution deposit (refundable)", "amount": 5000, "type": "one_time"},
                                                        {"name": "Tuition fee", "amount": base, "type": "annual"}, {"name": "Activity & lab fee", "amount": 8000, "type": "annual"},
                                                        {"name": "Development fee", "amount": 6000, "type": "annual"}]))
    f1 = T(tid, name="Website enquiry", label="Admissions 2027-28 — enquire now", source="Website", active=True, grade_ids=[], slug=new_id()[:8],
           fields=[{"key": "previous_school", "label": "Current school", "type": "text", "options": [], "required": False},
                   {"key": "how_heard", "label": "How did you hear about us?", "type": "dropdown", "options": ["Friends / family", "Google", "Instagram", "Newspaper"], "required": True},
                   {"key": "transport", "label": "Need school transport?", "type": "checkbox", "options": [], "required": False}], created_by="Seed")
    f2 = T(tid, name="Walk-in desk form", label="Visitor enquiry (front office tablet)", source="Walk-in", active=True, grade_ids=[g["id"] for g in grades[:1]], slug=new_id()[:8],
           fields=[{"key": "visit_purpose", "label": "Purpose of visit", "type": "multi-select", "options": ["Campus tour", "Fee details", "Meet principal"], "required": False}], created_by="Seed")
    f3 = T(tid, name="Partner referral", label="Referral partners", source="Partner", active=False, grade_ids=[], slug=new_id()[:8], fields=[], created_by="Seed")
    await db.lead_forms.insert_many([dict(f1), dict(f2), dict(f3)])
    plan = ["enquiry", "enquiry", "assigned", "assigned", "application", "application", "docs", "docs", "interview_scheduled", "interview_scheduled", "interview_done",
            "offer_generated", "offer_sent", "offer_sent", "offer_accepted", "payment_link", "payment_link", "student_created", "student_created", "student_created",
            "waitlisted", "waitlisted", "not_selected", "declined", "lost", "assigned", "application", "enquiry"]
    sources = st["sources"]
    for i, target in enumerate(plan):
        g = grades[i % len(grades)]
        nm = f"{FIRST[i % len(FIRST)]} {LAST[(i * 5) % len(LAST)]}"
        data = {"student_name": nm, "dob": f"{2026 - 6 - (i % 8)}-0{i % 9 + 1}-1{i % 9}", "gender": "Female" if i % 2 else "Male", "grade_id": g["id"],
                "parent_name": f"{rr.choice(['Sanjay', 'Meera', 'Rahul', 'Anita', 'Vikram', 'Sneha'])} {nm.split()[1]}", "phone": f"+91 98{rr.randint(10000000, 99999999)}",
                "email": f"{nm.split()[0].lower()}.parent@{domain}", "prev_school": {"school": rr.choice(["Little Flowers Pre-school", "St. Mary's School", "Podar International"]), "board": "CBSE", "last_class": "Previous grade"}}
        src = sources[i % len(sources)]
        a, _ = await crm.create_applicant(tid, data, src, by="Seed", form_id=f1["id"] if src == "Website" else None)
        days_back = 40 - i
        created = (datetime.now(timezone.utc) - timedelta(days=days_back)).isoformat()
        await db.applicants.update_one({"id": a["id"]}, {"$set": {"created_at": created, "stage_history.0.at": created}})
        a = await db.applicants.find_one({"id": a["id"]}, {"_id": 0})
        if target == "enquiry":
            await db.applicants.update_one({"id": a["id"]}, {"$set": {"stage": "enquiry", "counsellor_id": None, "counsellor": "", "stage_entered_at": created}})
            continue
        order = crm.STAGE_KEYS
        reach = target if target in order else ("interview_done" if target in ("waitlisted", "not_selected") else ("offer_sent" if target == "declined" else "application"))
        idx = order.index(reach)
        upd = {}
        if idx >= order.index("application"):
            await crm.move(tid, a, "application", "Seed")
        if idx >= order.index("docs"):
            for d in a["documents"]:
                d["status"] = "Verified" if d["mandatory"] else "Received"
            upd["documents"] = a["documents"]
            await db.applicants.update_one({"id": a["id"]}, {"$set": upd})
            await crm.move(tid, a, "docs", "Seed")
        elif idx >= order.index("application"):
            for k, d in enumerate(a["documents"][:3]):
                d["status"] = ["Received", "Verified", "Rejected"][k]
                d["remarks"] = "Photo blurred — please re-upload" if k == 2 else ""
            await db.applicants.update_one({"id": a["id"]}, {"$set": {"documents": a["documents"]}})
        if idx >= order.index("interview_scheduled"):
            d = (TODAY + timedelta(days=(i % 6) - 2)).isoformat() if reach == "interview_scheduled" else (TODAY - timedelta(days=10 - i % 5)).isoformat()
            iv = {"date": d, "time": f"{10 + i % 5}:00", "panel": [c1["name"], "Principal"], "mode": "In person" if i % 3 else "Online", "venue": "Principal's office" if i % 3 else "https://meet.google.com/abc-defg-hij"}
            await db.applicants.update_one({"id": a["id"]}, {"$set": {"interview": iv}})
            a["interview"] = iv
            await crm.move(tid, a, "interview_scheduled", "Seed")
        if idx >= order.index("interview_done"):
            res = {"waitlisted": "Waitlisted", "not_selected": "Not Selected"}.get(target, "Selected")
            iv = {**a["interview"], "scores": {k: rr.randint(5, 10) for k in st["eval_forms"]["default"]}, "result": res, "remarks": "Confident and curious" if res == "Selected" else "Needs readiness support",
                  **({"waitlist_pos": plan[:i].count("waitlisted") + 1} if res == "Waitlisted" else {})}
            await db.applicants.update_one({"id": a["id"]}, {"$set": {"interview": iv}})
            a["interview"] = iv
            if res != "Selected":
                await crm.move(tid, a, target, "Seed", iv["remarks"])
                continue
            await crm.move(tid, a, "interview_done", "Seed")
        if idx >= order.index("offer_generated"):
            await crm._make_offer(tid, a, "Seed")
        if idx >= order.index("offer_sent"):
            await db.applicants.update_one({"id": a["id"]}, {"$set": {"offer.status": "Sent", "offer.sent_at": now_iso()}})
            a["offer"]["status"] = "Sent"
            await crm.move(tid, a, "offer_sent", "Seed")
        if target == "declined":
            await db.applicants.update_one({"id": a["id"]}, {"$set": {"offer.status": "Declined", "offer.decline_reason": "Chose a school closer to home"}})
            await crm.move(tid, a, "declined", "Seed", "Chose a school closer to home")
            continue
        if target == "lost":
            await crm.move(tid, a, "lost", "Seed", "Not reachable after 5 calls")
            continue
        if idx >= order.index("offer_accepted"):
            await db.applicants.update_one({"id": a["id"]}, {"$set": {"offer.status": "Accepted", "offer.accepted_at": now_iso()}})
            a["offer"]["status"] = "Accepted"
            await crm.move(tid, a, "offer_accepted", "Seed")
        if idx >= order.index("payment_link"):
            await crm._make_payment(tid, a, a["offer"]["admission_fee"] or 20000, "Seed")
            if i == 16:  # partial
                a = await db.applicants.find_one({"id": a["id"]}, {"_id": 0})
                await crm._record_txn(tid, a, {"id": new_id(), "mode": "Bank transfer", "amount": 10000, "reference": f"UTR{rr.randint(10**9, 10**10)}", "status": "Cleared", "by": "Seed", "at": now_iso()}, "Seed")
        if target == "student_created":
            a = await db.applicants.find_one({"id": a["id"]}, {"_id": 0})
            await crm._record_txn(tid, a, {"id": new_id(), "mode": ["Bank transfer", "Cheque/DD", "Online (Razorpay)"][i % 3], "amount": a["payment"]["amount"],
                                           "reference": f"REF{rr.randint(10**7, 10**8)}", "status": "Cleared", "by": "Seed", "at": now_iso()}, "Seed")
        # follow-ups for open leads
        a = await db.applicants.find_one({"id": a["id"]}, {"_id": 0})
        if a["status"] == "open":
            due = (datetime.now(timezone.utc) + timedelta(hours=(i % 5 - 2) * 20)).isoformat()
            await db.applicants.update_one({"id": a["id"]}, {"$push": {"followups": {"id": new_id(), "due_at": due, "note": rr.choice(["Call to confirm campus visit", "Share fee details", "Remind about documents", "Confirm interview slot"]),
                                                                                     "channel": "Call", "done": False, "by": "Seed", "owner_id": a.get("counsellor_id")}},
                                                             "$set": {"tags": rr.sample(["Sibling", "Transport", "Scholarship", "Hot lead", "Relocating"], 2)}})
    # push a few adoption records forward
    from routes import adoption
    ads = await db.adoptions.find({"tenant_id": tid}, {"_id": 0}).to_list(10)
    for k, ad in enumerate(ads):
        if k >= 1:
            for d in ad["documents"]:
                d["original"] = "Verified" if d["carried"] or d["name"] != "Migration certificate" else "Not required"
            await db.adoptions.update_one({"id": ad["id"]}, {"$set": {"documents": ad["documents"]}})
            await adoption._move(tid, ad, "docs", "Seed")
        if k >= 2:
            fs = await db.fee_structures.find_one({"tenant_id": tid, "grade_id": ad["grade_id"]}, {"_id": 0})
            sched = [x for x in crm.fee_schedule(fs, "Quarterly") if x["no"] > 0]
            await db.adoptions.update_one({"id": ad["id"]}, {"$set": {"fee_plan": {"plan": "Quarterly", "schedule": sched, "total": sum(x["amount"] for x in sched), "confirmed_by": "Parent", "confirmed_at": now_iso()}}})
            await adoption._move(tid, ad, "fee", "Seed")
    await db.orientation_sessions.insert_many([T(tid, title="New parents orientation", date=(TODAY + timedelta(days=4)).isoformat(), time="10:00", venue="Auditorium", grade_ids=[], created_by="Seed", invited=[]),
                                               T(tid, title="Campus tour & uniform fitting", date=(TODAY + timedelta(days=9)).isoformat(), time="09:30", venue="Main gate", grade_ids=[], created_by="Seed", invited=[])])
    print("CRM seeded", tid, head["email"])


async def seed_meals(tid):
    from routes import meals
    if await db.meal_logs.find_one({"tenant_id": tid}):
        return
    st = await meals.msettings(tid)
    for wk in (-1, 0, 1):
        ws = (date.fromisoformat(meals.monday()) + timedelta(days=7 * wk)).isoformat()
        days = {}
        for di, d in enumerate(st["days"]):
            days[d] = {sl["key"]: [dict(zip(("dish", "category", "allergens"), DISHES[sl["key"]][(di + wk) % len(DISHES[sl["key"]])]))] for sl in st["slots"]}
        await db.meal_menus.insert_one(T(tid, week_start=ws, group="all", days=days, special={"Fri": "Healthy Friday — millet special"} if wk == 0 else {},
                                         published=wk <= 0, updated_by="Seed", updated_at=now_iso()))
    studs = await db.students.find({"tenant_id": tid, "status": "Active", "current.section_id": {"$ne": None}}, {"_id": 0}).to_list(3000)
    for i, s in enumerate(studs):
        if i % 4 == 0 or s.get("parent_user_ids"):
            diet = {"preference": ["Veg", "Non-veg", "Egg", "Jain", "Vegan"][i % 5], "allergies": ["Nuts"] if i % 8 == 0 else (["Dairy"] if i % 11 == 0 else []),
                    "intolerances": ["Lactose"] if i % 7 == 0 else [], "other": "", "medical": "Avoid fried food (mild reflux)" if i % 13 == 0 else "",
                    "instructions": "Please ensure he finishes his vegetables" if i % 6 == 0 else "", "updated_by": "Parent", "updated_at": now_iso()}
            await db.students.update_one({"tenant_id": tid, "id": s["id"]}, {"$set": {"dietary": diet, **({"meal_mode": "tiffin"} if i % 9 == 0 else {})}})
    att = {}
    for a in await db.attendance.find({"tenant_id": tid, "date": {"$gte": (TODAY - timedelta(days=16)).isoformat()}}, {"_id": 0, "student_id": 1, "date": 1, "status": 1}).to_list(100000):
        att[(a["student_id"], a["date"])] = a["status"]
    logs = []
    picky = {s["id"] for s in studs[3::9]}
    for d in school_days(TODAY - timedelta(days=14), TODAY - timedelta(days=1)):
        if d.strftime("%a") not in st["days"]:
            continue
        for si, s in enumerate(studs):
            for sl in st["slots"][1:]:
                a = att.get((s["id"], d.isoformat()))
                if a in ("Absent", "Leave"):
                    stt = "Absent"
                else:
                    x = rr.random()
                    stt = ("Skipped" if x < 0.35 else "Eaten-partial" if x < 0.65 else "Eaten-full") if s["id"] in picky else ("Skipped" if x < 0.05 else "Eaten-partial" if x < 0.18 else "Eaten-full")
                logs.append({"id": new_id(), "tenant_id": tid, "date": d.isoformat(), "slot": sl["key"], "student_id": s["id"], "section_id": s["current"]["section_id"], "status": stt,
                             "tiffin": {"brought": True, "eaten": stt != "Skipped", "returned": stt != "Eaten-full"} if si % 9 == 0 else {}, "note": "Said stomach ache" if stt == "Skipped" and rr.random() < 0.2 else "",
                             "logged_by": "Seed", "logged_at": now_iso(), "history": []})
    if logs:
        await db.meal_logs.insert_many(logs)
    fam = [s for s in studs if s.get("parent_user_ids")]
    for k, s in enumerate(fam):
        await db.meal_optouts.insert_one(T(tid, student_id=s["id"], date=(TODAY + timedelta(days=2 + k)).isoformat(), slot="lunch", reason="Class picnic — packed lunch", by=s.get("parent_name")))
        await db.meal_notes.insert_one(T(tid, student_id=s["id"], text="Please give smaller rice portions — she leaves food otherwise.", by=s.get("parent_name"), role="parent"))
    print("Meals seeded", tid, len(logs))


async def main():
    for tid, dom in (("t_greenfield", "greenfield.demo"), ("t_chitkara", "chitkara.demo")):
        if await db.tenants.find_one({"id": tid}):
            await seed_crm(tid, dom)
            await seed_meals(tid)
