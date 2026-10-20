# Family (parent/student) dashboard panels + login modes + iteration_2 regression fixes (seed completeness, bad dates)
import os
import datetime as dt
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Demo@1234"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TID = "t_greenfield"


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, f"{email}: {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="module")
def parent():
    return login("parent@greenfield.demo")


@pytest.fixture(scope="module")
def student():
    return login("student@greenfield.demo")


@pytest.fixture(scope="module")
def admin():
    return login("admin@greenfield.demo")


@pytest.fixture(scope="module")
def pdash(parent):
    r = parent.get(f"{BASE}/dashboard/family")
    assert r.status_code == 200, r.text
    return r.json()


# Login: all three preset accounts work with the right roles
class TestLoginModes:
    @pytest.mark.parametrize("email,role", [("admin@greenfield.demo", "institution_admin"), ("parent@greenfield.demo", "parent"), ("student@greenfield.demo", "student")])
    def test_login(self, email, role):
        r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": PW})
        assert r.status_code == 200
        assert role in r.json()["roles"]

    @pytest.mark.parametrize("email", ["priya.nair@greenfield.demo", "sameer.khan@greenfield.demo", "kavita.joshi@greenfield.demo", "deepak.rao@greenfield.demo"])
    def test_extra_teachers_login(self, email):
        r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": PW})
        assert r.status_code == 200 and "teacher" in r.json()["roles"]


# Parent dashboard payload
class TestParentDashboard:
    KEYS = ["today_periods", "day", "months", "subject_performance", "latest_card", "profile", "onboarding", "recent", "attendance", "exams", "report_cards", "leaves"]

    def test_two_children(self, pdash):
        names = sorted(c["name"] for c in pdash["children"])
        assert names == ["Aarav Mehta", "Myra Mehta"]
        classes = sorted(c["class"] for c in pdash["children"])
        assert any("9-A" in x for x in classes) and any("10-A" in x for x in classes)

    def test_keys_present(self, pdash):
        for c in pdash["children"]:
            for k in self.KEYS:
                assert k in c, f"{k} missing for {c['name']}"
            assert "_id" not in c

    def test_today_periods(self, pdash):
        today = dt.date.today()
        for c in pdash["children"]:
            if today.weekday() < 5:
                assert len(c["today_periods"]) > 0
                classes = [p for p in c["today_periods"] if p.get("type") != "break"]
                assert all(p["subject"] for p in classes), [p for p in classes if not p["subject"]]
                assert all(p["teacher"] for p in classes)
                assert all(p["room"].startswith("R-") for p in classes)
                assert any(p.get("type") == "break" for p in c["today_periods"])

    def test_subject_performance(self, pdash):
        for c in pdash["children"]:
            if c["latest_card"]:
                assert len(c["subject_performance"]) > 0
                for s in c["subject_performance"]:
                    assert isinstance(s["subject"], str) and s["percentage"] is not None
                assert c["latest_card"]["overall"]["percentage"] is not None

    def test_profile(self, pdash):
        for c in pdash["children"]:
            p = c["profile"]
            assert p["class_teacher"], c["name"]
            for k in ["dob", "blood_group", "house", "admission_date", "parent_mobile"]:
                assert p.get(k), f"{k} empty for {c['name']}"

    def test_months(self, pdash):
        for c in pdash["children"]:
            assert len(c["months"]) >= 1
            assert all(len(m["month"]) == 7 for m in c["months"])

    def test_onboarding(self, pdash):
        assert any(len(c["onboarding"]) > 0 for c in pdash["children"])

    def test_notifications_per_child(self, pdash):
        ids = {c["id"] for c in pdash["children"]}
        for n in pdash["notifications"]:
            assert n["student_id"] in ids and n["channel"] == "in_app"


# Student dashboard: only own record
class TestStudentDashboard:
    def test_only_self(self, student):
        r = student.get(f"{BASE}/dashboard/family")
        assert r.status_code == 200
        kids = r.json()["children"]
        assert len(kids) == 1 and kids[0]["name"] == "Aarav Mehta"

    def test_student_cannot_apply_leave(self, student):
        sid = student.get(f"{BASE}/dashboard/family").json()["children"][0]["id"]
        r = student.post(f"{BASE}/leaves", json={"student_id": sid, "from_date": "2026-11-02", "to_date": "2026-11-02", "type": "Casual", "reason": "TEST_student"})
        assert r.status_code in (400, 403), r.status_code
        mdb.leaves.delete_many({"reason": "TEST_student"})

    def test_admin_forbidden(self, admin):
        assert admin.get(f"{BASE}/dashboard/family").status_code == 403


# Parent leave apply flow from dashboard
class TestParentLeave:
    def test_apply_and_visible(self, parent, pdash):
        c = pdash["children"][0]
        r = parent.post(f"{BASE}/leaves", json={"student_id": c["id"], "from_date": "2026-11-03", "to_date": "2026-11-04", "type": "Medical", "reason": "TEST_parent_leave"})
        try:
            assert r.status_code in (200, 201), r.text
            d = parent.get(f"{BASE}/dashboard/family").json()
            kid = next(k for k in d["children"] if k["id"] == c["id"])
            assert any(l["reason"] == "TEST_parent_leave" and l["status"] == "Pending" for l in kid["leaves"])
        finally:
            mdb.leaves.delete_many({"reason": "TEST_parent_leave"})
            mdb.notifications.delete_many({"message": {"$regex": "2026-11-03 to 2026-11-04"}})


# Iteration_2 regression fixes
class TestRegression:
    def test_seed_complete(self):
        for sec in mdb.sections.find({"tenant_id": TID}):
            n = mdb.timetable_slots.count_documents({"tenant_id": TID, "section_id": sec["id"], "subject_id": {"$nin": [None, ""]}})
            assert n == 48, f"{sec['id']} has {n} slots"

    def test_bad_dates_400(self, admin):
        sec = mdb.sections.find_one({"tenant_id": TID})["id"]
        for url in [f"{BASE}/timetable/section/{sec}?date=bad", f"{BASE}/timetable/day?date=2026-13-45"]:
            r = admin.get(url)
            assert r.status_code in (400, 422), f"{url}: {r.status_code}"
