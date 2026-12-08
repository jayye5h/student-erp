# Iteration 20: Question Papers module + Attendance Calendar module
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
AARAV_GRADE = "d8cced1ebe11"
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"

_sessions = {}


def login(email):
    if email in _sessions:
        return _sessions[email]
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, f"{email}: {r.status_code} {r.text}"
    _sessions[email] = s
    return s


def papers(s, **params):
    r = s.get(f"{BASE}/question-papers", params=params)
    assert r.status_code == 200, r.text
    return r.json()


# ---- listing / visibility
class TestPaperListing:
    def test_admin_sees_all_with_groups_filters(self):
        d = papers(login("admin@greenfield.demo"))
        assert d["can_manage"] is True
        assert len(d["papers"]) > 20
        assert len(d["groups"]) > 1
        assert d["filters"]["subjects"] and d["filters"]["years"] and d["filters"]["exams"]
        print("admin total", len(d["papers"]), "groups", len(d["groups"]))

    def test_teacher_filters(self):
        s = login("teacher@greenfield.demo")
        d = papers(s)
        assert d["can_manage"] is True
        g = papers(s, group_id=MYRA_GRADE)
        assert g["papers"] and all(p["group_id"] == MYRA_GRADE for p in g["papers"])
        subj = g["papers"][0]["subject"]
        f = papers(s, group_id=MYRA_GRADE, subject=subj)
        assert f["papers"] and all(p["subject"] == subj for p in f["papers"])
        yr = d["filters"]["years"][0]
        y = papers(s, year=yr)
        assert y["papers"] and all(p["year"] == yr for p in y["papers"])
        ex = d["filters"]["exams"][0]
        e = papers(s, exam=ex)
        assert e["papers"] and all(p["exam"] == ex for p in e["papers"])

    def test_parent_default_myra_20(self):
        d = papers(login("parent@greenfield.demo"))
        assert d["can_manage"] is False
        assert d["student"]["id"] == MYRA, d["student"]
        assert len(d["papers"]) == 20
        assert all(p["group_id"] == MYRA_GRADE for p in d["papers"])

    def test_parent_aarav(self):
        d = papers(login("parent@greenfield.demo"), student_id=AARAV)
        assert d["student"]["id"] == AARAV
        assert d["papers"] and all(p["group_id"] == AARAV_GRADE for p in d["papers"])
        print("aarav papers", len(d["papers"]))

    def test_parent_ignores_group_id_param(self):
        d = papers(login("parent@greenfield.demo"), group_id=AARAV_GRADE)
        assert all(p["group_id"] == MYRA_GRADE for p in d["papers"])

    def test_student_own(self):
        d = papers(login("student@greenfield.demo"))
        assert d["student"]["id"] == AARAV
        assert d["papers"] and all(p["group_id"] == AARAV_GRADE for p in d["papers"])

    def test_student_cannot_see_other_student(self):
        r = login("student@greenfield.demo").get(f"{BASE}/question-papers", params={"student_id": MYRA})
        assert r.status_code in (403, 404), r.status_code

    def test_apex_student_12(self):
        d = papers(login("student@apex.demo"))
        assert len(d["papers"]) == 12, len(d["papers"])
        assert any("JEE" in g["name"] for g in d["groups"]), d["groups"]

    def test_chitkara_admin_60(self):
        d = papers(login("admin@chitkara.demo"))
        assert len(d["papers"]) == 60, len(d["papers"])
        assert "End Semester" in d["exam_types"]

    def test_file_url_pdf(self):
        s = login("parent@greenfield.demo")
        p = papers(s)["papers"][0]
        r = s.get(os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + p["file_url"])
        assert r.status_code == 200
        assert "application/pdf" in r.headers.get("content-type", "")
        assert r.content[:4] == b"%PDF"
        anon = requests.get(os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + p["file_url"])
        assert anon.status_code in (401, 403), anon.status_code


