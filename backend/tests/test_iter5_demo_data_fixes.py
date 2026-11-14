# Iteration 5: 50-student demo data enrichment (profile fields, attendance, marks, health, activities),
# staff ids, academic-year current-flag fix, CRM legacy subscriptions, campus dashboard scoping,
# message template suggestions, birthday-email skip for demo addresses.
import os
import re
import uuid
import pytest
import requests
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Demo@1234"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
GF, APEX = "t_greenfield", "t_apex"
NEW_ADM = [f"GISPUN/2026/{n:04d}" for n in range(46, 56)]
CREATED = {"users": [], "years": [], "students": [], "bday": [], "campuses": [], "sections": []}


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, f"{email}: {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="module", autouse=True)
def snapshot():
    snaps = {t: mdb.tenants.find_one({"id": t}) for t in (GF, APEX)}
    years = list(mdb.academic_years.find({"tenant_id": GF}))
    counters = {c["_id"]: c for c in mdb.counters.find({})}
    yield
    for t, doc in snaps.items():
        mdb.tenants.replace_one({"_id": doc["_id"]}, doc)
    for y in years:
        mdb.academic_years.replace_one({"_id": y["_id"]}, y)
    mdb.academic_years.delete_many({"id": {"$in": CREATED["years"]}})
    mdb.users.delete_many({"user_id": {"$in": CREATED["users"]}})
    mdb.students.delete_many({"id": {"$in": CREATED["students"]}})
    mdb.birthday_emails.delete_many({"student_id": {"$in": CREATED["students"]}})
    mdb.campuses.delete_many({"id": {"$in": CREATED["campuses"]}})
    mdb.sections.delete_many({"id": {"$in": CREATED["sections"]}})
    for cid, c in counters.items():
        mdb.counters.replace_one({"_id": cid}, c)


@pytest.fixture(scope="module")
def admin():
    return login("admin@greenfield.demo")


@pytest.fixture(scope="module")
def ops():
    return login("chaitanyamehta2804@gmail.com", "Biglyp@2026")


@pytest.fixture(scope="module")
def new_students():
    return list(mdb.students.find({"tenant_id": GF, "admission_no": {"$in": NEW_ADM}}, {"_id": 0}))


PROFILE_FIELDS = ["dob", "gender", "blood_group", "mother_tongue", "house", "father_name", "mother_name", "father_occupation",
                  "mother_occupation", "father_mobile", "mother_mobile", "parent_email", "address", "pincode", "apaar_id", "student_code",
                  "aadhaar_masked", "category", "religion", "identification_mark", "transport_mode", "previous_school",
                  "annual_income_band", "emergency_contact", "medical"]


