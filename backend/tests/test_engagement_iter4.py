# Iteration 4: principal desk, online classes, achievements/HoF, health, activities, period attendance,
# timetable auto-generate, substitution class notifications, re-admission, students CSV export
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
TS = dt.datetime.utcnow().isoformat()


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, f"{email}: {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="module")
def S():
    return {k: login(f"{k}@greenfield.demo") for k in ("admin", "principal", "teacher", "parent", "student", "meera.iyer")}


@pytest.fixture(scope="module")
def ctx(S):
    c = S["admin"].get(f"{BASE}/config/all").json()
    grades = {g["id"]: g["name"] for g in c["grades"]}
    secs = {f"{grades[s['grade_id']].replace('Class ', '')}-{s['name']}": s for s in c["sections"]}
    subs = {s["name"]: s for s in c["subjects"]}
    users = {u["email"]: u for u in mdb.users.find({"tenant_id": TID}, {"_id": 0})}
    myra = mdb.students.find_one({"tenant_id": TID, "name": "Myra Mehta", "parent_user_ids": users["parent@greenfield.demo"]["user_id"]}, {"_id": 0})
    aarav = mdb.students.find_one({"tenant_id": TID, "user_id": users["student@greenfield.demo"]["user_id"]}, {"_id": 0})
    return {"secs": secs, "subs": subs, "users": users, "myra": myra, "aarav": aarav}


# ---------- Principal's desk ----------
class TestPrincipalDesk:
    def test_publish_and_audience(self, S, ctx):
        a = S["admin"]
        ids = []
        try:
            r = a.post(f"{BASE}/principal-messages", json={"title": f"TEST_all {TS}", "body": "hello", "audience": "all",
                                                           "audio_url": "https://x.test/a.mp3", "video_url": "https://youtu.be/x"})
            assert r.status_code == 200, r.text
            ids.append(r.json()["id"])
            assert "_id" not in r.json()
            r = S["principal"].post(f"{BASE}/principal-messages", json={"title": f"TEST_8A {TS}", "body": "x", "audience": "section", "target_ids": [ctx["secs"]["8-A"]["id"]]})
            assert r.status_code == 200, r.text
            ids.append(r.json()["id"])
            r = a.post(f"{BASE}/principal-messages", json={"title": f"TEST_9A {TS}", "body": "x", "audience": "section", "target_ids": [ctx["secs"]["9-A"]["id"]]})
            ids.append(r.json()["id"])
            r = a.post(f"{BASE}/principal-messages", json={"title": f"TEST_staff {TS}", "body": "x", "audience": "staff"})
            ids.append(r.json()["id"])
            assert a.post(f"{BASE}/principal-messages", json={"title": "TEST_bad", "body": "x", "audio_url": "http://x"}).status_code == 400
            assert a.post(f"{BASE}/principal-messages", json={"title": "TEST_bad", "body": "x", "audience": "section"}).status_code == 400
            assert a.post(f"{BASE}/principal-messages", json={"title": "TEST_bad", "body": "x", "audience": "xyz"}).status_code == 400
            assert S["teacher"].post(f"{BASE}/principal-messages", json={"title": "TEST_bad", "body": "x"}).status_code == 403
            assert S["parent"].post(f"{BASE}/principal-messages", json={"title": "TEST_bad", "body": "x"}).status_code == 403
            pt = {m["title"] for m in S["parent"].get(f"{BASE}/principal-messages").json()}
            assert f"TEST_all {TS}" in pt and f"TEST_9A {TS}" in pt
            assert f"TEST_8A {TS}" not in pt and f"TEST_staff {TS}" not in pt
            st = {m["title"] for m in S["student"].get(f"{BASE}/principal-messages").json()}  # Aarav 10-A
            assert f"TEST_all {TS}" in st and f"TEST_9A {TS}" not in st and f"TEST_8A {TS}" not in st
            tt = {m["title"] for m in S["meera.iyer"].get(f"{BASE}/principal-messages").json()}  # Meera CT 9-A
            assert f"TEST_staff {TS}" in tt and f"TEST_9A {TS}" in tt and f"TEST_8A {TS}" not in tt
        finally:
            mdb.principal_messages.delete_many({"id": {"$in": ids}})
            mdb.principal_messages.delete_many({"tenant_id": TID, "title": {"$regex": "^TEST_"}})


