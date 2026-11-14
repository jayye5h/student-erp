# Iteration 7: Part 2 - datesheets, admit cards, syllabus, staff attendance/leave, branding logo, tenant isolation, ObjectId leak.
import os
import io
import json
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Demo@1234"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
GF = "t_greenfield"
G8, G9, G10 = "adef1f1308ca", "03f45c5dee84", "954c74c7c199"
EX10, EX9, EX8 = "691165a99666", "3c0e905f782f", "fc45f7eb8937"
MYRA, AARAV10, AARAV8 = "stu_5d567ba0b979", "stu_abb77187c912", "stu_c4baafe98fbe"
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")

_sessions = {}


def login(email, pw=PW):
    if email in _sessions:
        return _sessions[email]
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, f"{email}: {r.status_code} {r.text}"
    _sessions[email] = s
    return s


def no_oid(obj):
    txt = json.dumps(obj)
    assert '"_id"' not in txt and "ObjectId" not in txt


# ---- Auth for all roles
@pytest.mark.parametrize("email", ["admin@greenfield.demo", "principal@greenfield.demo", "teacher@greenfield.demo",
                                   "parent@greenfield.demo", "student@greenfield.demo", "campus@greenfield.demo",
                                   "admin@apex.demo"])
def test_login_roles(email):
    s = login(email)
    me = s.get(f"{BASE}/auth/me")
    assert me.status_code == 200 and me.json()["email"] == email


@pytest.fixture(scope="module")
def ds_setup():
    """Set datesheets on G10 & G9 exams; restore originals afterward."""
    orig = {e: mdb.exams.find_one({"id": e}, {"_id": 0, "datesheet": 1}) for e in (EX10, EX9)}
    yield
    for e, o in orig.items():
        if o and "datesheet" in o:
            mdb.exams.update_one({"id": e}, {"$set": {"datesheet": o["datesheet"]}})
        else:
            mdb.exams.update_one({"id": e}, {"$unset": {"datesheet": ""}})


def subjects_for(s, gid):
    cfg = s.get(f"{BASE}/config").json() if s.get(f"{BASE}/config").status_code == 200 else None
    subs = list(mdb.subjects.find({"tenant_id": GF, "grade_ids": gid}, {"_id": 0, "id": 1, "name": 1}))
    return subs


# ---- Datesheet management
class TestDatesheet:
    def test_put_and_get_datesheet(self, ds_setup):
        a = login("admin@greenfield.demo")
        subs = subjects_for(a, G10)
        assert subs
        entries = [{"subject_id": x["id"], "date": f"2026-09-{10+i:02d}", "time": "09:30", "duration_min": 180, "room": f"R-{i}"}
                   for i, x in enumerate(subs)]
        r = a.put(f"{BASE}/exams/{EX10}/datesheet", json={"entries": entries})
        assert r.status_code == 200, r.text
        assert len(r.json()["entries"]) == len(subs)
        g = a.get(f"{BASE}/exams/{EX10}/datesheet")
        assert g.status_code == 200
        d = g.json()
        no_oid(d)
        e0 = d["entries"][0]
        assert e0["date"] == "2026-09-10" and e0["time"] == "09:30" and e0["duration_min"] == 180 and e0["room"] == "R-0"
        assert e0["subject"] != "—"
        subs9 = subjects_for(a, G9)
        r9 = a.put(f"{BASE}/exams/{EX9}/datesheet", json={"entries": [{"subject_id": subs9[0]["id"], "date": "2026-09-20", "time": "10:00", "duration_min": 120, "room": "H1"}]})
        assert r9.status_code == 200

    def test_put_invalid_subject(self, ds_setup):
        a = login("admin@greenfield.demo")
        r = a.put(f"{BASE}/exams/{EX10}/datesheet", json={"entries": [{"subject_id": "nope", "date": "2026-09-10"}]})
        assert r.status_code == 400

    def test_teacher_parent_cannot_put(self, ds_setup):
        for em in ("teacher@greenfield.demo", "parent@greenfield.demo", "student@greenfield.demo"):
            r = login(em).put(f"{BASE}/exams/{EX10}/datesheet", json={"entries": []})
            assert r.status_code == 403, f"{em} {r.status_code}"

    def test_office_list_and_filter(self, ds_setup):
        for em in ("admin@greenfield.demo", "teacher@greenfield.demo"):
            d = login(em).get(f"{BASE}/datesheets").json()
            no_oid(d)
            ids = {e["id"] for e in d["exams"]}
            assert EX10 in ids and EX9 in ids
        d = login("admin@greenfield.demo").get(f"{BASE}/datesheets?grade_id={G9}").json()
        assert {e["grade_id"] for e in d["exams"]} == {G9}

    def test_parent_view_own_kids(self, ds_setup):
        d = login("parent@greenfield.demo").get(f"{BASE}/datesheets").json()
        no_oid(d)
        grades = {e["grade_id"] for e in d["exams"]}
        assert grades <= {G9, G10} and {G9, G10} <= grades
        for e in d["exams"]:
            sids = {s["id"] for s in e["students"]}
            assert sids == ({AARAV10} if e["grade_id"] == G10 else {MYRA})
        # grade_id param must not widen parent's scope
        d2 = login("parent@greenfield.demo").get(f"{BASE}/datesheets?grade_id={G8}").json()
        assert all(e["grade_id"] in (G9, G10) for e in d2["exams"])

    def test_student_view(self, ds_setup):
        d = login("student@greenfield.demo").get(f"{BASE}/datesheets").json()
        assert {e["grade_id"] for e in d["exams"]} == {G10}
        assert all(len(e["students"]) == 1 for e in d["exams"])

    def test_parent_get_other_grade_datesheet_forbidden(self, ds_setup):
        r = login("parent@greenfield.demo").get(f"{BASE}/exams/{EX8}/datesheet")
        assert r.status_code == 403


