# Iteration 12 - Health Records module, demo data completeness (Greenfield/Chitkara/Apex), RBAC & tenant isolation
import os
from datetime import date, timedelta
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
PW = "Demo@1234"
TODAY = date.today().isoformat()

_sessions = {}


def login(email):
    if email in _sessions:
        return _sessions[email]
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, f"login {email} failed {r.status_code} {r.text}"
    _sessions[email] = s
    return s


def _myra():
    return [c for c in kids("parent@greenfield.demo") if c["name"].startswith("Myra")][0]["id"]


def kids(email):
    r = login(email).get(f"{API}/dashboard/family")
    assert r.status_code == 200, r.text
    return r.json()["children"]


# ---------- Health: staff overview ----------
@pytest.mark.parametrize("email", ["admin@greenfield.demo", "principal@greenfield.demo", "nurse@greenfield.demo",
                                   "admin@chitkara.demo", "health@chitkara.demo"])
def test_health_overview_stats(email):
    r = login(email).get(f"{API}/health-room/overview")
    assert r.status_code == 200, r.text
    st = r.json()["stats"]
    for k in ("visits_today", "visits_week", "sent_home_week", "severe_allergies", "vaccines_due", "medicines_week"):
        assert st[k] > 0, f"{email} stat {k}=0 ({st})"
    d = r.json()
    assert d["visits"] and d["allergies"] and d["vaccinations_due"] and d["medicines"]
    assert all(v["student_name"] != "—" for v in d["visits"][:5])


# ---------- Health: staff writes ----------
def test_staff_visit_and_parent_notifications():
    MYRA = _myra()
    nurse = login("nurse@greenfield.demo")
    r = nurse.post(f"{API}/health/{MYRA}/visits", json={"date": TODAY, "time_in": "10:15", "complaint": "TEST_headache",
                                                         "temperature_f": 99.1, "outcome": "Rested & returned"})
    assert r.status_code == 200, r.text
    vid = r.json()["id"]
    prof = nurse.get(f"{API}/health/{MYRA}/profile").json()
    assert any(v["id"] == vid for v in prof["visits"])
    import time; time.sleep(2)
    logs = login("admin@greenfield.demo").get(f"{API}/logs/notifications").json()
    mine = [n for n in logs if n.get("event") == "health.visit" and n.get("student_id") == MYRA and "TEST_headache" in (n.get("message") or "")]
    chans = {n["channel"]: n.get("status") for n in mine}
    print("visit notifications:", chans)
    assert "in_app" in chans and "sms" in chans and "email" in chans
    assert chans["email"] == "Skipped"


def test_visit_validation():
    MYRA = _myra()
    nurse = login("nurse@greenfield.demo")
    assert nurse.post(f"{API}/health/{MYRA}/visits", json={"date": TODAY, "time_in": "10:15", "complaint": "TEST_x", "temperature_f": 150}).status_code == 400
    assert nurse.post(f"{API}/health/{MYRA}/visits", json={"date": "bad", "time_in": "10:15", "complaint": "TEST_x"}).status_code == 400


def test_checkup_adds_growth_bmi():
    MYRA = _myra()
    nurse = login("nurse@greenfield.demo")
    before = len(nurse.get(f"{API}/health/{MYRA}/profile").json()["growth"])
    r = nurse.post(f"{API}/health/{MYRA}/checkups", json={"date": TODAY, "type": "General", "height_cm": 140, "weight_kg": 35, "findings": "TEST_ok"})
    assert r.status_code == 200, r.text
    assert r.json()["bmi"] == round(35 / 1.4 ** 2, 1)
    after = nurse.get(f"{API}/health/{MYRA}/profile").json()["growth"]
    assert len(after) == before + 1
    assert nurse.post(f"{API}/health/{MYRA}/checkups", json={"date": TODAY, "height_cm": 140}).status_code == 400


def test_vaccine_rules_and_mark_given():
    MYRA = _myra()
    nurse = login("nurse@greenfield.demo")
    assert nurse.post(f"{API}/health/{MYRA}/vaccinations", json={"vaccine": "TEST_Vax", "status": "Given"}).status_code == 400
    assert nurse.post(f"{API}/health/{MYRA}/vaccinations", json={"vaccine": "TEST_Vax", "status": "Due"}).status_code == 400
    r = nurse.post(f"{API}/health/{MYRA}/vaccinations", json={"vaccine": "TEST_Vax", "status": "Due", "due_date": (date.today() + timedelta(days=10)).isoformat()})
    assert r.status_code == 200
    vid = r.json()["id"]
    assert nurse.post(f"{API}/health/{MYRA}/vaccinations/{vid}/given").status_code == 200
    v = [x for x in nurse.get(f"{API}/health/{MYRA}/profile").json()["vaccinations"] if x["id"] == vid][0]
    assert v["status"] == "Given" and v["date_given"]