# ---------- Online classes ----------
class TestOnlineClasses:
    def test_flow(self, S, ctx):
        t = S["teacher"]
        sec = ctx["secs"]["10-A"]["id"]
        maths = ctx["subs"]["Mathematics"]["id"] if "Mathematics" in ctx["subs"] else next(v["id"] for k, v in ctx["subs"].items() if k.startswith("Math"))
        eng = next(v["id"] for k, v in ctx["subs"].items() if k.startswith("English"))
        cid = None
        try:
            body = {"section_id": sec, "subject_id": maths, "title": f"TEST_OC {TS}", "start_at": "2026-12-01T10:00", "meeting_link": "https://meet.google.com/abc"}
            assert t.post(f"{BASE}/online-classes", json={**body, "subject_id": eng}).status_code == 403
            assert t.post(f"{BASE}/online-classes", json={**body, "meeting_link": "http://meet"}).status_code == 400
            assert S["parent"].post(f"{BASE}/online-classes", json=body).status_code == 403
            r = t.post(f"{BASE}/online-classes", json=body)
            assert r.status_code == 200, r.text
            cid = r.json()["id"]
            sl = S["student"].get(f"{BASE}/online-classes").json()
            row = next(x for x in sl if x["id"] == cid)
            assert row["attended_count"] == 0 and "attendance" not in row
            j = S["student"].post(f"{BASE}/online-classes/{cid}/join")
            assert j.status_code == 200 and j.json()["attendance_recorded"] is True
            assert j.json()["meeting_link"] == body["meeting_link"]
            S["student"].post(f"{BASE}/online-classes/{cid}/join")  # idempotent
            row = next(x for x in t.get(f"{BASE}/online-classes").json() if x["id"] == cid)
            assert row["attended_count"] == 1 and row["attendance"] == [ctx["aarav"]["id"]]
            # Myra (9-A) is not in 10-A -> parent sees it because Aarav is 10-A
            prow = next(x for x in S["parent"].get(f"{BASE}/online-classes").json() if x["id"] == cid)
            assert prow["my_children_attended"] == [ctx["aarav"]["id"]]
            assert t.patch(f"{BASE}/online-classes/{cid}", json={"recording_status": "Bogus"}).status_code == 400
            assert S["meera.iyer"].patch(f"{BASE}/online-classes/{cid}", json={"recording_status": "Available"}).status_code == 403
            assert t.patch(f"{BASE}/online-classes/{cid}", json={"recording_status": "Available", "recording_url": "https://rec.test/1"}).status_code == 200
            row = next(x for x in S["student"].get(f"{BASE}/online-classes").json() if x["id"] == cid)
            assert row["recording_status"] == "Available" and row["recording_url"] == "https://rec.test/1"
            # notification in-app to students
            n = S["admin"].get(f"{BASE}/logs/notifications").json()
            assert any(x["event"] == "online_class.scheduled" and TS in x.get("message", x.get("body", str(x))) for x in n)
        finally:
            if cid:
                mdb.online_classes.delete_one({"id": cid})

    def test_recording_url_http_accepted(self, S, ctx):
        """Code review: PATCH does not validate recording_url scheme"""
        sec = ctx["secs"]["10-A"]["id"]
        maths = next(v["id"] for k, v in ctx["subs"].items() if k.startswith("Math"))
        r = S["teacher"].post(f"{BASE}/online-classes", json={"section_id": sec, "subject_id": maths, "title": f"TEST_OC2 {TS}", "start_at": "2026-12-01T11:00", "meeting_link": "https://x.test"})
        cid = r.json()["id"]
        try:
            rr = S["teacher"].patch(f"{BASE}/online-classes/{cid}", json={"recording_status": "Available", "recording_url": "javascript:alert(1)"})
            assert rr.status_code == 400, f"recording_url not validated: {rr.status_code}"
        finally:
            mdb.online_classes.delete_one({"id": cid})


