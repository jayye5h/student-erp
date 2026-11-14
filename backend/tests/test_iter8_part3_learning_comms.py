# Iteration 8: Part 3 Phase 1 - Homework, Diary, Circulars, Notifications feed, Uploads, tenant isolation.
import os
import json
import datetime
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Demo@1234"
SEC10A, SEC10B, SEC9A, SEC9B = "36ac98685a5f", "f3dbbfc1c3b0", "92492e0ae8ff", "395ecace3525"
G9, G10, G8 = "03f45c5dee84", "954c74c7c199", "adef1f1308ca"
MATH, SCI = "9950faec1f1a", "8c7366c5ef68"
MYRA, AARAV, KRISH = "stu_5d567ba0b979", "stu_abb77187c912", "stu_0523d5b8993b"
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")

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
A = lambda: login("admin@greenfield.demo")
P = lambda: login("parent@greenfield.demo")
S = lambda: login("student@greenfield.demo")
X = lambda: login("admin@apex.demo")


def no_oid(o):
    assert '"_id"' not in json.dumps(o)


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


def mk_hw(sess, sec=SEC10A, sub=MATH, due="2099-12-31", max_marks=10, title="TEST_hw"):
    r = sess.post(f"{BASE}/homework", json={"section_id": sec, "subject_id": sub, "title": title,
                                            "description": "d", "due_date": due, "max_marks": max_marks})
    if r.status_code == 200:
        CREATED["homework"].append(r.json()["id"])
    return r


# ---- Homework
class TestHomework:
    def test_teacher_create_and_scope(self):
        r = mk_hw(T())
        assert r.status_code == 200, r.text
        d = r.json(); no_oid(d)
        assert d["status"] == "Open" and d["section_id"] == SEC10A and d["max_marks"] == 10
        lst = T().get(f"{BASE}/homework").json()
        assert any(h["id"] == d["id"] for h in lst)
        assert all(h["section_id"] in (SEC10A, SEC9B) for h in lst)

    def test_teacher_blocked_other_subject_section(self):
        assert mk_hw(T(), sec=SEC10A, sub=SCI).status_code == 403
        assert mk_hw(T(), sec=SEC10B, sub=MATH).status_code == 403

    def test_teacher_cannot_list_foreign_section(self):
        assert T().get(f"{BASE}/homework", params={"section_id": SEC10B}).status_code == 403

    def test_parent_student_view(self):
        hid = mk_hw(T()).json()["id"]
        lst = P().get(f"{BASE}/homework").json()
        assert all(h["section_id"] in (SEC10A, SEC9A) for h in lst)
        hw = next(h for h in lst if h["id"] == hid)
        assert "my_submissions" in hw and [c["id"] for c in hw["children"]] == [AARAV]
        slst = S().get(f"{BASE}/homework").json()
        assert all(h["section_id"] == SEC10A for h in slst)
        assert any(h["id"] == hid for h in slst)

    def test_parent_submit_own_child_and_block_other(self):
        hid = mk_hw(T()).json()["id"]
        r = P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": AARAV, "text": "done"})
        assert r.status_code == 200, r.text
        assert r.json()["late"] is False and r.json()["status"] == "Submitted"
        assert P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": KRISH, "text": "x"}).status_code == 403
        assert P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": MYRA, "text": "x"}).status_code == 403
        assert P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": AARAV}).status_code == 400
        # parent only sees own child's submission
        subs = P().get(f"{BASE}/homework/{hid}/submissions").json()
        assert all(s["student_id"] == AARAV for s in subs)

    def test_late_submission(self):
        hid = mk_hw(T(), due="2000-01-01").json()["id"]
        r = P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": AARAV, "text": "late"})
        assert r.status_code == 200 and r.json()["late"] is True

    def test_evaluate_and_return(self):
        hid = mk_hw(T()).json()["id"]
        P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": AARAV, "text": "done"})
        subs = T().get(f"{BASE}/homework/{hid}/submissions").json()
        assert len(subs) == 1 and subs[0]["student_id"] == AARAV; no_oid(subs)
        assert T().post(f"{BASE}/homework/{hid}/evaluate", json={"student_id": AARAV, "marks": 11}).status_code == 400
        assert T().post(f"{BASE}/homework/{hid}/evaluate", json={"student_id": AARAV, "marks": -1}).status_code == 400
        r = T().post(f"{BASE}/homework/{hid}/evaluate", json={"student_id": AARAV, "marks": 8, "comments": "good"})
        assert r.status_code == 200 and r.json()["status"] == "Evaluated"
        subs = T().get(f"{BASE}/homework/{hid}/submissions").json()
        assert subs[0]["marks"] == 8
        r = T().post(f"{BASE}/homework/{hid}/evaluate", json={"student_id": AARAV, "action": "return", "comments": "redo"})
        assert r.json()["status"] == "Returned"
        assert T().post(f"{BASE}/homework/{hid}/evaluate", json={"student_id": KRISH, "marks": 1}).status_code == 404
        assert P().post(f"{BASE}/homework/{hid}/evaluate", json={"student_id": AARAV, "marks": 1}).status_code == 403

    def test_patch_close_reopen_delete(self):
        hid = mk_hw(T()).json()["id"]
        r = T().patch(f"{BASE}/homework/{hid}", json={"status": "Closed"})
        assert r.status_code == 200 and r.json()["status"] == "Closed"
        assert P().post(f"{BASE}/homework/{hid}/submit", json={"student_id": AARAV, "text": "x"}).status_code == 400
        assert T().patch(f"{BASE}/homework/{hid}", json={"status": "Bogus"}).status_code == 400
        assert T().patch(f"{BASE}/homework/{hid}", json={"status": "Open"}).json()["status"] == "Open"
        # other teacher cannot delete
        assert login("vikram.singh@greenfield.demo").delete(f"{BASE}/homework/{hid}").status_code == 403
        assert P().delete(f"{BASE}/homework/{hid}").status_code == 403
        assert T().delete(f"{BASE}/homework/{hid}").status_code == 200
        assert all(h["id"] != hid for h in T().get(f"{BASE}/homework").json())

    def test_admin_delete_any(self):
        hid = mk_hw(T()).json()["id"]
        assert A().delete(f"{BASE}/homework/{hid}").status_code == 200

    def test_notification_feed_on_assign(self):
        r = mk_hw(T(), title="TEST_notif_hw")
        assert r.status_code == 200
        feed = P().get(f"{BASE}/notifications/feed").json()
        no_oid(feed)
        assert {c["id"] for c in feed["children"]} == {MYRA, AARAV}
        assert all(n["student_id"] in (MYRA, AARAV) for n in feed["notifications"])
        assert any("TEST_notif_hw" in n["message"] for n in feed["notifications"])
        sfeed = S().get(f"{BASE}/notifications/feed").json()
        assert all(n["student_id"] == AARAV for n in sfeed["notifications"])
        assert any("TEST_notif_hw" in n["message"] for n in sfeed["notifications"])