def test_medicine_consent():
    MYRA = _myra()
    nurse = login("nurse@greenfield.demo")
    r = nurse.post(f"{API}/health/{MYRA}/medicines", json={"date": TODAY, "time": "11:00", "medicine": "TEST_Paracetamol", "dose": "250mg", "parent_consent": "No consent"})
    assert r.status_code == 400
    r = nurse.post(f"{API}/health/{MYRA}/medicines", json={"date": TODAY, "time": "11:00", "medicine": "TEST_Paracetamol", "dose": "250mg"})
    assert r.status_code == 200


def test_allergy_flow_parent_and_staff():
    MYRA = _myra()
    nurse, parent = login("nurse@greenfield.demo"), login("parent@greenfield.demo")
    # staff -> verified
    r = nurse.post(f"{API}/health/{MYRA}/allergies", json={"allergen": "TEST_Staff", "severity": "Mild"})
    assert r.status_code == 200 and r.json()["status"] == "Verified"
    staff_aid = r.json()["id"]
    # parent -> unverified
    r = parent.post(f"{API}/health/{MYRA}/allergies", json={"allergen": "TEST_ParentA", "severity": "Moderate"})
    assert r.status_code == 200 and r.json()["status"] == "Unverified"
    p_aid = r.json()["id"]
    r = parent.post(f"{API}/health/{MYRA}/allergies", json={"allergen": "TEST_ParentB", "severity": "Mild"})
    p_aid2 = r.json()["id"]
    prof = parent.get(f"{API}/health/{MYRA}/profile").json()
    assert prof["can_edit"] is False and prof["can_report"] is True and "medical" not in prof
    # parent cannot delete verified
    assert parent.delete(f"{API}/health/{MYRA}/allergies/{staff_aid}").status_code == 403
    # parent can delete own unverified
    assert parent.delete(f"{API}/health/{MYRA}/allergies/{p_aid2}").status_code == 200
    # parent cannot verify
    assert parent.post(f"{API}/health/{MYRA}/allergies/{p_aid}/verify").status_code == 403
    # nurse verifies
    assert nurse.post(f"{API}/health/{MYRA}/allergies/{p_aid}/verify").status_code == 200
    a = [x for x in nurse.get(f"{API}/health/{MYRA}/profile").json()["allergies"] if x["id"] == p_aid][0]
    assert a["status"] == "Verified"
    assert parent.delete(f"{API}/health/{MYRA}/allergies/{p_aid}").status_code == 403
    # cleanup (by id)
    for aid in (staff_aid, p_aid):
        assert nurse.delete(f"{API}/health/{MYRA}/allergies/{aid}").status_code == 200


# ---------- Health: RBAC & isolation ----------
def test_parent_cannot_write_staff_records():
    MYRA = _myra()
    parent = login("parent@greenfield.demo")
    assert parent.post(f"{API}/health/{MYRA}/visits", json={"date": TODAY, "time_in": "10:00", "complaint": "TEST_x"}).status_code == 403
    assert parent.post(f"{API}/health/{MYRA}/checkups", json={"date": TODAY}).status_code == 403
    assert parent.get(f"{API}/health-room/overview").status_code == 403


def test_teacher_no_health_access():
    MYRA = _myra()
    t = login("teacher@greenfield.demo")
    d = t.get(f"{API}/students").json()
    sid = (d if isinstance(d, list) else d.get("items") or d.get("students"))[0]["id"]
    assert t.get(f"{API}/health/{sid}/profile").status_code == 403
    assert t.get(f"{API}/health/{MYRA}/profile").status_code in (403, 404)


def test_student_view_own_health():
    MYRA = _myra()
    r = login("student@greenfield.demo").get(f"{API}/dashboard/family")
    sid = r.json()["children"][0]["id"]
    prof = login("student@greenfield.demo").get(f"{API}/health/{sid}/profile")
    assert prof.status_code == 200
    assert login("student@greenfield.demo").get(f"{API}/health/{MYRA}/profile").status_code in (403, 404)


