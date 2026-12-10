# Iteration 21: combined family login, events, notifications, SMS history, birthdays, my-teachers,
# student profile, link-child/merge-account (post-state checks), diary targeting, datesheet PDF
import os
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Demo@1234"
AARAV = "stu_d118899de4ff"
MYRA = "stu_51fac0a3878f"
MYRA_GRADE = "fa5024953fe3"
_s = {}


def login(email, pw=PW):
    if email in _s:
        return _s[email]
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, f"{email}: {r.status_code} {r.text}"
    _s[email] = s
    return s


EV = {"title": "TEST_Annual Day", "category": "Celebration", "start_date": "2026-12-20", "end_date": "2026-12-21",
      "venue": "TEST hall", "grade_ids": [], "notify": False}


# ---- Login: student + parent work, merged message tested separately
class TestLogin:
    def test_parent_and_student_login(self):
        for e in ("parent@greenfield.demo", "student@greenfield.demo"):
            assert login(e).get(f"{BASE}/auth/me").status_code == 200


# ---- Events CRUD + RBAC + validation + family scope
class TestEvents:
    created = []

    @classmethod
    def teardown_class(cls):
        a = login("admin@greenfield.demo")
        for eid in cls.created:
            a.delete(f"{BASE}/events/{eid}")

    def test_rbac_403(self):
        for e in ("parent@greenfield.demo", "teacher@greenfield.demo", "student@greenfield.demo"):
            r = login(e).post(f"{BASE}/events", json=EV)
            assert r.status_code == 403, (e, r.text)

    def test_validation(self):
        a = login("admin@greenfield.demo")
        assert a.post(f"{BASE}/events", json={**EV, "end_date": "2026-12-01"}).status_code == 400
        assert a.post(f"{BASE}/events", json={**EV, "category": "Party"}).status_code == 400
        assert a.post(f"{BASE}/events", json={**EV, "start_date": "2026-13-40"}).status_code == 400

    def test_crud_and_family_scope(self):
        a = login("admin@greenfield.demo")
        r = a.post(f"{BASE}/events", json={**EV, "grade_ids": [MYRA_GRADE], "title": "TEST_Grade9 Trip"})
        assert r.status_code == 200, r.text
        g9 = r.json()["id"]; self.created.append(g9)
        r = a.post(f"{BASE}/events", json=EV); assert r.status_code == 200
        ws = r.json()["id"]; self.created.append(ws)
        d = a.get(f"{BASE}/events", params={"month": "2026-12"}).json()
        ids = {e["id"] for e in d["events"]}
        assert {g9, ws} <= ids and d["can_manage"] is True
        # edit
        r = a.put(f"{BASE}/events/{ws}", json={**EV, "title": "TEST_Annual Day v2", "category": "Cultural"})
        assert r.status_code == 200
        e = next(x for x in a.get(f"{BASE}/events", params={"month": "2026-12"}).json()["events"] if x["id"] == ws)
        assert e["title"] == "TEST_Annual Day v2" and e["category"] == "Cultural"
        # family scope: parent (Myra in grade 9) sees g9; parent2 (Tanvi other grade) doesn't
        pe = login("parent@greenfield.demo").get(f"{BASE}/events", params={"month": "2026-12"}).json()
        assert {g9, ws} <= {x["id"] for x in pe["events"]} and pe["can_manage"] is False
        pa = login("parent@greenfield.demo").get(f"{BASE}/events", params={"month": "2026-12", "student_id": AARAV}).json()
        assert g9 not in {x["id"] for x in pa["events"]}
        # upcoming / past scope
        up = a.get(f"{BASE}/events", params={"scope": "upcoming"}).json()["events"]
        assert ws in {x["id"] for x in up}
        past = a.get(f"{BASE}/events", params={"scope": "past"}).json()["events"]
        assert ws not in {x["id"] for x in past} and all(x["is_past"] for x in past)
        # soft delete
        assert a.delete(f"{BASE}/events/{ws}").status_code == 200
        assert ws not in {x["id"] for x in a.get(f"{BASE}/events", params={"month": "2026-12"}).json()["events"]}
        assert a.delete(f"{BASE}/events/{ws}").status_code == 404

    def test_category_filter(self):
        d = login("admin@greenfield.demo").get(f"{BASE}/events", params={"category": "Holiday"}).json()
        assert all(e["category"] == "Holiday" for e in d["events"])