# ---- Admit card
class TestAdmitCard:
    def test_admit_card_parent(self, ds_setup):
        a = login("admin@greenfield.demo")
        subs = subjects_for(a, G10)
        a.put(f"{BASE}/exams/{EX10}/datesheet", json={"entries": [{"subject_id": subs[0]["id"], "date": "2026-09-10", "time": "09:30", "duration_min": 180, "room": "R-0"}]})
        r = login("parent@greenfield.demo").get(f"{BASE}/exams/{EX10}/admit-card/{AARAV10}")
        assert r.status_code == 200, r.text
        d = r.json()
        no_oid(d)
        assert d["student"]["name"] == "Aarav Mehta" and d["student"]["grade"] and d["student"]["section"]
        assert d["student"]["admission_no"] and d["student"]["roll_no"] != ""
        assert d["exam"]["name"] and d["entries"][0]["room"] == "R-0"
        assert d["institution"]["name"]

    def test_admit_card_wrong_grade(self, ds_setup):
        r = login("admin@greenfield.demo").get(f"{BASE}/exams/{EX10}/admit-card/{MYRA}")
        assert r.status_code == 400

    def test_admit_card_other_parent_child(self, ds_setup):
        # parent cannot fetch admit card for a non-child student in the same grade
        other = mdb.students.find_one({"tenant_id": GF, "current.grade_id": G10, "id": {"$ne": AARAV10}}, {"_id": 0, "id": 1})
        r = login("parent@greenfield.demo").get(f"{BASE}/exams/{EX10}/admit-card/{other['id']}")
        assert r.status_code in (403, 404)
        r = login("student@greenfield.demo").get(f"{BASE}/exams/{EX10}/admit-card/{other['id']}")
        assert r.status_code in (403, 404)

    def test_admit_card_apex_isolation(self, ds_setup):
        r = login("admin@apex.demo").get(f"{BASE}/exams/{EX10}/admit-card/{AARAV10}")
        assert r.status_code == 404