# ---------- Achievements ----------
class TestAchievements:
    def test_workflow(self, S, ctx):
        myra = ctx["myra"]["id"]
        aid = rid = None
        try:
            r = S["parent"].post(f"{BASE}/achievements", json={"student_id": myra, "title": f"TEST_ACH {TS}", "category": "Sports", "level": "District", "date": "2026-01-10"})
            assert r.status_code == 200, r.text
            aid = r.json()["id"]
            assert r.json()["status"] == "Submitted"
            assert S["admin"].post(f"{BASE}/achievements/{aid}/action", json={"action": "approve"}).status_code == 400
            assert S["teacher"].post(f"{BASE}/achievements/{aid}/action", json={"action": "verify"}).status_code == 403  # Anita not CT of 9-A
            assert S["parent"].post(f"{BASE}/achievements/{aid}/action", json={"action": "verify"}).status_code == 403
            assert S["meera.iyer"].post(f"{BASE}/achievements/{aid}/action", json={"action": "bogus"}).status_code == 400
            r = S["meera.iyer"].post(f"{BASE}/achievements/{aid}/action", json={"action": "verify"})
            assert r.status_code == 200 and r.json()["status"] == "Verified"
            assert S["meera.iyer"].post(f"{BASE}/achievements/{aid}/action", json={"action": "approve"}).status_code == 403
            assert S["principal"].post(f"{BASE}/achievements/{aid}/action", json={"action": "publish"}).status_code == 400
            assert S["principal"].post(f"{BASE}/achievements/{aid}/action", json={"action": "approve"}).json()["status"] == "Approved"
            r = S["principal"].post(f"{BASE}/achievements/{aid}/action", json={"action": "publish", "hall_of_fame": True})
            assert r.json()["status"] == "Published"
            hof = S["parent"].get(f"{BASE}/hall-of-fame").json()
            e = next(x for x in hof if x["id"] == aid)
            assert e["student_name"] == "Myra Mehta" and e["class"].endswith("9-A")
            assert S["student"].get(f"{BASE}/hall-of-fame").status_code == 200
            doc = mdb.achievements.find_one({"id": aid})
            assert [h["status"] for h in doc["history"]] == ["Submitted", "Verified", "Approved", "Published"]
            acts = S["parent"].get(f"{BASE}/students/{myra}/activities").json()
            assert any(x["id"] == aid for x in acts["achievements"])
            assert S["admin"].post(f"{BASE}/achievements/{aid}/action", json={"action": "reject"}).status_code == 403
            # reject path
            rid = S["student"].post(f"{BASE}/achievements", json={"student_id": ctx["aarav"]["id"], "title": f"TEST_REJ {TS}", "category": "Arts", "level": "School", "date": "2026-01-10"}).json()["id"]
            assert S["student"].post(f"{BASE}/achievements", json={"student_id": myra, "title": "TEST_x", "category": "Arts", "level": "School", "date": "2026-01-10"}).status_code in (403, 404)
            assert S["teacher"].post(f"{BASE}/achievements/{rid}/action", json={"action": "reject"}).json()["status"] == "Rejected"
            q = S["admin"].get(f"{BASE}/achievements?status=Rejected").json()
            assert any(x["id"] == rid for x in q)
        finally:
            mdb.achievements.delete_many({"id": {"$in": [x for x in (aid, rid) if x]}})
            mdb.achievements.delete_many({"tenant_id": TID, "title": {"$regex": "^TEST_"}})