# ---- Notification rules + send + centre
class TestNotifications:
    def test_rules_rbac(self):
        for e in ("parent@greenfield.demo", "teacher@greenfield.demo"):
            assert login(e).get(f"{BASE}/notification-rules").status_code == 403

    def test_rule_toggle_and_send(self):
        a = login("admin@greenfield.demo")
        rules = a.get(f"{BASE}/notification-rules").json()["rules"]
        rule = next(r for r in rules if r["type"] == "other")
        body = {k: rule[k] for k in ("label", "audience", "channels", "active", "template")}
        try:
            r = a.put(f"{BASE}/notification-rules/other", json={**body, "active": False})
            assert r.status_code == 200
            assert next(r for r in a.get(f"{BASE}/notification-rules").json()["rules"] if r["type"] == "other")["active"] is False
            s = a.post(f"{BASE}/notifications/send", json={"type": "other", "message": "TEST_off message"}).json()
            assert s["students"] == 0 and s["note"]
            assert a.put(f"{BASE}/notification-rules/other", json={**body, "channels": ["fax"]}).status_code == 400
            assert a.put(f"{BASE}/notification-rules/bogus", json=body).status_code == 404
        finally:
            a.put(f"{BASE}/notification-rules/other", json=body)

    def test_centre_read_flow(self):
        p = login("parent@greenfield.demo")
        d = p.get(f"{BASE}/notifications/centre").json()
        assert "unread" in d and isinstance(d["notifications"], list) and d["notifications"]
        x = d["notifications"][0]
        assert {"read", "link", "type", "message"} <= set(x)
        r = p.post(f"{BASE}/notifications/read", json={"ids": [x["id"]]})
        assert r.status_code == 200
        d2 = p.get(f"{BASE}/notifications/centre").json()
        assert next(n for n in d2["notifications"] if n["id"] == x["id"])["read"] is True
        u = p.get(f"{BASE}/notifications/centre", params={"unread": True}).json()
        assert all(not n["read"] for n in u["notifications"])


# ---- SMS history filters
class TestSms:
    def test_list_and_filters(self):
        p = login("parent@greenfield.demo")
        d = p.get(f"{BASE}/sms-history").json()
        msgs = d["messages"]
        assert msgs and d["sms_ready"] is False
        assert all(m.get("id") for m in msgs)  # regression: id must be projected
        assert {"delivered", "failed"} <= {m["delivery"] for m in msgs}
        assert [m["created_at"] for m in msgs] == sorted([m["created_at"] for m in msgs], reverse=True)
        cat = msgs[0]["category"]
        assert all(m["category"] == cat for m in p.get(f"{BASE}/sms-history", params={"category": cat}).json()["messages"])
        day = msgs[0]["created_at"][:10]
        f = p.get(f"{BASE}/sms-history", params={"date_from": day, "date_to": day}).json()["messages"]
        assert f and all(m["created_at"][:10] == day for m in f)
        word = msgs[0]["message"].split()[0]
        assert all(word.lower() in m["message"].lower() for m in p.get(f"{BASE}/sms-history", params={"q": word}).json()["messages"])
        assert p.get(f"{BASE}/sms-history", params={"date_from": "bad"}).status_code == 400