# ---- Syllabus
class TestSyllabus:
    created = []

    def test_create_update_delete(self):
        a = login("admin@greenfield.demo")
        sub = subjects_for(a, G10)[0]
        ay = mdb.academic_years.find_one({"tenant_id": GF, "is_current": True})["id"]
        r = a.post(f"{BASE}/syllabus", json={"grade_id": G10, "subject_id": sub["id"], "academic_year_id": ay,
                                             "title": "TEST_Unit Algebra", "topics": [{"title": "A"}, {"title": "B"}]})
        assert r.status_code == 200, r.text
        u = r.json()
        no_oid(u)
        uid = u["id"]
        TestSyllabus.created.append(uid)
        assert u["progress"] == 0 and len(u["topics"]) == 2
        p = a.patch(f"{BASE}/syllabus/{uid}", json={"topic_id": "tp0", "topic_status": "Completed"}).json()
        assert p["progress"] == 50 and p["status"] == "In Progress"
        p = a.patch(f"{BASE}/syllabus/{uid}", json={"topic_id": "tp1", "topic_status": "Completed"}).json()
        assert p["progress"] == 100 and p["status"] == "Completed"
        assert a.patch(f"{BASE}/syllabus/{uid}", json={"status": "Bogus"}).status_code == 400

    def test_parent_student_view_only(self):
        uid = TestSyllabus.created[0]
        for em in ("parent@greenfield.demo", "student@greenfield.demo"):
            s = login(em)
            lst = s.get(f"{BASE}/syllabus").json()
            assert any(u["id"] == uid for u in lst)
            assert s.patch(f"{BASE}/syllabus/{uid}", json={"status": "Planned"}).status_code == 403
            assert s.delete(f"{BASE}/syllabus/{uid}").status_code == 403
            assert s.post(f"{BASE}/syllabus", json={"grade_id": G10, "subject_id": "x", "academic_year_id": "x", "title": "TEST_x"}).status_code == 403

    def test_parent_grade_param_cannot_widen(self):
        a = login("admin@greenfield.demo")
        sub = subjects_for(a, G8)[0]
        ay = mdb.academic_years.find_one({"tenant_id": GF, "is_current": True})["id"]
        u = a.post(f"{BASE}/syllabus", json={"grade_id": G8, "subject_id": sub["id"], "academic_year_id": ay, "title": "TEST_G8 unit"}).json()
        TestSyllabus.created.append(u["id"])
        lst = login("student@greenfield.demo").get(f"{BASE}/syllabus?grade_id={G8}").json()
        assert not any(x["grade_id"] == G8 for x in lst), "student sees grade 8 syllabus via grade_id param"

    def test_apex_isolation(self):
        lst = login("admin@apex.demo").get(f"{BASE}/syllabus").json()
        assert not any(u["id"] in TestSyllabus.created for u in lst)
        assert login("admin@apex.demo").delete(f"{BASE}/syllabus/{TestSyllabus.created[0]}").status_code == 404

    def test_zz_cleanup(self):
        a = login("admin@greenfield.demo")
        for uid in TestSyllabus.created:
            assert a.delete(f"{BASE}/syllabus/{uid}").status_code in (200, 404)
        assert not any(u["id"] in TestSyllabus.created for u in a.get(f"{BASE}/syllabus").json())


