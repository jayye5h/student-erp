# Iteration 9: re-test of Part 3 Phase 1 fixes (file auth, read_count, author_id delete, marks/date validation, feed, seeded data).
import os
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Demo@1234"
SEC10A, SEC10B, SEC9A, SEC9B = "36ac98685a5f", "f3dbbfc1c3b0", "92492e0ae8ff", "395ecace3525"
MATH, SCI = "9950faec1f1a", "8c7366c5ef68"
MYRA, AARAV, KRISH = "stu_5d567ba0b979", "stu_abb77187c912", "stu_0523d5b8993b"
LOGO_FILE = "85d50a59b516"
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"

_s = {}
CREATED = {"homework": [], "diary": [], "circulars": []}


def login(email):
    if email not in _s:
        s = requests.Session()
        r = s.post(f"{BASE}/auth/login", json={"email": email, "password": PW})
        assert r.status_code == 200, r.text
        _s[email] = s
    return _s[email]


T = lambda: login("teacher@greenfield.demo")
T2 = lambda: login("vikram.singh@greenfield.demo")
A = lambda: login("admin@greenfield.demo")
P = lambda: login("parent@greenfield.demo")
S = lambda: login("student@greenfield.demo")
C = lambda: login("campus@greenfield.demo")
X = lambda: login("admin@apex.demo")


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    a = A()
    for hid in CREATED["homework"]:
        a.delete(f"{BASE}/homework/{hid}")
    for did in CREATED["diary"]:
        a.delete(f"{BASE}/diary/{did}")
    for cid in CREATED["circulars"]:
        a.delete(f"{BASE}/circulars/{cid}")


def mk_hw(sess, sec=SEC10A, sub=MATH, due="2099-12-31", max_marks=None, title="TEST_iter9_hw"):
    r = sess.post(f"{BASE}/homework", json={"section_id": sec, "subject_id": sub, "title": title,
                                            "description": "d", "due_date": due, "max_marks": max_marks})
    if r.status_code == 200:
        CREATED["homework"].append(r.json()["id"])
    return r


# ---- File auth scoping
class TestFiles:
    def test_upload_and_scoped_fetch(self):
        r = T().post(f"{BASE}/uploads", files={"file": ("TEST_iter9.pdf", PDF, "application/pdf")})
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert url.startswith("/api/files/")
        full = BASE[:-4] + url
        ok = T().get(full)
        assert ok.status_code == 200 and ok.content.startswith(b"%PDF")
        assert P().get(full).status_code == 200  # same tenant
        assert requests.get(full).status_code == 401
        assert X().get(full).status_code == 403

    def test_logo_public(self):
        # Apex (isolation tenant) has no logo; upload one, fetch publicly, then revert tenant.logo to ""
        x = X()
        r = x.post(f"{BASE}/branding/logo", files={"file": ("TEST_logo.png", PNG, "image/png")})
        assert r.status_code == 200, r.text
        try:
            url = r.json()["logo"]
            pub = requests.get(BASE[:-4] + url)
            assert pub.status_code == 200 and pub.content.startswith(b"\x89PNG")
            assert requests.get(f"{BASE}/files/{LOGO_FILE}").status_code == 404  # soft-deleted old logo
        finally:
            x.put(f"{BASE}/config/tenant", json={"logo": ""})

    def test_missing_file_404(self):
        assert T().get(f"{BASE}/files/doesnotexist").status_code == 404


