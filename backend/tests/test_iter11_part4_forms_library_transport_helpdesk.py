# Iteration 11 - Part 4: sessions, change-password, forms, library, transport, helpdesk, profile, isolation
import os
import uuid
from datetime import date, timedelta
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
PW = "Demo@1234"
MYRA = "stu_5d567ba0b979"
AARAV = "stu_abb77187c912"


def login(email, pw=PW, ua=None):
    s = requests.Session()
    if ua:
        s.headers["User-Agent"] = ua
    r = s.post(f"{API}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, f"login {email} failed {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="module")
def admin():
    return login("admin@greenfield.demo")


@pytest.fixture(scope="module")
def parent():
    return login("parent@greenfield.demo")


@pytest.fixture(scope="module")
def teacher():
    return login("teacher@greenfield.demo")


@pytest.fixture(scope="module")
def apex():
    return login("admin@apex.demo")


@pytest.fixture(scope="module")
def non_child(admin):
    rows = admin.get(f"{API}/students").json()
    for s in rows:
        if s["id"] not in (MYRA, AARAV):
            return s["id"]
    pytest.skip("no non-child student")


# ---------- Sessions ----------
class TestSessions:
    def test_list_sessions_one_current(self):
        s = login("principal@greenfield.demo", ua="Mozilla/5.0 (Windows NT 10.0) Chrome/120")
        rows = s.get(f"{API}/auth/sessions").json()
        assert isinstance(rows, list) and len(rows) >= 1
        assert sum(1 for x in rows if x["current"]) == 1
        cur = [x for x in rows if x["current"]][0]
        assert cur["device"] == "Chrome on Windows"
        assert "ua" in cur and "ip" in cur

    def test_revoke_other_session_then_401_and_no_refresh(self):
        a = login("principal@greenfield.demo")
        b = login("principal@greenfield.demo")
        bsid = [x for x in b.get(f"{API}/auth/sessions").json() if x["current"]][0]["id"]
        r = a.post(f"{API}/auth/sessions/{bsid}/revoke")
        assert r.status_code == 200
        assert b.get(f"{API}/auth/me").status_code == 401
        assert b.post(f"{API}/auth/refresh").status_code == 401
        assert a.get(f"{API}/auth/me").status_code == 200
        # revoke unknown -> 404
        assert a.post(f"{API}/auth/sessions/sess_nope/revoke").status_code == 404

    def test_revoke_others(self):
        a = login("principal@greenfield.demo")
        b = login("principal@greenfield.demo")
        r = a.post(f"{API}/auth/sessions/revoke-others")
        assert r.status_code == 200
        rows = a.get(f"{API}/auth/sessions").json()
        assert len(rows) == 1 and rows[0]["current"] is True
        assert b.get(f"{API}/auth/me").status_code == 401
        assert a.get(f"{API}/auth/me").status_code == 200

    def test_cannot_revoke_other_users_session(self, teacher):
        a = login("principal@greenfield.demo")
        sid = [x for x in a.get(f"{API}/auth/sessions").json() if x["current"]][0]["id"]
        assert teacher.post(f"{API}/auth/sessions/{sid}/revoke").status_code == 404
        assert a.get(f"{API}/auth/me").status_code == 200

    def test_httponly_cookies(self):
        r = requests.post(f"{API}/auth/login", json={"email": "principal@greenfield.demo", "password": PW})
        sc = r.headers.get("set-cookie", "")
        assert "access_token" in sc and "HttpOnly" in sc


# ---------- Change password ----------
class TestChangePassword:
    def test_change_password_flow_and_restore(self):
        a = login("principal@greenfield.demo")
        b = login("principal@greenfield.demo")
        r = a.post(f"{API}/auth/change-password", json={"current": "wrongpass", "new": "NewPass@123"})
        assert r.status_code == 400
        r = a.post(f"{API}/auth/change-password", json={"current": PW, "new": "abc"})
        assert r.status_code == 400
        new = "TestPw@9876"
        try:
            r = a.post(f"{API}/auth/change-password", json={"current": PW, "new": new})
            assert r.status_code == 200
            assert b.get(f"{API}/auth/me").status_code == 401
            assert a.get(f"{API}/auth/me").status_code == 200
            assert requests.post(f"{API}/auth/login", json={"email": "principal@greenfield.demo", "password": new}).status_code == 200
        finally:
            r = a.post(f"{API}/auth/change-password", json={"current": new, "new": PW})
            assert r.status_code == 200
        login("principal@greenfield.demo")

    def test_bruteforce_lockout(self):
        email = f"test_{uuid.uuid4().hex[:6]}@nowhere.demo"
        codes = [requests.post(f"{API}/auth/login", json={"email": email, "password": "x"}).status_code for _ in range(6)]
        assert codes[:5] == [401] * 5 and codes[5] == 429


# ---------- Forms ----------
class TestForms:
    def test_parent_create_own_child_and_scope(self, parent, admin, non_child):
        r = parent.post(f"{API}/forms/requests", json={"student_id": MYRA, "type": "Bonafide Certificate", "details": "TEST_ form"})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "Pending" and d["student_name"] == "Myra Mehta"
        r = parent.post(f"{API}/forms/requests", json={"student_id": non_child, "type": "Bonafide Certificate"})
        assert r.status_code in (403, 404)
        r = parent.post(f"{API}/forms/requests", json={"student_id": MYRA, "type": "Bogus"})
        assert r.status_code == 400
        preqs = parent.get(f"{API}/forms/requests").json()["requests"]
        assert all(x["student_id"] in (MYRA, AARAV) for x in preqs)
        areqs = admin.get(f"{API}/forms/requests").json()["requests"]
        assert any(x["id"] == d["id"] for x in areqs)
        assert len(areqs) >= len(preqs)
        TestForms.fid = d["id"]

    def test_action_flow(self, admin, parent, teacher):
        fid = TestForms.fid
        assert teacher.post(f"{API}/forms/requests/{fid}/action", json={"action": "approve"}).status_code == 403
        assert parent.post(f"{API}/forms/requests/{fid}/action", json={"action": "approve"}).status_code == 403
        assert admin.post(f"{API}/forms/requests/{fid}/action", json={"action": "issue", "document_url": "https://x.com/a.pdf"}).status_code == 400
        r = admin.post(f"{API}/forms/requests/{fid}/action", json={"action": "approve", "remark": "ok"})
        assert r.status_code == 200 and r.json()["status"] == "Approved"
        assert admin.post(f"{API}/forms/requests/{fid}/action", json={"action": "reject"}).status_code == 400
        assert admin.post(f"{API}/forms/requests/{fid}/action", json={"action": "issue", "document_url": ""}).status_code == 400
        assert admin.post(f"{API}/forms/requests/{fid}/action", json={"action": "issue", "document_url": "http://evil.com/x"}).status_code == 400
        assert admin.post(f"{API}/forms/requests/{fid}/action", json={"action": "issue", "document_url": "javascript:alert(1)"}).status_code == 400
        r = admin.post(f"{API}/forms/requests/{fid}/action", json={"action": "issue", "document_url": "https://example.com/TEST_cert.pdf"})
        assert r.status_code == 200 and r.json()["status"] == "Issued"
        got = [x for x in parent.get(f"{API}/forms/requests").json()["requests"] if x["id"] == fid][0]
        assert got["status"] == "Issued" and got["document_url"] == "https://example.com/TEST_cert.pdf"
        assert [h["status"] for h in got["history"]] == ["Pending", "Approved", "Issued"]

    def test_reject_and_unknown_action(self, admin, parent):
        d = parent.post(f"{API}/forms/requests", json={"student_id": AARAV, "type": "Character Certificate", "details": "TEST_ reject"}).json()
        assert admin.post(f"{API}/forms/requests/{d['id']}/action", json={"action": "bogus"}).status_code == 400
        r = admin.post(f"{API}/forms/requests/{d['id']}/action", json={"action": "reject", "remark": "TEST"})
        assert r.status_code == 200 and r.json()["status"] == "Rejected"
        assert admin.post(f"{API}/forms/requests/{d['id']}/action", json={"action": "approve"}).status_code == 400
        assert admin.post(f"{API}/forms/requests/nope/action", json={"action": "approve"}).status_code == 404


# ---------- Library ----------
class TestLibrary:
    def test_book_issue_return_renew(self, admin, parent):
        title = f"TEST_Book_{uuid.uuid4().hex[:5]}"
        b = admin.post(f"{API}/library/books", json={"title": title, "author": "T", "copies": 1}).json()
        assert b["available"] == 1
        bid = b["id"]
        due = (date.today() + timedelta(days=7)).isoformat()
        loan = admin.post(f"{API}/library/issue", json={"book_id": bid, "student_id": MYRA, "due_date": due})
        assert loan.status_code == 200, loan.text
        lid = loan.json()["id"]
        bk = [x for x in admin.get(f"{API}/library/books", params={"q": title}).json()["books"] if x["id"] == bid][0]
        assert bk["available"] == 0
        r = admin.post(f"{API}/library/issue", json={"book_id": bid, "student_id": AARAV, "due_date": due})
        assert r.status_code == 400
        assert admin.delete(f"{API}/library/books/{bid}").status_code == 400
        # parent sees child loan
        pl = parent.get(f"{API}/library/loans").json()
        assert any(x["id"] == lid for x in pl)
        assert all(x["student_id"] in (MYRA, AARAV) for x in pl)
        # renew
        nd = (date.today() + timedelta(days=14)).isoformat()
        assert admin.post(f"{API}/library/loans/{lid}/renew", json={"due_date": nd}).status_code == 200
        assert admin.post(f"{API}/library/loans/{lid}/renew", json={"due_date": "bad"}).status_code == 400
        l = [x for x in admin.get(f"{API}/library/loans", params={"student_id": MYRA}).json() if x["id"] == lid][0]
        assert l["due_date"] == nd and len(l["renewals"]) == 1
        # return
        r = admin.post(f"{API}/library/loans/{lid}/return")
        assert r.status_code == 200 and r.json()["fine"] == 0
        assert admin.post(f"{API}/library/loans/{lid}/return").status_code == 400
        bk = [x for x in admin.get(f"{API}/library/books", params={"q": title}).json()["books"] if x["id"] == bid][0]
        assert bk["available"] == 1
        assert admin.delete(f"{API}/library/books/{bid}").status_code == 200

    def test_overdue_fine(self, admin):
        b = admin.post(f"{API}/library/books", json={"title": f"TEST_Overdue_{uuid.uuid4().hex[:5]}", "copies": 2}).json()
        due = (date.today() - timedelta(days=5)).isoformat()
        lid = admin.post(f"{API}/library/issue", json={"book_id": b["id"], "student_id": AARAV, "due_date": due}).json()["id"]
        l = [x for x in admin.get(f"{API}/library/loans", params={"student_id": AARAV}).json() if x["id"] == lid][0]
        assert l["fine"] == 10 and l["overdue"] is True
        r = admin.post(f"{API}/library/loans/{lid}/return")
        assert r.json()["fine"] == 10
        admin.delete(f"{API}/library/books/{b['id']}")

    def test_permissions_and_requests(self, parent, teacher, non_child):
        assert parent.post(f"{API}/library/books", json={"title": "TEST_x"}).status_code == 403
        assert teacher.post(f"{API}/library/books", json={"title": "TEST_x"}).status_code == 403
        assert parent.get(f"{API}/library/books").status_code == 200
        r = parent.post(f"{API}/library/requests", json={"title": "TEST_req book", "student_id": MYRA})
        assert r.status_code == 200 and r.json()["status"] == "Open"
        assert parent.post(f"{API}/library/requests", json={"title": "TEST_req", "student_id": non_child}).status_code == 404
        pr = parent.get(f"{API}/library/requests").json()
        assert all(x["student_id"] in (MYRA, AARAV) for x in pr)
        # parent filtering by non-child returns nothing
        assert parent.get(f"{API}/library/loans", params={"student_id": non_child}).json() == []

    def test_add_book_validation(self, admin):
        assert admin.post(f"{API}/library/books", json={"title": " "}).status_code == 400
        assert admin.post(f"{API}/library/books", json={"title": "TEST_y", "copies": 0}).status_code == 400


# ---------- Transport ----------
class TestTransport:
    def test_route_assign_and_view(self, admin, parent, teacher, non_child):
        assert teacher.post(f"{API}/transport/routes", json={"name": "TEST_r"}).status_code == 403
        assert parent.get(f"{API}/transport/assignments").status_code == 403
        rt = admin.post(f"{API}/transport/routes", json={"name": f"TEST_Route_{uuid.uuid4().hex[:4]}", "vehicle_no": "MH12", "driver_name": "TEST_D",
                                                          "driver_phone": "999", "helper_name": "TEST_H", "stops": [{"name": "Stop A", "time": "07:10"}]}).json()
        rid = rt["id"]
        prev = admin.get(f"{API}/transport/student/{non_child}").json()
        try:
            assert admin.post(f"{API}/transport/assign", json={"student_id": non_child, "route_id": rid, "stop": "Stop A"}).status_code == 200
            assert admin.post(f"{API}/transport/assign", json={"student_id": non_child, "route_id": rid, "stop": "Stop A"}).status_code == 200
            cnt = [x for x in admin.get(f"{API}/transport/assignments").json() if x["student_id"] == non_child]
            assert len(cnt) == 1  # upsert
            v = admin.get(f"{API}/transport/student/{non_child}").json()
            assert v["assigned"] and v["route"]["driver_name"] == "TEST_D" and v["route"]["helper_name"] == "TEST_H" and v["stop"] == "Stop A"
            assert parent.get(f"{API}/transport/student/{non_child}").status_code == 404
            assert admin.delete(f"{API}/transport/routes/{rid}").status_code == 400
        finally:
            if prev.get("assigned"):
                admin.post(f"{API}/transport/assign", json={"student_id": non_child, "route_id": prev["route"]["id"], "stop": prev.get("stop", "")})
            else:
                admin.delete(f"{API}/transport/assign/{non_child}")
        assert admin.delete(f"{API}/transport/routes/{rid}").status_code == 200

    def test_parent_child_transport(self, parent):
        for sid in (MYRA, AARAV):
            r = parent.get(f"{API}/transport/student/{sid}")
            assert r.status_code == 200 and "assigned" in r.json()


# ---------- Helpdesk ----------
class TestHelpdesk:
    def test_ticket_flow(self, parent, admin, teacher):
        t = parent.post(f"{API}/helpdesk/tickets", json={"subject": "TEST_ticket", "category": "Transport", "message": "bus late"})
        assert t.status_code == 200 and t.json()["status"] == "Open"
        tid = t.json()["id"]
        assert parent.post(f"{API}/helpdesk/tickets", json={"subject": "TEST_", "category": "Bogus", "message": "x"}).status_code == 400
        pt = parent.get(f"{API}/helpdesk/tickets").json()
        assert pt["can_manage"] is False
        uid = parent.get(f"{API}/auth/me").json()["user_id"]
        assert all(x["created_by_id"] == uid for x in pt["tickets"])
        at = admin.get(f"{API}/helpdesk/tickets").json()
        assert at["can_manage"] is True and any(x["id"] == tid for x in at["tickets"])
        assert teacher.post(f"{API}/helpdesk/tickets/{tid}/reply", json={"message": "x"}).status_code == 403
        assert parent.post(f"{API}/helpdesk/tickets/{tid}/reply", json={"message": "TEST more"}).status_code == 200
        assert admin.post(f"{API}/helpdesk/tickets/{tid}/reply", json={"message": "TEST on it"}).status_code == 200
        got = [x for x in parent.get(f"{API}/helpdesk/tickets").json()["tickets"] if x["id"] == tid][0]
        assert got["status"] == "In Progress" and len(got["replies"]) == 3
        assert admin.post(f"{API}/helpdesk/tickets/{tid}/status", json={"status": "Bogus"}).status_code == 400
        assert parent.post(f"{API}/helpdesk/tickets/{tid}/status", json={"status": "Closed"}).status_code == 403
        for st in ("Resolved", "Closed"):
            assert admin.post(f"{API}/helpdesk/tickets/{tid}/status", json={"status": st}).status_code == 200
        got = [x for x in parent.get(f"{API}/helpdesk/tickets").json()["tickets"] if x["id"] == tid][0]
        assert got["status"] == "Closed"


# ---------- Student profile ----------
class TestProfile:
    def test_authorised_pickup(self, admin):
        s = admin.get(f"{API}/students/{MYRA}")
        assert s.status_code == 200
        body = s.json()
        stu = body.get("student", body)
        orig = stu.get("authorised_pickup") or []
        new = orig + [{"name": "TEST_Uncle", "relation": "Uncle", "phone": "9999999999"}]
        try:
            assert admin.patch(f"{API}/students/{MYRA}", json={"authorised_pickup": new}).status_code == 200
            b2 = admin.get(f"{API}/students/{MYRA}").json()
            st2 = b2.get("student", b2)
            assert any(x["name"] == "TEST_Uncle" for x in st2["authorised_pickup"])
        finally:
            admin.patch(f"{API}/students/{MYRA}", json={"authorised_pickup": orig})


# ---------- Tenant isolation ----------
class TestIsolation:
    def test_apex_cannot_see_greenfield(self, apex, admin):
        gb = {x["id"] for x in admin.get(f"{API}/library/books").json()["books"]}
        assert not gb & {x["id"] for x in apex.get(f"{API}/library/books").json()["books"]}
        gl = {x["id"] for x in admin.get(f"{API}/library/loans").json()}
        assert not gl & {x["id"] for x in apex.get(f"{API}/library/loans").json()}
        gr = {x["id"] for x in admin.get(f"{API}/transport/routes").json()["routes"]}
        assert not gr & {x["id"] for x in apex.get(f"{API}/transport/routes").json()["routes"]}
        gf = {x["id"] for x in admin.get(f"{API}/forms/requests").json()["requests"]}
        assert not gf & {x["id"] for x in apex.get(f"{API}/forms/requests").json()["requests"]}
        gt = {x["id"] for x in admin.get(f"{API}/helpdesk/tickets").json()["tickets"]}
        assert not gt & {x["id"] for x in apex.get(f"{API}/helpdesk/tickets").json()["tickets"]}
        fid = next(iter(gf))
        assert apex.post(f"{API}/forms/requests/{fid}/action", json={"action": "approve"}).status_code == 404
        assert apex.get(f"{API}/transport/student/{MYRA}").status_code == 404