# ---- Diary
class TestDiary:
    def test_create_and_ack(self):
        r = T().post(f"{BASE}/diary", json={"section_id": SEC10A, "date": datetime.date.today().isoformat(),
                                             "category": "Reminder", "title": "TEST_diary", "content": "c"})
        assert r.status_code == 200, r.text
        did = r.json()["id"]; CREATED["diary"].append(did); no_oid(r.json())
        d = T().get(f"{BASE}/diary").json()
        assert "entries" in d and "categories" in d and "Reminder" in d["categories"]
        fam = P().get(f"{BASE}/diary").json()["entries"]
        e = next(x for x in fam if x["id"] == did)
        assert e["my_ack"] is False and [c["id"] for c in e["children"]] == [AARAV]
        assert P().post(f"{BASE}/diary/{did}/ack", json={"student_id": MYRA}).status_code == 403
        assert P().post(f"{BASE}/diary/{did}/ack", json={"student_id": KRISH}).status_code == 403
        assert P().post(f"{BASE}/diary/{did}/ack", json={"student_id": AARAV}).status_code == 200
        P().post(f"{BASE}/diary/{did}/ack", json={"student_id": AARAV})  # idempotent
        e = next(x for x in P().get(f"{BASE}/diary").json()["entries"] if x["id"] == did)
        assert e["my_ack"] is True and e["ack_count"] == 1

    def test_invalid_category_and_foreign_section(self):
        body = {"section_id": SEC10A, "date": "2026-01-10", "category": "Bogus", "title": "TEST_x"}
        assert T().post(f"{BASE}/diary", json=body).status_code == 400
        body.update(category="Reminder", section_id=SEC10B)
        assert T().post(f"{BASE}/diary", json=body).status_code == 403
        assert P().post(f"{BASE}/diary", json=body).status_code == 403


