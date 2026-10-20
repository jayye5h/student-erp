# Timetable (structure, section week, slot upsert/clash, teacher/me, substitutions) + messaging status tests
import os
import json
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


def next_weekday(wd):  # 0=Mon
    d = dt.date.today() + dt.timedelta(days=1)
    while d.weekday() != wd:
        d += dt.timedelta(days=1)
    return d.isoformat()


@pytest.fixture(scope="module")
def admin():
    return login("admin@greenfield.demo")


@pytest.fixture(scope="module")
def teacher():
    return login("teacher@greenfield.demo")


@pytest.fixture(scope="module")
def parent():
    return login("parent@greenfield.demo")


@pytest.fixture(scope="module")
def student():
    return login("student@greenfield.demo")


@pytest.fixture(scope="module")
def ctx(admin):
    c = admin.get(f"{BASE}/config/all").json()
    grades = {g["id"]: g["name"] for g in c["grades"]}
    secs = {f"{grades[s['grade_id']].replace('Class ', '')}-{s['name']}": s for s in c["sections"]}
    users = {u["email"]: u for u in mdb.users.find({"tenant_id": TID}, {"_id": 0})}
    return {"cfg": c, "secs": secs, "users": users}


@pytest.fixture(scope="module", autouse=True)
def backup_restore():
    t = mdb.tenants.find_one({"id": TID}, {"_id": 0, "timetable": 1}) or {}
    slots = list(mdb.timetable_slots.find({"tenant_id": TID}, {"_id": 0}))
    n_before = mdb.notifications.count_documents({})
    yield
    if t.get("timetable"):
        mdb.tenants.update_one({"id": TID}, {"$set": {"timetable": t["timetable"]}})
    else:
        mdb.tenants.update_one({"id": TID}, {"$unset": {"timetable": ""}})
    mdb.timetable_slots.delete_many({"tenant_id": TID})
    if slots:
        mdb.timetable_slots.insert_many(slots)
    mdb.substitutions.delete_many({"tenant_id": TID, "reason": {"$regex": "^TEST_"}})
    mdb.notifications.delete_many({"tenant_id": TID, "event": "timetable.substitution"})


class TestMessagingStatus:
    def test_status(self, admin):
        r = admin.get(f"{BASE}/messaging/status")
        assert r.status_code == 200
        assert r.json() == {"sms": "not_configured", "email": "not_configured"}


class TestStructure:
    def test_get_structure(self, admin):
        r = admin.get(f"{BASE}/timetable/structure")
        assert r.status_code == 200
        d = r.json()
        assert d["days"] == ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        assert [p["id"] for p in d["periods"]] == ["p1", "p2", "p3", "b1", "p4", "p5", "b2", "p6", "p7", "p8"]

    def test_overlap_400(self, admin):
        d = admin.get(f"{BASE}/timetable/structure").json()
        d["periods"][1]["start"] = "08:30"
        r = admin.put(f"{BASE}/timetable/structure", json=d)
        assert r.status_code == 400 and "overlaps" in r.json()["detail"]

    def test_start_ge_end_400(self, admin):
        d = admin.get(f"{BASE}/timetable/structure").json()
        d["periods"][0]["end"] = "08:00"
        r = admin.put(f"{BASE}/timetable/structure", json=d)
        assert r.status_code == 400

    def test_bad_day_400(self, admin):
        d = admin.get(f"{BASE}/timetable/structure").json()
        d["days"] = ["Funday"]
        assert admin.put(f"{BASE}/timetable/structure", json=d).status_code == 400

    def test_teacher_cannot_edit_structure(self, teacher, admin):
        d = admin.get(f"{BASE}/timetable/structure").json()
        assert teacher.put(f"{BASE}/timetable/structure", json=d).status_code == 403

    def test_save_same_structure_clears_nothing(self, admin):
        d = admin.get(f"{BASE}/timetable/structure").json()
        r = admin.put(f"{BASE}/timetable/structure", json=d)
        assert r.status_code == 200 and r.json()["cleared_slots"] == 0