# ---------- Health ----------
class TestHealth:
    def test_access_and_audit(self, S, ctx):
        myra = ctx["myra"]["id"]
        hid = None
        uid = None
        try:
            r = S["admin"].get(f"{BASE}/health/{myra}")
            assert r.status_code == 200
            d = r.json()
            assert len(d["records"]) >= 3 and d["can_edit"] is True and d["medical"] == "Peanut allergy"
            assert S["teacher"].get(f"{BASE}/health/{ctx['aarav']['id']}").status_code == 403  # Anita CT 10-A
            assert S["meera.iyer"].get(f"{BASE}/health/{myra}").status_code == 403
            pd = S["parent"].get(f"{BASE}/health/{myra}").json()
            assert "medical" not in pd and pd["can_edit"] is False and len(pd["records"]) >= 3
            assert S["parent"].post(f"{BASE}/health/{myra}", json={"date": "2026-01-10", "height_cm": 150, "weight_kg": 40}).status_code == 403
            assert S["student"].get(f"{BASE}/health/{myra}").status_code in (403, 404)
            assert S["student"].get(f"{BASE}/health/{ctx['aarav']['id']}").status_code == 200
            assert S["parent"].get(f"{BASE}/health/{myra}/export").status_code == 403
            assert S["admin"].post(f"{BASE}/health/{myra}", json={"date": "2026-01-10", "height_cm": 500, "weight_kg": 40}).status_code == 400
            r = S["admin"].post(f"{BASE}/health/{myra}", json={"date": "2026-01-10", "height_cm": 152, "weight_kg": 41, "notes": "TEST_"})
            assert r.status_code == 200 and r.json()["bmi"] == round(41 / 1.52 ** 2, 1)
            hid = r.json()["id"]
            ex = S["admin"].get(f"{BASE}/health/{myra}/export")
            assert ex.status_code == 200 and "text/csv" in ex.headers["content-type"]
            assert "height_cm" in ex.text.splitlines()[0] and "152" in ex.text
            au = S["admin"].get(f"{BASE}/logs/audit").json()
            acts = {x["action"] for x in au if x.get("entity_id") == myra or myra in str(x)}
            assert {"health.view", "health.edit", "health.export"} <= acts, acts
            # health officer
            email = f"test_ho_{int(dt.datetime.utcnow().timestamp())}@greenfield.demo"
            r = S["admin"].post(f"{BASE}/users", json={"email": email, "name": "TEST_HO", "roles": ["health_officer"], "password": "Demo@12345"})
            assert r.status_code == 200, r.text
            uid = r.json()["user_id"]
            ho = login(email, "Demo@12345")
            hd = ho.get(f"{BASE}/health/{myra}")
            assert hd.status_code == 200 and hd.json()["can_edit"] is True
            r2 = ho.post(f"{BASE}/health/{myra}", json={"date": "2026-01-11", "height_cm": 152.5, "weight_kg": 41, "notes": "TEST_"})
            assert r2.status_code == 200
            assert ho.get(f"{BASE}/students").status_code == 200
        finally:
            mdb.health_records.delete_many({"tenant_id": TID, "notes": "TEST_"})
            if uid:
                mdb.users.delete_one({"user_id": uid})


# ---------- Activities ----------
class TestActivities:
    def test_add_and_permissions(self, S, ctx):
        myra = ctx["myra"]["id"]
        try:
            b = {"kind": "External", "category": "Sports", "name": f"TEST_ACT_EXT {TS}", "level": "District", "position": "1st", "date": "2026-01-05"}
            assert S["admin"].post(f"{BASE}/students/{myra}/activities", json=b).status_code == 200
            assert S["meera.iyer"].post(f"{BASE}/students/{myra}/activities", json={**b, "kind": "Internal", "name": f"TEST_ACT_INT {TS}"}).status_code == 200
            assert S["parent"].post(f"{BASE}/students/{myra}/activities", json=b).status_code == 403
            assert S["student"].post(f"{BASE}/students/{ctx['aarav']['id']}/activities", json=b).status_code == 403
            assert S["admin"].post(f"{BASE}/students/{myra}/activities", json={**b, "kind": "Other"}).status_code == 400
            d = S["parent"].get(f"{BASE}/students/{myra}/activities").json()
            kinds = {a["name"]: a["kind"] for a in d["activities"]}
            assert kinds[f"TEST_ACT_EXT {TS}"] == "External" and kinds[f"TEST_ACT_INT {TS}"] == "Internal"
        finally:
            mdb.activities.delete_many({"tenant_id": TID, "name": {"$regex": "^TEST_"}})