# ---- Circulars
class TestCirculars:
    def _c(self, sess, aud, tids=None, title="TEST_circ"):
        r = sess.post(f"{BASE}/circulars", json={"title": title, "content": "body", "audience": aud, "target_ids": tids or []})
        if r.status_code == 200:
            CREATED["circulars"].append(r.json()["id"])
        return r

    def test_admin_all_audiences(self):
        for aud, tids in [("all", []), ("staff", []), ("parents", []), ("students", []), ("grade", [G10]), ("section", [SEC9A])]:
            r = self._c(A(), aud, tids, title=f"TEST_circ_{aud}")
            assert r.status_code == 200, (aud, r.text)
        assert self._c(A(), "bogus").status_code == 400
        assert self._c(A(), "grade", []).status_code == 400

    def test_teacher_restrictions(self):
        assert self._c(T(), "all").status_code == 403
        assert self._c(T(), "staff").status_code == 403
        assert self._c(T(), "section", [SEC10B]).status_code == 403
        assert self._c(T(), "section", [SEC10A], title="TEST_circ_teacher_sec").status_code == 200
        assert self._c(T(), "grade", [G10], title="TEST_circ_teacher_grade").status_code == 200
        assert self._c(P(), "parents").status_code == 403

    def test_parent_visibility_and_read(self):
        ids = {}
        for aud, tids in [("staff", []), ("parents", []), ("section", [SEC10B]), ("grade", [G8]), ("section", [SEC9A])]:
            ids[(aud, tuple(tids))] = self._c(A(), aud, tids, title=f"TEST_vis_{aud}").json()["id"]
        rows = P().get(f"{BASE}/circulars").json()
        seen = {c["id"] for c in rows}
        assert ids[("parents", ())] in seen and ids[("section", (SEC9A,))] in seen
        assert ids[("staff", ())] not in seen
        assert ids[("section", (SEC10B,))] not in seen and ids[("grade", (G8,))] not in seen
        assert all("reads" not in c for c in rows)
        cid = ids[("parents", ())]
        assert P().post(f"{BASE}/circulars/{cid}/read").status_code == 200
        assert next(c for c in P().get(f"{BASE}/circulars").json() if c["id"] == cid)["read"] is True
        assert P().post(f"{BASE}/circulars/{ids[('staff', ())]}/read").status_code == 404
        arow = next(c for c in A().get(f"{BASE}/circulars").json() if c["id"] == cid)
        assert arow["read_count"] >= 1 and "reads" in arow

    def test_read_count_hidden_from_non_admin(self):
        # requirement: read_count visible to admins only
        rows = P().get(f"{BASE}/circulars").json()
        leaked = [c for c in rows if "read_count" in c]
        assert not leaked, "read_count exposed to parent"


# ---- Uploads
class TestUploads:
    def test_upload_png_pdf_and_fetch(self):
        r = T().post(f"{BASE}/uploads", files={"file": ("TEST_a.png", PNG, "image/png")})
        assert r.status_code == 200, r.text
        d = r.json(); assert d["url"].startswith("/api/files/") and d["kind"] == "file"
        g = T().get(BASE.replace("/api", "") + d["url"])
        assert g.status_code == 200 and g.content == PNG
        r = T().post(f"{BASE}/uploads", files={"file": ("TEST_a.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")})
        assert r.status_code == 200

    def test_upload_rejections(self):
        assert T().post(f"{BASE}/uploads", files={"file": ("a.txt", b"hi", "text/plain")}).status_code == 400
        big = b"0" * 5_100_000
        assert T().post(f"{BASE}/uploads", files={"file": ("b.png", big, "image/png")}).status_code == 400
        assert requests.post(f"{BASE}/uploads", files={"file": ("a.png", PNG, "image/png")}).status_code == 401

    def test_file_auth_scoped(self):
        d = T().post(f"{BASE}/uploads", files={"file": ("TEST_s.png", PNG, "image/png")}).json()
        anon = requests.get(BASE.replace("/api", "") + d["url"])
        assert anon.status_code in (401, 403), f"File served unauthenticated: {anon.status_code}"


# ---- Tenant isolation
class TestIsolation:
    def test_apex_cannot_see_greenfield(self):
        hid = mk_hw(T(), title="TEST_iso").json()["id"]
        assert all(h["id"] != hid for h in X().get(f"{BASE}/homework").json())
        assert X().get(f"{BASE}/homework/{hid}/submissions").status_code == 404
        assert X().delete(f"{BASE}/homework/{hid}").status_code == 404
        assert all(e.get("section_id") not in (SEC10A, SEC9A) for e in X().get(f"{BASE}/diary").json()["entries"])
        assert all(not c["title"].startswith("TEST_") or c.get("tenant_id") != "t_greenfield"
                   for c in X().get(f"{BASE}/circulars").json())
        gf_ids = {c["id"] for c in A().get(f"{BASE}/circulars").json()}
        assert not gf_ids & {c["id"] for c in X().get(f"{BASE}/circulars").json()}