class TestSectionAndSlots:
    def test_section_week(self, admin, ctx):
        sid = ctx["secs"]["10-A"]["id"]
        r = admin.get(f"{BASE}/timetable/section/{sid}?date=2026-01-14")
        assert r.status_code == 200
        d = r.json()
        assert len(d["slots"]) == 48
        assert d["week_start"] == "2026-01-12" and d["dates"]["Wed"] == "2026-01-14"
        assert all("_id" not in s for s in d["slots"])

    def test_slot_save_and_clear_and_label(self, admin, ctx):
        sid = ctx["secs"]["10-A"]["id"]
        orig = mdb.timetable_slots.find_one({"tenant_id": TID, "section_id": sid, "day": "Sat", "period_id": "p8"}, {"_id": 0})
        r = admin.put(f"{BASE}/timetable/section/{sid}/slot", json={"day": "Sat", "period_id": "p8", "label": "TEST_Library", "room": "R1"})
        assert r.status_code == 200
        wk = admin.get(f"{BASE}/timetable/section/{sid}").json()
        s = next(x for x in wk["slots"] if x["day"] == "Sat" and x["period_id"] == "p8")
        assert s["subject"] == "TEST_Library" and s["room"] == "R1"
        r = admin.put(f"{BASE}/timetable/section/{sid}/slot", json={"day": "Sat", "period_id": "p8"})
        assert r.json().get("cleared") is True
        wk = admin.get(f"{BASE}/timetable/section/{sid}").json()
        assert not any(x["day"] == "Sat" and x["period_id"] == "p8" for x in wk["slots"])
        if orig:  # restore
            body = {k: orig.get(k) for k in ("day", "period_id", "subject_id", "teacher_id", "label")}
            body["room"] = orig.get("room") or ""
            assert admin.put(f"{BASE}/timetable/section/{sid}/slot", json=body).status_code == 200

    def test_break_period_invalid(self, admin, ctx):
        sid = ctx["secs"]["10-A"]["id"]
        r = admin.put(f"{BASE}/timetable/section/{sid}/slot", json={"day": "Mon", "period_id": "b1", "label": "x"})
        assert r.status_code == 400

    def test_teacher_clash_409(self, admin, ctx):
        # find a slot in another section with a teacher, then try to assign same teacher same day/period in 10-A
        a_sid = ctx["secs"]["10-A"]["id"]
        other = mdb.timetable_slots.find_one({"tenant_id": TID, "section_id": {"$ne": a_sid}, "teacher_id": {"$ne": None}})
        mine = mdb.timetable_slots.find_one({"tenant_id": TID, "section_id": a_sid, "day": other["day"], "period_id": other["period_id"]}, {"_id": 0})
        r = admin.put(f"{BASE}/timetable/section/{a_sid}/slot", json={"day": other["day"], "period_id": other["period_id"],
                                                                      "subject_id": other["subject_id"] if mine is None else (mine.get("subject_id") or other["subject_id"]),
                                                                      "teacher_id": other["teacher_id"]})
        if mine and mine.get("teacher_id") == other["teacher_id"]:
            pytest.skip("seed already has clash")
        assert r.status_code in (409, 404), r.text  # 404 if subject not for grade
        if r.status_code == 409:
            assert "already teaches" in r.json()["detail"]

    def test_teacher_put_slot_403(self, teacher, ctx):
        sid = ctx["secs"]["10-A"]["id"]
        r = teacher.put(f"{BASE}/timetable/section/{sid}/slot", json={"day": "Mon", "period_id": "p1", "label": "x"})
        assert r.status_code == 403

    def test_invalid_date_handled(self, admin, ctx):
        sid = ctx["secs"]["10-A"]["id"]
        r = admin.get(f"{BASE}/timetable/section/{sid}?date=notadate")
        assert r.status_code in (400, 422), f"got {r.status_code}"


class TestRoleViews:
    def test_teacher_me(self, teacher):
        r = teacher.get(f"{BASE}/timetable/teacher/me")
        assert r.status_code == 200
        d = r.json()
        assert len(d["slots"]) > 0 and all(s["section"] for s in d["slots"])

    def test_teacher_views_any_section(self, teacher, ctx):
        assert teacher.get(f"{BASE}/timetable/section/{ctx['secs']['9-B']['id']}").status_code == 200

    def test_parent_children_sections(self, parent, ctx):
        assert parent.get(f"{BASE}/timetable/section/{ctx['secs']['9-A']['id']}").status_code == 200
        assert parent.get(f"{BASE}/timetable/section/{ctx['secs']['10-A']['id']}").status_code == 200
        assert parent.get(f"{BASE}/timetable/section/{ctx['secs']['10-B']['id']}").status_code == 404
        assert parent.get(f"{BASE}/timetable/teacher/me").status_code == 403
        assert parent.get(f"{BASE}/timetable/day?date=2026-01-14").status_code == 403

    def test_student_own_section(self, student, ctx):
        assert student.get(f"{BASE}/timetable/section/{ctx['secs']['10-A']['id']}").status_code == 200
        assert student.get(f"{BASE}/timetable/section/{ctx['secs']['9-A']['id']}").status_code == 404

    def test_cross_tenant(self, ctx):
        apex = login("admin@apex.demo")
        assert apex.get(f"{BASE}/timetable/section/{ctx['secs']['10-A']['id']}").status_code == 404