# ---------- Period attendance ----------
class TestPeriodAttendance:
    def test_flow(self, S, ctx):
        sec = ctx["secs"]["10-A"]["id"]
        date = "2026-01-12"  # Monday
        anita = ctx["users"]["teacher@greenfield.demo"]["user_id"]
        slot = mdb.timetable_slots.find_one({"tenant_id": TID, "section_id": sec, "day": "Mon", "teacher_id": {"$nin": [anita, None]}})
        aslot = mdb.timetable_slots.find_one({"tenant_id": TID, "section_id": sec, "day": "Mon", "teacher_id": anita})
        try:
            g = S["admin"].get(f"{BASE}/timetable/period-attendance", params={"section_id": sec, "date": date, "period_id": slot["period_id"]})
            assert g.status_code == 200, g.text
            studs = g.json()["students"]
            assert g.json()["subject"] and len(studs) > 0
            recs = [{"student_id": s["id"], "status": "Present"} for s in studs]
            recs[0]["status"] = "Absent"
            aarav_rec = next(x for x in recs if x["student_id"] == ctx["aarav"]["id"])
            aarav_rec["status"] = "Late"
            assert S["admin"].post(f"{BASE}/timetable/period-attendance", json={"section_id": sec, "date": date, "period_id": slot["period_id"], "records": [{"student_id": studs[0]["id"], "status": "X"}]}).status_code == 400
            r = S["admin"].post(f"{BASE}/timetable/period-attendance", json={"section_id": sec, "date": date, "period_id": slot["period_id"], "records": recs})
            assert r.status_code == 200, r.text
            g2 = S["admin"].get(f"{BASE}/timetable/period-attendance", params={"section_id": sec, "date": date, "period_id": slot["period_id"]}).json()
            assert {s["id"]: s["status"] for s in g2["students"]}[ctx["aarav"]["id"]] == "Late"
            # teacher not taking that period
            assert S["teacher"].get(f"{BASE}/timetable/period-attendance", params={"section_id": sec, "date": date, "period_id": slot["period_id"]}).status_code == 403
            assert S["teacher"].post(f"{BASE}/timetable/period-attendance", json={"section_id": sec, "date": date, "period_id": slot["period_id"], "records": recs}).status_code == 403
            if aslot:
                assert S["teacher"].get(f"{BASE}/timetable/period-attendance", params={"section_id": sec, "date": date, "period_id": aslot["period_id"]}).status_code == 200
            summ = S["parent"].get(f"{BASE}/timetable/period-attendance/student/{ctx['aarav']['id']}")
            assert summ.status_code == 200
            row = summ.json()[0]
            assert row["Late"] == 1 and row["percentage"] == 100.0
            assert S["admin"].get(f"{BASE}/timetable/period-attendance", params={"section_id": sec, "date": "bad", "period_id": "p1"}).status_code == 400
        finally:
            mdb.period_attendance.delete_many({"tenant_id": TID, "date": date})


# ---------- Auto-generate ----------
class TestAutoGenerate:
    def test_fill_cleared(self, S, ctx):
        sec = ctx["secs"]["8-A"]["id"]
        orig = list(mdb.timetable_slots.find({"tenant_id": TID, "section_id": sec, "day": "Tue", "period_id": {"$in": ["p2", "p3", "p4"]}}))
        try:
            mdb.timetable_slots.delete_many({"_id": {"$in": [o["_id"] for o in orig]}})
            assert S["teacher"].post(f"{BASE}/timetable/section/{sec}/auto-generate").status_code == 403
            r = S["admin"].post(f"{BASE}/timetable/section/{sec}/auto-generate")
            assert r.status_code == 200, r.text
            assert r.json()["placed"] >= 1, r.json()
            now = list(mdb.timetable_slots.find({"tenant_id": TID, "section_id": sec, "day": "Tue", "period_id": {"$in": ["p2", "p3", "p4"]}}))
            assert len(now) == 3
            # no teacher clashes tenant-wide
            pipe = [{"$match": {"tenant_id": TID, "teacher_id": {"$ne": None}}}, {"$group": {"_id": {"t": "$teacher_id", "d": "$day", "p": "$period_id"}, "n": {"$sum": 1}}}, {"$match": {"n": {"$gt": 1}}}]
            assert list(mdb.timetable_slots.aggregate(pipe)) == []
        finally:
            mdb.timetable_slots.delete_many({"tenant_id": TID, "section_id": sec, "day": "Tue", "period_id": {"$in": ["p2", "p3", "p4"]}})
            if orig:
                mdb.timetable_slots.insert_many(orig)


