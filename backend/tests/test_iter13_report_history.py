# Iteration 13 - Year-on-year Report Card history (GET /api/students/{sid}/report-history): shape, demo data, RBAC, tenant isolation
import os
import re
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
PW = "Demo@1234"
CUR = "2026-27"
PAST = ["2025-26", "2024-25", "2023-24", "2022-23", "2021-22"]
_s = {}


def login(email):
    if email in _s:
        return _s[email]
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, f"login {email} failed {r.status_code} {r.text}"
    _s[email] = s
    return s


def kids(email):
    r = login(email).get(f"{API}/dashboard/family")
    assert r.status_code == 200, r.text
    return {c["name"].split()[0]: c for c in r.json()["children"]}


def hist(email, sid):
    return login(email).get(f"{API}/students/{sid}/report-history")


# ---------- shape ----------
@pytest.mark.parametrize("child", ["Myra", "Aarav"])
def test_greenfield_history_shape(child):
    sid = kids("parent@greenfield.demo")[child]["id"]
    r = hist("parent@greenfield.demo", sid)
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) >= {"student", "years", "trend", "can_manage"}
    assert d["can_manage"] is False
    yrs = [y["academic_year"] for y in d["years"]]
    assert yrs == [CUR] + PAST, yrs
    assert [t["year"] for t in d["trend"]] == list(reversed(yrs))
    cur = d["years"][0]
    assert cur["in_progress"] is True and cur["status"] == "In progress"
    assert cur["exams_included"], "no locked exams in progress card"
    assert d["trend"][-1]["in_progress"] is True
    # classes count down
    nums = [int(re.search(r"\d+", y["grade"]).group()) for y in d["years"]]
    assert nums == sorted(nums, reverse=True) and len(set(nums)) == 6, nums
    for y in d["years"]:
        assert y["subjects"], y["academic_year"]
        for sub in y["subjects"]:
            assert "exams" in sub and isinstance(sub["exams"], list) and sub["exams"]
            assert {"exam", "max", "marks"} <= set(sub["exams"][0])
            assert "percentage" in sub and "grade" in sub
        ov = y["overall"]
        assert {"percentage", "grade", "cgpa", "result"} <= set(ov)
        assert ov["percentage"] is not None
        assert y["rank"] and y["class_size"] and 1 <= y["rank"] <= y["class_size"]
        assert 5 <= y["class_size"] <= 60
        a = y["attendance"]
        assert a and a.get("percentage") is not None and a.get("counts") and a.get("total"), (y["academic_year"], a)
        assert y.get("teacher_remark")
        assert y["institution"] and y["institution"].get("name")
        if not y.get("in_progress"):
            assert y["status"] == "Published"


def test_in_progress_exams_are_locked_only():
    # seeded: current year Unit Test 1 = Locked, Mid-Term = Open
    sid = kids("parent@greenfield.demo")["Myra"]["id"]
    cur = hist("parent@greenfield.demo", sid).json()["years"][0]
    assert "Unit Test 1" in cur["exams_included"]
    assert "Mid-Term" not in cur["exams_included"]
    assert all(len(sub["exams"]) == len(cur["exams_included"]) for sub in cur["subjects"])


@pytest.mark.parametrize("child", ["Simran", "Arjun"])
def test_chitkara_external_and_ugc(child):
    sid = kids("parent@chitkara.demo")[child]["id"]
    r = hist("parent@chitkara.demo", sid)
    assert r.status_code == 200, r.text
    years = r.json()["years"]
    assert len(years) >= 5, [y["academic_year"] for y in years]
    ext = [y for y in years if y.get("external")]
    own = [y for y in years if not y.get("external")]
    assert ext, "no previous-school records"
    for y in ext:
        assert y.get("school") and y["institution"]["name"] == y["school"]
        assert "Chitkara" not in y["school"]
    for y in own:
        assert y["format"] == "UGC" or y.get("board") == "UGC", y.get("format")
        for sub in y["subjects"]:
            if sub["percentage"] is not None:
                assert sub["grade"] in {"O", "A+", "A", "B+", "B", "C", "P", "F"}, sub["grade"]
    assert any(y.get("in_progress") for y in years)


def test_student_self_view():
    sid = kids("parent@greenfield.demo")["Aarav"]["id"]
    r = hist("student@greenfield.demo", sid)
    assert r.status_code == 200, r.text
    assert len(r.json()["years"]) == 6


# ---------- staff ----------
@pytest.mark.parametrize("email", ["admin@greenfield.demo", "principal@greenfield.demo"])
def test_staff_can_manage(email):
    sid = kids("parent@greenfield.demo")["Myra"]["id"]
    r = hist(email, sid)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["can_manage"] is True
    yrs = [y["academic_year"] for y in d["years"]]
    assert len(yrs) == len(set(yrs)), f"duplicate years for staff {yrs}"
    assert yrs[0] == CUR


# ---------- access control ----------
def test_parent_cannot_fetch_non_child():
    sid_other = kids("parent@chitkara.demo")["Simran"]["id"]
    assert hist("parent@greenfield.demo", sid_other).status_code == 404
    st = login("admin@greenfield.demo").get(f"{API}/students").json()
    items = st if isinstance(st, list) else st.get("items", st.get("students", []))
    mine = {c["id"] for c in kids("parent@greenfield.demo").values()}
    other = next(x["id"] for x in items if x["id"] not in mine)
    assert hist("parent@greenfield.demo", other).status_code == 404
    assert hist("student@greenfield.demo", other).status_code == 404


def test_cross_tenant_admin_404():
    sid = kids("parent@chitkara.demo")["Simran"]["id"]
    assert hist("admin@greenfield.demo", sid).status_code == 404


def test_teacher_section_scope():
    st = login("admin@greenfield.demo").get(f"{API}/students", params={"limit": 2000}).json()
    items = st if isinstance(st, list) else st.get("items", st.get("students", []))
    t = login("teacher@greenfield.demo").get(f"{API}/students", params={"limit": 2000}).json()
    titems = t if isinstance(t, list) else t.get("items", t.get("students", []))
    tids = {x["id"] for x in titems}
    assert tids, "teacher sees no students"
    inside = next(iter(tids))
    outside = next((x["id"] for x in items if x["id"] not in tids), None)
    assert hist("teacher@greenfield.demo", inside).status_code == 200
    if outside:
        assert hist("teacher@greenfield.demo", outside).status_code == 404


def test_unauthenticated_401():
    sid = kids("parent@greenfield.demo")["Myra"]["id"]
    assert requests.get(f"{API}/students/{sid}/report-history").status_code in (401, 403)


def test_apex_parent_no_crash():
    r = login("parent@apex.demo").get(f"{API}/dashboard/family")
    assert r.status_code == 200
    for c in r.json()["children"]:
        h = hist("parent@apex.demo", c["id"])
        assert h.status_code in (200, 403, 404), h.text