class TestSubstitutions:
    def test_full_flow(self, admin, ctx):
        anita = ctx["users"]["teacher@greenfield.demo"]["user_id"]
        wed = next_weekday(2)
        d = admin.get(f"{BASE}/timetable/day", params={"date": wed, "teacher_id": anita}).json()
        assert d["day"] == "Wed" and len(d["periods"]) > 0
        p = next(x for x in d["periods"] if x["free_teachers"] and not x["substitution"])
        free = p["free_teachers"][0]
        # same teacher -> 400
        r = admin.post(f"{BASE}/timetable/substitutions", json={"date": wed, "section_id": p["section_id"], "period_id": p["period_id"],
                                                                "substitute_teacher_id": anita, "reason": "TEST_x"})
        assert r.status_code == 400
        # busy teacher -> 409
        busy = mdb.timetable_slots.find_one({"tenant_id": TID, "day": "Wed", "period_id": p["period_id"], "teacher_id": {"$nin": [anita, None]}})
        if busy:
            r = admin.post(f"{BASE}/timetable/substitutions", json={"date": wed, "section_id": p["section_id"], "period_id": p["period_id"],
                                                                    "substitute_teacher_id": busy["teacher_id"], "reason": "TEST_x"})
            assert r.status_code == 409
        r = admin.post(f"{BASE}/timetable/substitutions", json={"date": wed, "section_id": p["section_id"], "period_id": p["period_id"],
                                                                "substitute_teacher_id": free["user_id"], "reason": "TEST_leave"})
        assert r.status_code == 200, r.text
        sub = r.json()
        assert "_id" not in sub and sub["original_teacher_id"] == anita
        # listed in day overview
        d2 = admin.get(f"{BASE}/timetable/day", params={"date": wed, "teacher_id": anita}).json()
        assert any(s["id"] == sub["id"] for s in d2["substitutions"])
        # shows in section week
        wk = admin.get(f"{BASE}/timetable/section/{p['section_id']}", params={"date": wed}).json()
        assert any(s["id"] == sub["id"] and s["substitute"] == free["name"] for s in wk["substitutions"])
        # notification logged
        n = admin.get(f"{BASE}/logs/notifications").json()
        assert any(x["event"] == "timetable.substitution" and x["to"] == free["name"] and x["status"] == "Delivered" for x in n)
        # substitute's my week
        email = next(e for e, u in ctx["users"].items() if u["user_id"] == free["user_id"])
        sw = login(email).get(f"{BASE}/timetable/teacher/me", params={"date": wed}).json()
        assert any(x["id"] == sub["id"] for x in sw["duties"])
        # anita sees covered
        aw = login("teacher@greenfield.demo").get(f"{BASE}/timetable/teacher/me", params={"date": wed}).json()
        assert [wed, p["section_id"], p["period_id"]] in aw["covered"]
        # double-booking the substitute in same period for another of anita's sections (if any) -> 409
        # cancel
        assert admin.delete(f"{BASE}/timetable/substitutions/{sub['id']}").status_code == 200
        assert admin.delete(f"{BASE}/timetable/substitutions/{sub['id']}").status_code == 404
        d3 = admin.get(f"{BASE}/timetable/day", params={"date": wed}).json()
        assert not any(s["id"] == sub["id"] for s in d3["substitutions"])

    def test_bad_date_sub(self, admin, ctx):
        r = admin.post(f"{BASE}/timetable/substitutions", json={"date": "bad", "section_id": "x", "period_id": "p1", "substitute_teacher_id": "x"})
        assert r.status_code in (400, 422), f"got {r.status_code}"

    def test_teacher_cannot_sub(self, teacher):
        assert teacher.get(f"{BASE}/timetable/day?date=2026-01-14").status_code == 403


class TestRemovePeriodClears:
    def test_remove_p8_and_restore(self, admin):
        d = admin.get(f"{BASE}/timetable/structure").json()
        n_p8 = mdb.timetable_slots.count_documents({"tenant_id": TID, "period_id": "p8"})
        d2 = json.loads(json.dumps(d))
        d2["periods"] = [p for p in d2["periods"] if p["id"] != "p8"]
        r = admin.put(f"{BASE}/timetable/structure", json=d2)
        assert r.status_code == 200 and r.json()["cleared_slots"] == n_p8
        # restore default (fixture restores slots)
        assert admin.put(f"{BASE}/timetable/structure", json=d).status_code == 200