# ---------- Demo data ----------
class TestDemoData:
    def test_fifty_active_students(self, admin):
        rows = admin.get(f"{BASE}/students", params={"status": "Active"}).json()
        assert len(rows) == 50
        d = admin.get(f"{BASE}/dashboard/admin").json()
        assert d["students"] == 50

    def test_ten_new_students_across_sections(self, new_students):
        assert len(new_students) == 10
        assert len({s["current"]["section_id"] for s in new_students}) == 5

    def test_profile_fields_filled_via_api(self, admin, new_students):
        allrows = admin.get(f"{BASE}/students").json()
        for row in allrows:
            s = admin.get(f"{BASE}/students/{row['id']}").json()
            missing = [f for f in PROFILE_FIELDS if not s.get(f)]
            assert not missing, f"{s['name']} missing {missing}"
            assert re.fullmatch(r"\d{12}", s["apaar_id"]), s["apaar_id"]
            assert re.fullmatch(r"STU\d{5}", s["student_code"])
            assert re.fullmatch(r"XXXX-XXXX-\d{4}", s["aadhaar_masked"])
            assert "Pune" in s["address"] and s["pincode"] in s["address"]
            if s["transport_mode"] == "School bus":
                assert s.get("bus_route")

    def test_new_student_parent_email_example(self, new_students):
        for s in new_students:
            assert s["parent_email"].endswith("@example.com")

    def test_new_students_attendance(self, admin, new_students):
        for s in new_students:
            a = admin.get(f"{BASE}/attendance/student/{s['id']}").json()
            assert len(a["records"]) > 20 and a["percentage"] > 0
            assert min(r["date"] for r in a["records"]) >= "2026-04-06"
            prof = admin.get(f"{BASE}/students/{s['id']}").json()
            assert prof["enrolments"][-1]["attendance"]["percentage"] > 0

    def test_new_students_marks_in_grid(self, admin, new_students):
        missing = []
        for s in new_students:
            exams = [e for e in mdb.exams.find({"tenant_id": GF, "grade_id": s["current"]["grade_id"], "academic_year_id": s["current"]["academic_year_id"]})]
            got = 0
            for e in exams:
                sub = mdb.marks.find_one({"exam_id": e["id"]})
                if not sub:
                    continue
                g = admin.get(f"{BASE}/exams/{e['id']}/marks", params={"section_id": s["current"]["section_id"], "subject_id": sub["subject_id"]}).json()
                row = next(x for x in g["students"] if x["id"] == s["id"])
                got += row["marks"] is not None
            if got == 0:
                missing.append(s["name"])
        # report Class 8 gap (Class 8 Unit Test 1 has no marks for anybody)
        assert not missing, f"no marks visible in grid for: {missing}"

    def test_health_and_activity(self, admin, new_students):
        for s in new_students:
            h = admin.get(f"{BASE}/health/{s['id']}").json()
            assert any(r["academic_year"] == "2026-27" for r in h["records"])
            acts = admin.get(f"{BASE}/students/{s['id']}/activities")
            assert acts.status_code == 200
            body = acts.json()
            items = body if isinstance(body, list) else body.get("activities", body.get("items", []))
            assert len(items) >= 1

    def test_family_teacher_timetable_still_work(self, admin):
        fam = login("parent@greenfield.demo").get(f"{BASE}/dashboard/family")
        assert fam.status_code == 200, fam.text
        t = login("teacher@greenfield.demo").get(f"{BASE}/dashboard/teacher")
        assert t.status_code == 200 and len(t.json()["sections"]) >= 1
        for sec in mdb.sections.find({"tenant_id": GF}):
            r = admin.get(f"{BASE}/timetable/section/{sec['id']}")
            assert r.status_code == 200, r.text


# ---------- Staff ids ----------
class TestStaffIds:
    def test_existing_staff_have_ids(self):
        staff = list(mdb.users.find({"tenant_id": GF, "roles": {"$nin": ["parent", "student", "alumni"]}}))
        ids = [u.get("staff_id") for u in staff]
        assert all(i and re.fullmatch(r"EMP\d{4}", i) for i in ids), ids
        assert len(set(ids)) == len(ids)

    def test_new_staff_gets_next_number(self, admin):
        mx = max(int(u["staff_id"][3:]) for u in mdb.users.find({"tenant_id": GF, "staff_id": {"$regex": "^EMP"}}))
        r = admin.post(f"{BASE}/users", json={"name": "TEST_Staff It5", "email": f"test_staff_it5_{uuid.uuid4().hex[:6]}@greenfield.demo",
                                              "roles": ["teacher"], "password": "Test@12345"})
        assert r.status_code == 200, r.text
        CREATED["users"].append(r.json()["user_id"])
        sid = mdb.users.find_one({"user_id": r.json()["user_id"]})["staff_id"]
        assert sid == f"EMP{mx + 1:04d}", sid