# ---- create / solution / delete / practise
class TestPaperCrud:
    created = []

    def _upload(self, s):
        r = s.post(f"{BASE}/uploads", files={"file": ("TEST_paper.pdf", PDF, "application/pdf")})
        assert r.status_code == 200, r.text
        return r.json()

    def test_upload_rejects_large(self):
        s = login("teacher@greenfield.demo")
        r = s.post(f"{BASE}/uploads", files={"file": ("big.pdf", b"%PDF" + b"0" * 5_100_000, "application/pdf")})
        assert r.status_code == 400

    def test_family_cannot_post(self):
        for e in ("parent@greenfield.demo", "student@greenfield.demo"):
            r = login(e).post(f"{BASE}/question-papers", json={"group_id": MYRA_GRADE, "subject": "Mathematics", "year": "2025", "exam": "Annual", "file_url": "/api/files/x"})
            assert r.status_code == 403, (e, r.status_code)

    def test_validation(self):
        s = login("teacher@greenfield.demo")
        r = s.post(f"{BASE}/question-papers", json={"group_id": "nope", "subject": "Mathematics", "year": "2025", "exam": "Annual", "file_url": "/api/files/x"})
        assert r.status_code == 400
        r = s.post(f"{BASE}/question-papers", json={"group_id": MYRA_GRADE, "subject": "Mathematics", "year": "2025", "exam": "Annual", "file_url": "/api/files/doesnotexist"})
        assert r.status_code == 400
        r = s.post(f"{BASE}/question-papers", json={"group_id": MYRA_GRADE, "subject": "Mathematics", "year": "2025", "exam": "Annual", "file_url": "https://evil.com/a.pdf"})
        assert r.status_code == 400

    def test_full_flow(self):
        s = login("teacher@greenfield.demo")
        up = self._upload(s)
        r = s.post(f"{BASE}/question-papers", json={"group_id": MYRA_GRADE, "subject": "Mathematics", "year": "2026", "exam": "Unit Test",
                                                    "title": "TEST_Iter20 Maths UT", "file_url": up["url"], "file_name": up["name"]})
        assert r.status_code == 200, r.text
        pid = r.json()["id"]
        TestPaperCrud.created.append(pid)
        assert r.json()["solution_url"] == ""
        # parent sees it
        par = login("parent@greenfield.demo")
        d = papers(par)
        assert len(d["papers"]) == 21
        before = d["stats"]["practised"]
        # solution
        sol = self._upload(s)
        r = s.put(f"{BASE}/question-papers/{pid}/solution", json={"solution_url": sol["url"]})
        assert r.status_code == 200
        r = s.put(f"{BASE}/question-papers/{pid}/solution", json={"solution_url": "/api/files/bogus"})
        assert r.status_code == 400
        r = par.put(f"{BASE}/question-papers/{pid}/solution", json={"solution_url": sol["url"]})
        assert r.status_code == 403
        p = next(x for x in papers(par)["papers"] if x["id"] == pid)
        assert p["solution_url"] == sol["url"]
        # practised toggle
        r = par.post(f"{BASE}/question-papers/{pid}/practised", json={"student_id": MYRA, "done": True})
        assert r.status_code == 200 and r.json()["practised"] is True
        d = papers(par)
        assert d["stats"]["practised"] == before + 1
        assert next(x for x in d["papers"] if x["id"] == pid)["practised"] is True
        r = par.post(f"{BASE}/question-papers/{pid}/practised", json={"student_id": MYRA, "done": False})
        assert r.status_code == 200
        assert papers(par)["stats"]["practised"] == before
        # other grade -> 403
        r = par.post(f"{BASE}/question-papers/{pid}/practised", json={"student_id": AARAV, "done": True})
        assert r.status_code == 403
        r = login("student@greenfield.demo").post(f"{BASE}/question-papers/{pid}/practised", json={"done": True})
        assert r.status_code == 403
        # parent cannot delete
        assert par.delete(f"{BASE}/question-papers/{pid}").status_code == 403
        # delete
        assert s.delete(f"{BASE}/question-papers/{pid}").status_code == 200
        assert pid not in [x["id"] for x in papers(s)["papers"]]
        assert len(papers(par)["papers"]) == 20
        assert s.delete(f"{BASE}/question-papers/{pid}").status_code == 404
        TestPaperCrud.created.remove(pid)

    def test_staff_practised(self):
        r = login("teacher@greenfield.demo").post(f"{BASE}/question-papers/whatever/practised", json={"done": True})
        print("staff practised", r.status_code, r.text[:120])
        assert r.status_code in (403, 404)

    @classmethod
    def teardown_class(cls):
        s = login("teacher@greenfield.demo")
        for pid in cls.created:
            s.delete(f"{BASE}/question-papers/{pid}")


# ---- attendance calendar
class TestAttCalendar:
    def test_parent_month(self):
        s = login("parent@greenfield.demo")
        r = s.get(f"{BASE}/attendance-calendar/{MYRA}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["student"]["id"] == MYRA
        assert d["months"] and all("pct" in m for m in d["months"])
        assert isinstance(d["overall_pct"], (int, float))
        m = d["months"][-2]["month"] if len(d["months"]) > 1 else d["months"][0]["month"]
        d2 = s.get(f"{BASE}/attendance-calendar/{MYRA}", params={"month": m}).json()
        assert d2["month"] == m and d2["days"] and all(x["date"].startswith(m) for x in d2["days"])
        print("months", [(x["month"], x["pct"]) for x in d["months"]], "overall", d["overall_pct"])

    def test_bad_month(self):
        s = login("parent@greenfield.demo")
        for bad in ("2026-13", "abc", "2026-1x"):
            r = s.get(f"{BASE}/attendance-calendar/{MYRA}", params={"month": bad})
            assert r.status_code == 400, (bad, r.status_code)

    def test_other_family_404(self):
        s = login("parent@greenfield.demo")
        apex = login("student@apex.demo").get(f"{BASE}/question-papers").json()["student"]["id"]
        r = s.get(f"{BASE}/attendance-calendar/{apex}")
        assert r.status_code == 404
        r = login("student@greenfield.demo").get(f"{BASE}/attendance-calendar/{MYRA}")
        assert r.status_code in (403, 404)

    def test_staff_any_student(self):
        r = login("admin@greenfield.demo").get(f"{BASE}/attendance-calendar/{AARAV}")
        assert r.status_code == 200 and r.json()["months"]

    def test_coaching_student(self):
        s = login("student@apex.demo")
        sid = s.get(f"{BASE}/question-papers").json()["student"]["id"]
        d = s.get(f"{BASE}/attendance-calendar/{sid}").json()
        assert d["months"] and d["overall_pct"] is not None
        print("apex", d["student"], d["months"][-3:])

    def test_college_student(self):
        s = login("student@chitkara.demo")
        sid = s.get(f"{BASE}/question-papers").json()["student"]["id"]
        d = s.get(f"{BASE}/attendance-calendar/{sid}").json()
        assert d["months"] and d["overall_pct"] is not None