# ---- Staff attendance & leave
class TestStaff:
    leave_ids = []
    att_keys = []

    def test_manager_roles_can_view_attendance(self):
        for em in ("admin@greenfield.demo", "principal@greenfield.demo", "campus@greenfield.demo"):
            r = login(em).get(f"{BASE}/staff/attendance?date=2030-01-07")
            assert r.status_code == 200, em
            no_oid(r.json())
        assert login("teacher@greenfield.demo").get(f"{BASE}/staff/attendance?date=2030-01-07").status_code == 403
        assert login("parent@greenfield.demo").get(f"{BASE}/staff/attendance?date=2030-01-07").status_code == 403

    def test_mark_attendance(self):
        a = login("admin@greenfield.demo")
        staff = a.get(f"{BASE}/staff/attendance?date=2030-01-07").json()["staff"]
        t = next(s for s in staff if s["email"] == "teacher@greenfield.demo")
        r = a.post(f"{BASE}/staff/attendance", json={"date": "2030-01-07", "records": [{"user_id": t["user_id"], "status": "Absent", "note": "TEST_"}]})
        assert r.status_code == 200 and r.json()["marked"] == 1
        TestStaff.att_keys.append((t["user_id"], "2030-01-07"))
        d = a.get(f"{BASE}/staff/attendance?date=2030-01-07").json()
        assert next(s for s in d["staff"] if s["user_id"] == t["user_id"])["status"] == "Absent"
        assert a.post(f"{BASE}/staff/attendance", json={"date": "2030-01-07", "records": [{"user_id": t["user_id"], "status": "Bogus"}]}).status_code == 400
        assert login("teacher@greenfield.demo").post(f"{BASE}/staff/attendance", json={"date": "2030-01-07", "records": []}).status_code == 403

    def test_leave_apply_approve_marks_on_leave(self):
        t = login("teacher@greenfield.demo")
        r = t.post(f"{BASE}/staff/leaves", json={"from_date": "2030-02-04", "to_date": "2030-02-05", "type": "Sick", "reason": "TEST_leave"})
        assert r.status_code == 200, r.text
        lv = r.json()
        TestStaff.leave_ids.append(lv["id"])
        assert lv["days"] == 2 and lv["status"] == "Pending"
        mine = t.get(f"{BASE}/staff/leaves").json()
        assert all(x["user_id"] == lv["user_id"] for x in mine)
        assert t.post(f"{BASE}/staff/leaves/{lv['id']}/decide", json={"status": "Approved"}).status_code == 403
        a = login("principal@greenfield.demo")
        assert a.post(f"{BASE}/staff/leaves/{lv['id']}/decide", json={"status": "Approved"}).status_code == 200
        assert a.post(f"{BASE}/staff/leaves/{lv['id']}/decide", json={"status": "Rejected"}).status_code == 400
        for d in ("2030-02-04", "2030-02-05"):
            TestStaff.att_keys.append((lv["user_id"], d))
            att = login("admin@greenfield.demo").get(f"{BASE}/staff/attendance?date={d}").json()
            assert next(s for s in att["staff"] if s["user_id"] == lv["user_id"])["status"] == "On Leave"

    def test_leave_validation(self):
        t = login("teacher@greenfield.demo")
        assert t.post(f"{BASE}/staff/leaves", json={"from_date": "2030-02-05", "to_date": "2030-02-04", "reason": "TEST_"}).status_code == 400
        assert t.post(f"{BASE}/staff/leaves", json={"from_date": "2030-02-05", "to_date": "2030-02-06", "type": "Bogus", "reason": "TEST_"}).status_code == 400
        assert login("parent@greenfield.demo").post(f"{BASE}/staff/leaves", json={"from_date": "2030-02-05", "to_date": "2030-02-06", "reason": "TEST_"}).status_code == 403

    def test_leave_bad_date_format(self):
        r = login("teacher@greenfield.demo").post(f"{BASE}/staff/leaves", json={"from_date": "abc", "to_date": "abd", "reason": "TEST_"})
        if r.status_code == 200:
            TestStaff.leave_ids.append(r.json()["id"])
        assert r.status_code in (400, 422), f"got {r.status_code}"

    def test_leave_reject_and_campus_admin(self):
        t = login("teacher@greenfield.demo")
        lv = t.post(f"{BASE}/staff/leaves", json={"from_date": "2030-03-04", "to_date": "2030-03-04", "reason": "TEST_rej"}).json()
        TestStaff.leave_ids.append(lv["id"])
        c = login("campus@greenfield.demo")
        assert any(x["id"] == lv["id"] for x in c.get(f"{BASE}/staff/leaves?status=Pending").json())
        assert c.post(f"{BASE}/staff/leaves/{lv['id']}/decide", json={"status": "Rejected"}).status_code == 200
        att = login("admin@greenfield.demo").get(f"{BASE}/staff/attendance?date=2030-03-04").json()
        assert next(s for s in att["staff"] if s["user_id"] == lv["user_id"])["status"] is None

    def test_apex_isolation(self):
        x = login("admin@apex.demo")
        leaves = x.get(f"{BASE}/staff/leaves").json()
        assert not any(l["id"] in TestStaff.leave_ids for l in leaves)
        staff = x.get(f"{BASE}/staff/attendance?date=2030-01-07").json()["staff"]
        assert not any((s.get("email") or "").endswith("@greenfield.demo") for s in staff)
        if TestStaff.leave_ids:
            assert x.post(f"{BASE}/staff/leaves/{TestStaff.leave_ids[0]}/decide", json={"status": "Approved"}).status_code in (400, 404)

    def test_zz_cleanup(self):
        # no delete API exists for staff leaves/attendance; remove only records this test created
        for lid in TestStaff.leave_ids:
            mdb.staff_leaves.delete_one({"id": lid, "tenant_id": GF})
        for uid, d in TestStaff.att_keys:
            mdb.staff_attendance.delete_one({"tenant_id": GF, "user_id": uid, "date": d})