# ---------- Substitution -> class notifications ----------
class TestSubstitutionClassNotify:
    def test_class_notified(self, S, ctx):
        a = S["admin"]
        date = "2026-12-02"  # Wed
        anita = ctx["users"]["teacher@greenfield.demo"]["user_id"]
        d = a.get(f"{BASE}/timetable/day", params={"date": date, "teacher_id": anita}).json()
        p = next(x for x in d["periods"] if x["free_teachers"] and not x["substitution"])
        r = a.post(f"{BASE}/timetable/substitutions", json={"date": date, "section_id": p["section_id"], "period_id": p["period_id"],
                                                            "substitute_teacher_id": p["free_teachers"][0]["user_id"], "reason": "TEST_x"})
        assert r.status_code == 200, r.text
        try:
            n = a.get(f"{BASE}/logs/notifications").json()
            cls = [x for x in n if x["event"] == "timetable.substitution.class" and date in str(x)]
            nstud = mdb.students.count_documents({"tenant_id": TID, "current.section_id": p["section_id"], "status": "Active"})
            assert len(cls) == nstud and nstud > 0
            assert all(x["channel"] == "in_app" for x in cls)
        finally:
            a.delete(f"{BASE}/timetable/substitutions/{r.json()['id']}")
            mdb.notifications.delete_many({"tenant_id": TID, "event": "timetable.substitution.class", "message": {"$regex": date}})


# ---------- Re-admission ----------
class TestReadmission:
    def test_same_id(self, S, ctx):
        a = S["admin"]
        sec = ctx["secs"]["8-A"]["id"]
        s = mdb.students.find_one({"tenant_id": TID, "current.section_id": sec, "status": "Active", "user_id": {"$exists": False}}, {"_id": 0}) or \
            mdb.students.find_one({"tenant_id": TID, "current.section_id": sec, "status": "Active"}, {"_id": 0})
        n_before = mdb.students.count_documents({"tenant_id": TID})
        lid = None
        try:
            assert a.post(f"{BASE}/admissions/readmit/{s['id']}").status_code == 400  # active
            assert a.patch(f"{BASE}/students/{s['id']}", json={"status": "Left"}).status_code == 200
            assert S["teacher"].post(f"{BASE}/admissions/readmit/{s['id']}").status_code == 403
            r = a.post(f"{BASE}/admissions/readmit/{s['id']}")
            assert r.status_code == 200, r.text
            lid = r.json()["id"]
            assert r.json()["stage"] == "Application" and r.json()["readmission_student_id"] == s["id"]
            assert a.post(f"{BASE}/admissions/readmit/{s['id']}").status_code == 409
            assert a.post(f"{BASE}/admissions/leads/{lid}/enrol", json={}).status_code == 400
            assert a.post(f"{BASE}/admissions/leads/{lid}/stage", json={"stage": "Offer", "note": "TEST"}).status_code == 200
            e = a.post(f"{BASE}/admissions/leads/{lid}/enrol", json={})
            assert e.status_code == 200, e.text
            st = e.json()
            assert st["id"] == s["id"] and st["admission_no"] == s["admission_no"] and st["status"] == "Active"
            assert len(st["enrolments"]) == len(s.get("enrolments", [])) + 1
            assert mdb.students.count_documents({"tenant_id": TID}) == n_before
            assert mdb.leads.find_one({"id": lid})["stage"] == "Enrolled"
        finally:
            mdb.students.update_one({"id": s["id"]}, {"$set": {"status": "Active", "current": s["current"], "enrolments": s.get("enrolments", [])}, "$unset": {"readmitted_on": ""}})
            if lid:
                mdb.leads.delete_one({"id": lid})


# ---------- Students CSV export ----------
class TestExport:
    def test_csv(self, S):
        a = S["admin"]
        r = a.get(f"{BASE}/export/students.csv")
        assert r.status_code == 200 and "text/csv" in r.headers["content-type"]
        hdr = r.text.splitlines()[0].lower()
        assert "medical" not in hdr and "health" not in hdr and "parent_mobile" not in hdr and "admission_no" in hdr
        assert "Peanut" not in r.text
        n_rows = len(r.text.strip().splitlines()) - 1
        assert n_rows == mdb.students.count_documents({"tenant_id": TID, "status": {"$ne": "Archived"}})
        r2 = a.get(f"{BASE}/export/students.csv?include_contacts=true")
        assert "parent_mobile" in r2.text.splitlines()[0]
        assert S["teacher"].get(f"{BASE}/export/students.csv").status_code == 403
        assert S["parent"].get(f"{BASE}/export/students.csv").status_code == 403
        au = a.get(f"{BASE}/logs/audit").json()
        assert any(x["action"] == "student.export" for x in au[:5])