# ---- Circulars
class TestCirculars:
    def test_read_count_admin_only(self):
        for sess, admin in ((A(), True), (P(), False), (S(), False), (T(), False)):
            rows = sess.get(f"{BASE}/circulars").json()
            assert isinstance(rows, list) and rows
            for c in rows:
                assert "reads" not in c
                assert ("read_count" in c) == admin, c.get("title")

    def test_campus_admin_sees_all(self):
        a = A().get(f"{BASE}/circulars").json()
        c = C().get(f"{BASE}/circulars").json()
        assert {x["id"] for x in a} == {x["id"] for x in c}

    def test_author_teacher_can_delete_other_teacher_cannot(self):
        r = T().post(f"{BASE}/circulars", json={"title": "TEST_iter9 circ", "content": "x", "audience": "section", "target_ids": [SEC10A]})
        assert r.status_code == 200, r.text
        d = r.json(); cid = d["id"]; CREATED["circulars"].append(cid)
        assert d["author_id"] and "read_count" not in d and "reads" not in d
        assert T2().delete(f"{BASE}/circulars/{cid}").status_code == 403
        assert T().delete(f"{BASE}/circulars/{cid}").status_code == 200
        assert not any(c["id"] == cid for c in A().get(f"{BASE}/circulars").json())

    def test_parent_mark_read(self):
        rows = P().get(f"{BASE}/circulars").json()
        cid = rows[0]["id"]
        assert P().post(f"{BASE}/circulars/{cid}/read").status_code == 200
        assert next(c for c in P().get(f"{BASE}/circulars").json() if c["id"] == cid)["read"] is True


# ---- Homework
class TestHomework:
    def test_bad_due_date(self):
        for bad in ("31-12-2099", "2099/12/31", "tomorrow", "2099-13-45"):
            assert mk_hw(T(), due=bad).status_code == 400, bad

    def test_teacher_scope_403(self):
        assert mk_hw(T(), sec=SEC10A, sub=SCI).status_code == 403
        assert mk_hw(T(), sec=SEC10B, sub=MATH).status_code == 403

    def test_negative_marks_null_max_and_event(self):
        r = mk_hw(T(), max_marks=None)
        assert r.status_code == 200, r.text
        hid = r.json()["id"]
        sub = P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": AARAV, "text": "TEST_ans"})
        assert sub.status_code == 200, sub.text
        assert P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": KRISH, "text": "x"}).status_code == 403
        assert P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": MYRA, "text": "x"}).status_code == 403
        assert T().post(f"{BASE}/homework/{hid}/evaluate", json={"student_id": AARAV, "marks": -1}).status_code == 400
        ev = T().post(f"{BASE}/homework/{hid}/evaluate", json={"student_id": AARAV, "marks": 7, "comments": "ok"})
        assert ev.status_code == 200 and ev.json()["status"] == "Evaluated"
        feed = P().get(f"{BASE}/notifications/feed", params={"category": "homework.evaluated"}).json()
        assert feed["notifications"] and all(n["event"].startswith("homework.evaluated") for n in feed["notifications"])

    def test_seeded_homework_and_submissions(self):
        rows = A().get(f"{BASE}/homework").json()
        seeded = [h for h in rows if not h["title"].startswith("TEST_")]
        assert len(seeded) >= 20
        withsubs = [h for h in seeded if h["submission_count"] > 0]
        assert withsubs
        subs = A().get(f"{BASE}/homework/{withsubs[0]['id']}/submissions").json()
        assert subs and all("status" in s for s in subs)

    def test_parent_family_fields(self):
        rows = P().get(f"{BASE}/homework").json()
        assert rows and all("children" in h and "my_submissions" in h for h in rows)
        assert {h["section_id"] for h in rows} <= {SEC10A, SEC9A}


# ---- Diary
class TestDiary:
    def test_bad_date(self):
        for bad in ("12/01/2026", "2026-02-30", ""):
            r = T().post(f"{BASE}/diary", json={"section_id": SEC10A, "date": bad, "category": "Reminder", "title": "TEST_iter9"})
            if r.status_code == 200:
                CREATED["diary"].append(r.json()["id"])
            assert r.status_code == 400, bad

    def test_seeded_diary_parent(self):
        d = P().get(f"{BASE}/diary").json()
        assert d["entries"] and all("my_ack" in e for e in d["entries"])
        assert len(A().get(f"{BASE}/diary").json()["entries"]) >= 15


# ---- Feed
class TestFeed:
    def test_feed_populated_and_regex_escaped(self):
        f = P().get(f"{BASE}/notifications/feed").json()
        assert len(f["notifications"]) > 0 and len(f["children"]) == 2
        r = P().get(f"{BASE}/notifications/feed", params={"category": "(.*"})
        assert r.status_code == 200 and r.json()["notifications"] == []
        r2 = P().get(f"{BASE}/notifications/feed", params={"category": ".*"})
        assert r2.status_code == 200 and r2.json()["notifications"] == []