# ---- Branding logo
class TestBranding:
    def test_logo_upload_and_serve(self):
        orig = mdb.tenants.find_one({"id": GF}, {"_id": 0, "logo": 1}) or {}
        prev_files = [f["id"] for f in mdb.files.find({"tenant_id": GF, "kind": "logo", "is_deleted": False}, {"id": 1})]
        try:
            a = login("admin@greenfield.demo")
            r = a.post(f"{BASE}/branding/logo", files={"file": ("TEST_logo.png", io.BytesIO(PNG), "image/png")})
            assert r.status_code == 200, r.text
            url = r.json()["logo"]
            assert "/api/files/" in url and url.startswith("https://")
            g = requests.get(url)
            assert g.status_code == 200 and g.headers["content-type"].startswith("image/png") and g.content == PNG
            c = login("campus@greenfield.demo")
            r2 = c.post(f"{BASE}/branding/logo", files={"file": ("TEST_logo2.png", io.BytesIO(PNG), "image/png")})
            assert r2.status_code == 200
            assert requests.get(url).status_code == 404  # replaced logo soft-deleted
            card = a.get(f"{BASE}/exams/{EX10}/admit-card/{AARAV10}")
            if card.status_code == 200:
                assert card.json()["institution"]["logo"] == r2.json()["logo"]
            assert a.post(f"{BASE}/branding/logo", files={"file": ("x.txt", io.BytesIO(b"hello"), "text/plain")}).status_code == 400
            assert a.post(f"{BASE}/branding/logo", files={"file": ("big.png", io.BytesIO(b"0" * 1_100_000), "image/png")}).status_code == 400
            for em in ("teacher@greenfield.demo", "parent@greenfield.demo", "principal@greenfield.demo"):
                assert login(em).post(f"{BASE}/branding/logo", files={"file": ("TEST.png", io.BytesIO(PNG), "image/png")}).status_code == 403
            ap = mdb.tenants.find_one({"id": "t_apex"}, {"_id": 0, "logo": 1}) or {}
            assert ap.get("logo") != r2.json()["logo"]
        finally:
            mdb.files.update_many({"tenant_id": GF, "kind": "logo", "id": {"$nin": prev_files}}, {"$set": {"is_deleted": True}})
            if prev_files:
                mdb.files.update_many({"id": {"$in": prev_files}}, {"$set": {"is_deleted": False}})
            if "logo" in orig:
                mdb.tenants.update_one({"id": GF}, {"$set": {"logo": orig["logo"]}})
            else:
                mdb.tenants.update_one({"id": GF}, {"$unset": {"logo": ""}})


# ---- Tenant isolation for exams/datesheets
def test_apex_isolation_exams_datesheets(ds_setup):
    x = login("admin@apex.demo")
    ex = x.get(f"{BASE}/exams")
    assert ex.status_code in (200, 403)
    if ex.status_code == 200:
        assert not any(e["id"] in (EX10, EX9, EX8) for e in ex.json())
    ds = x.get(f"{BASE}/datesheets")
    if ds.status_code == 200:
        assert not any(e["id"] in (EX10, EX9) for e in ds.json()["exams"])
    assert x.get(f"{BASE}/exams/{EX10}/datesheet").status_code in (403, 404)
    assert x.put(f"{BASE}/exams/{EX10}/datesheet", json={"entries": []}).status_code in (403, 404)