# ---- Birthdays
class TestBirthdays:
    def test_parent_classmates_no_year(self):
        p = login("parent@greenfield.demo")
        for m in range(1, 13):
            d = p.get(f"{BASE}/birthdays/month", params={"month": m, "student_id": MYRA}).json()
            for b in d["birthdays"]:
                assert "dob" not in b and not any(ch.isdigit() for ch in b["label"].split(" ", 1)[1])

    def test_teacher_other_section_403(self):
        t = login("teacher@greenfield.demo")
        d = t.get(f"{BASE}/birthdays/month").json()
        allowed = {s["id"] for s in d["sections"]}
        myra_sec = login("parent@greenfield.demo").get(f"{BASE}/student-profile/{MYRA}").json()
        secs = login("admin@greenfield.demo").get(f"{BASE}/birthdays/month").json()["sections"]
        other = next(s["id"] for s in secs if s["id"] not in allowed)
        assert t.get(f"{BASE}/birthdays/month", params={"section_id": other}).status_code == 403
        assert login("admin@greenfield.demo").get(f"{BASE}/birthdays/month", params={"section_id": other}).status_code == 200

    def test_month_bounds(self):
        assert login("parent@greenfield.demo").get(f"{BASE}/birthdays/month", params={"month": 13}).status_code == 400


# ---- My teachers & profile
class TestProfileTeachers:
    def test_my_teachers(self):
        p = login("parent@greenfield.demo")
        a = p.get(f"{BASE}/my-teachers/{AARAV}").json()
        m = p.get(f"{BASE}/my-teachers/{MYRA}").json()
        assert a["class_teacher"] and a["subject_teachers"] and a["student"]["class"] != m["student"]["class"]
        assert all(t["name"] and t["class"] for t in a["subject_teachers"])
        assert login("parent2@greenfield.demo").get(f"{BASE}/my-teachers/{AARAV}").status_code in (403, 404)

    def test_profile(self):
        d = login("parent@greenfield.demo").get(f"{BASE}/student-profile/{MYRA}").json()
        for k in ("admission_no", "class", "section", "roll_no", "dob", "blood_group", "address", "father_name", "mother_name", "father_mobile", "mother_mobile"):
            assert d.get(k) not in (None, ""), k
        assert login("parent2@greenfield.demo").get(f"{BASE}/student-profile/{MYRA}").status_code in (403, 404)


# ---- Link child / merge: negative cases (success done in UI)
class TestAccount:
    def test_link_wrong_dob_404(self):
        r = login("parent2@greenfield.demo").post(f"{BASE}/family/link-child", json={"admission_no": "GISPUN/2026/0001", "dob": "2012-01-01"})
        assert r.status_code == 404

    def test_link_staff_403(self):
        assert login("teacher@greenfield.demo").post(f"{BASE}/family/link-child", json={"admission_no": "GISPUN/2026/0001", "dob": "2012-09-17"}).status_code == 403

    def test_merge_wrong_password_400(self):
        r = login("parent2@greenfield.demo").post(f"{BASE}/family/merge-account", json={"email": "student2@greenfield.demo", "password": "nope"})
        assert r.status_code == 400

    def test_merge_staff_into_parent_400(self):
        r = login("parent2@greenfield.demo").post(f"{BASE}/family/merge-account", json={"email": "teacher@greenfield.demo", "password": PW})
        assert r.status_code == 400