# ---------- Academic year fix ----------
class TestAcademicYear:
    def test_rejected_current_does_not_clear(self, admin):
        r = admin.post(f"{BASE}/config/academic_years", json={"name": "TEST_2027-28", "status": "Active"})
        assert r.status_code == 200, r.text
        CREATED["years"].append(r.json()["id"])
        r2 = admin.post(f"{BASE}/config/academic_years", json={"name": "TEST_cur", "is_current": True})
        if r2.status_code == 200:
            CREATED["years"].append(r2.json()["id"])
        assert r2.status_code == 400
        cur = list(mdb.academic_years.find({"tenant_id": GF, "is_current": True}))
        assert len(cur) == 1 and cur[0]["name"] == "2026-27"
        # PUT on a Planned year with is_current=true is also rejected without clearing
        prev = mdb.academic_years.find_one({"tenant_id": GF, "name": "2025-26"})
        r3 = admin.put(f"{BASE}/config/academic_years/{prev['id']}", json={"name": "2025-26", "is_current": True})
        assert r3.status_code == 400
        cur = list(mdb.academic_years.find({"tenant_id": GF, "is_current": True}))
        assert len(cur) == 1 and cur[0]["name"] == "2026-27"


# ---------- CRM ----------
class TestCRM:
    def test_save_keeps_legacy_subscriptions(self, ops):
        t = mdb.tenants.find_one({"id": GF})
        subs = t.get("subscription") or []
        r = ops.patch(f"{BASE}/platform/tenants/{GF}/crm", json={"subscription": subs, "spoc": t.get("spoc") or {}})
        assert r.status_code == 200, r.text
        assert set(subs) <= set(mdb.tenants.find_one({"id": GF})["subscription"])
        assert "Attendance" in subs and "Exams" in subs

    @pytest.mark.parametrize("k", ["spoc", "compliance", "agreement", "billing"])
    def test_non_object_400(self, ops, k):
        r = ops.patch(f"{BASE}/platform/tenants/{APEX}/crm", json={k: "x"})
        assert r.status_code == 400


# ---------- Campus dashboard ----------
class TestCampusDashboard:
    def test_campus_admin_counts_scoped(self, admin):
        camp = {"id": "TEST_camp_" + uuid.uuid4().hex[:6], "tenant_id": GF, "name": "TEST_Campus2"}
        mdb.campuses.insert_one(dict(camp))
        CREATED["campuses"].append(camp["id"])
        r = admin.post(f"{BASE}/users", json={"name": "TEST_CampusAdm2", "email": f"test_campadm_{uuid.uuid4().hex[:6]}@greenfield.demo",
                                              "roles": ["campus_admin"], "campus_ids": [camp["id"]], "password": "Test@12345"})
        assert r.status_code == 200, r.text
        CREATED["users"].append(r.json()["user_id"])
        s = login(r.json().get("email") or mdb.users.find_one({"user_id": r.json()["user_id"]})["email"], "Test@12345")
        d = s.get(f"{BASE}/dashboard/admin").json()
        assert d["students"] == 0 and d["sections"] == 0, d
        main = login("campus@greenfield.demo").get(f"{BASE}/dashboard/admin").json()
        assert main["students"] == 50 and main["sections"] == 5


# ---------- Message templates ----------
def test_comm_templates_suggested(admin):
    g = admin.get(f"{BASE}/comm-templates").json()
    assert "attendance.absent" in g["suggested"] and g["suggested"]["attendance.absent"]


# ---------- Birthday skip ----------
def test_birthday_skips_demo_addresses(admin):
    today = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()
    sec = mdb.sections.find_one({"tenant_id": GF})
    sid = "TEST_stu_" + uuid.uuid4().hex[:6]
    mdb.students.insert_one({"id": sid, "tenant_id": GF, "name": "TEST_Bday Kid", "status": "Active", "dob": f"2012-{today.month:02d}-{today.day:02d}",
                             "parent_email": "test.parent@example.com", "admission_no": "TEST/BDAY", "current": {"section_id": sec["id"], "grade_id": sec["grade_id"]}})
    CREATED["students"].append(sid)
    r = admin.post(f"{BASE}/birthdays/send-today")
    assert r.status_code == 200, r.text
    rec = mdb.birthday_emails.find_one({"student_id": sid})
    assert rec and rec["status"] == "skipped" and not rec["to"], rec
    # no record in tenant is 'sent' to demo address
    assert mdb.birthday_emails.count_documents({"tenant_id": GF, "status": "sent", "to": {"$regex": r"(@example\.com|\.demo)$"}}) == 0