def test_tenant_isolation():
    cid = kids("parent@chitkara.demo")[0]["id"]
    assert login("admin@greenfield.demo").get(f"{API}/health/{cid}/profile").status_code == 404
    assert login("parent@greenfield.demo").get(f"{API}/health/{cid}/profile").status_code == 404


# ---------- Demo data completeness ----------
@pytest.mark.parametrize("email", ["parent@greenfield.demo", "parent@chitkara.demo"])
def test_family_dashboard_populated(email):
    ch = kids(email)
    assert len(ch) == 2
    for c in ch:
        assert c["today_periods"] or c["day"] in ("sun", "sat"), f"{c['name']} no timetable"
        assert c["recent"] and c["months"], f"{c['name']} no attendance"
        assert c["subject_performance"] and c["report_cards"], f"{c['name']} no report cards"
        assert c["exams"], f"{c['name']} no exams"
        st = {l["status"] for l in c["leaves"]}
        assert {"Pending", "Approved", "Rejected"} <= st, f"{c['name']} leaves {st}"
        prof = login(email).get(f"{API}/health/{c['id']}/profile").json()
        assert prof["visits"] and prof["checkups"] and prof["medicines"] and prof["vaccinations"] and prof["growth"], f"{c['name']} health sparse"


@pytest.mark.parametrize("email", ["parent@greenfield.demo", "parent@chitkara.demo", "student@greenfield.demo", "student@chitkara.demo"])
@pytest.mark.parametrize("path", ["homework", "diary", "circulars", "online-classes", "principal-messages", "achievements",
                                  "datesheets", "syllabus", "library/loans", "library/requests", "helpdesk/tickets", "forms/requests",
                                  "birthdays/class", "notifications/feed"])
def test_family_module_lists(email, path):
    r = login(email).get(f"{API}/{path}")
    assert r.status_code == 200, f"{path} {r.status_code} {r.text[:200]}"
    d = r.json()
    n = len(d) if isinstance(d, list) else sum(len(v) for v in d.values() if isinstance(v, list)) if isinstance(d, dict) else 0
    assert n > 0, f"{email} {path} empty: {str(d)[:200]}"


def test_chitkara_ugc_grades():
    cards = login("admin@chitkara.demo").get(f"{API}/report-cards").json()
    grades = {s["grade"] for c in cards for s in c.get("subjects", [])}
    print("Chitkara grades", grades)
    assert grades and grades <= {"O", "A+", "A", "B+", "B", "C", "P", "F", "Ab", "AB", "-", ""}


@pytest.mark.parametrize("email", ["admin@greenfield.demo", "admin@chitkara.demo"])
def test_admin_dashboard_populated(email):
    s = login(email)
    d = s.get(f"{API}/dashboard/admin")
    assert d.status_code == 200
    sa = s.get(f"{API}/staff/attendance", params={"date": TODAY})
    assert sa.status_code == 200 and sa.json()["staff"]
    assert len(s.get(f"{API}/staff/leaves").json()) > 0
    assert len(s.get(f"{API}/syllabus").json()) > 0
    assert len(s.get(f"{API}/attendance/alerts").json() or []) > 0


# ---------- Apex coaching ----------
@pytest.mark.parametrize("email", ["admin@apex.demo", "parent@apex.demo", "student@apex.demo"])
def test_apex_pages(email):
    s = login(email)
    for path in ("circulars", "helpdesk/tickets", "forms/requests", "achievements", "principal-messages", "online-classes", "dashboard/family" if "admin" not in email else "dashboard/admin"):
        r = s.get(f"{API}/{path}")
        assert r.status_code == 200, f"{email} {path} {r.status_code} {r.text[:200]}"


def test_apex_courses_batches():
    s = login("admin@apex.demo")
    c, b = s.get(f"{API}/coaching/courses").json(), s.get(f"{API}/coaching/batches").json()
    assert len(c) == 3 and len(b) == 3
    bid = b[0]["id"]
    assert s.get(f"{API}/coaching/batches/{bid}/attendance").status_code == 200


@pytest.mark.parametrize("email", ["parent@greenfield.demo", "parent@chitkara.demo"])
def test_certificates_per_child(email):
    s = login(email)
    total = 0
    for c in kids(email):
        r = s.get(f"{API}/certificates", params={"student_id": c["id"]})
        assert r.status_code == 200, r.text
        total += len(r.json())
    assert total > 0