# ---- Diary student targeting
class TestDiary:
    created = []

    @classmethod
    def teardown_class(cls):
        a = login("admin@greenfield.demo")
        for d in cls.created:
            a.delete(f"{BASE}/diary/{d}")

    def test_targeted_entry_visibility(self):
        a = login("admin@greenfield.demo")
        sec = a.get(f"{BASE}/student-profile/{MYRA}").json()
        myra_sec = login("parent@greenfield.demo").get(f"{BASE}/students").json()
        myra_sec = next(s for s in myra_sec if s["id"] == MYRA)["current"]["section_id"]
        mates = [s for s in a.get(f"{BASE}/students").json() if s.get("current", {}).get("section_id") == myra_sec and s["id"] != MYRA]
        other = mates[0]["id"]
        base = {"section_id": myra_sec, "date": "2026-12-08", "category": "Note", "title": "TEST_only other", "content": "x"}
        cats = a.get(f"{BASE}/diary").json()["categories"]
        base["category"] = cats[0]
        r = a.post(f"{BASE}/diary", json={**base, "student_ids": [other]})
        assert r.status_code == 200, r.text
        e1 = r.json()["id"]; self.created.append(e1)
        r = a.post(f"{BASE}/diary", json={**base, "title": "TEST_for Myra", "student_ids": [MYRA]})
        e2 = r.json()["id"]; self.created.append(e2)
        ids = {e["id"] for e in login("parent@greenfield.demo").get(f"{BASE}/diary").json()["entries"]}
        assert e2 in ids and e1 not in ids
        # foreign student -> 400
        r = a.post(f"{BASE}/diary", json={**base, "student_ids": [AARAV]})
        assert r.status_code == 400
        staff = next(e for e in a.get(f"{BASE}/diary").json()["entries"] if e["id"] == e2)
        assert staff["student_count"] == 1 and staff["student_names"]


# ---- Datesheet PDF
class TestDatesheetPdf:
    def test_pdf_download(self):
        p = login("parent@greenfield.demo")
        exams = p.get(f"{BASE}/datesheets").json()["exams"]
        assert exams
        ex = exams[0]
        sid = (ex.get("students") or [{}])[0].get("id")
        r = p.get(f"{BASE}/datesheets/{ex['id']}/pdf", params={"student_id": sid} if sid else {})
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf")
        assert "attachment" in r.headers.get("content-disposition", "") and r.content[:4] == b"%PDF"
        assert login("parent2@greenfield.demo").get(f"{BASE}/datesheets/{ex['id']}/pdf").status_code in (403, 404)


# ---- Link child + merge full cycle (restores parent2/student2 to seeded state afterwards, by exact ids)
class TestLinkMergeCycle:
    P2, S2, ROHAN, BHAVYA = "user_3cdfb0c7dd7d", "user_c46a3cb3cb87", "stu_fabc523091b2", "stu_f1c26b12ac3b"

    @classmethod
    def teardown_class(cls):
        from pymongo import MongoClient
        load_dotenv("/app/backend/.env")
        db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        db.students.update_one({"id": cls.ROHAN, "tenant_id": "t_greenfield"}, {"$set": {"user_id": cls.S2}, "$unset": {"merged_login": ""}, "$pull": {"parent_user_ids": cls.P2}})
        db.students.update_one({"id": cls.BHAVYA, "tenant_id": "t_greenfield"}, {"$pull": {"parent_user_ids": cls.P2}})
        db.users.update_one({"user_id": cls.S2}, {"$set": {"active": True}, "$unset": {"merged_into": "", "merged_at": ""}})

    def test_cycle(self):
        s = requests.Session()
        assert s.post(f"{BASE}/auth/login", json={"email": "parent2@greenfield.demo", "password": PW}).status_code == 200
        r = s.post(f"{BASE}/family/link-child", json={"admission_no": "GISPUN/2026/0001", "dob": "2012-09-17"})
        assert r.status_code == 200 and r.json()["student"]["name"] == "Bhavya Jadhav"
        assert s.post(f"{BASE}/family/link-child", json={"admission_no": "GISPUN/2026/0001", "dob": "2012-09-17"}).status_code == 400
        r = s.post(f"{BASE}/family/merge-account", json={"email": "student2@greenfield.demo", "password": PW})
        assert r.status_code == 200 and "Rohan Iyer" in r.json()["merged"]
        names = {x["name"] for x in s.get(f"{BASE}/students").json()}
        assert {"Bhavya Jadhav", "Rohan Iyer", "Tanvi Gokhale"} <= names
        r = requests.post(f"{BASE}/auth/login", json={"email": "student2@greenfield.demo", "password": PW})
        assert r.status_code == 403 and "merged" in r.text.lower()
