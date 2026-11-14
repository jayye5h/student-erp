# Iteration 4: Biglyp Ops CRM/go-live/invoices/prospects/tickets, campus scoping, new roles, branding, years,
# numbering, certificates, APAAR, message templates + consent opt-out, AI query
import os
import re
import copy
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Demo@1234"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
GF, APEX = "t_greenfield", "t_apex"
CREATED = {"tickets": [], "prospects": [], "invoices": [], "certs": [], "users": [], "comm": [], "years": [], "notifs_student": []}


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
    mdb.support_tickets.delete_many({"id": {"$in": CREATED["tickets"]}})
    mdb.prospects.delete_many({"id": {"$in": CREATED["prospects"]}})
    mdb.saas_invoices.delete_many({"id": {"$in": CREATED["invoices"]}})
    mdb.certificates.delete_many({"id": {"$in": CREATED["certs"]}})
    mdb.users.delete_many({"user_id": {"$in": CREATED["users"]}})
    mdb.comm_templates.delete_many({"id": {"$in": CREATED["comm"]}})
    for cid, c in counters.items():
        mdb.counters.replace_one({"_id": cid}, c)
    mdb.counters.delete_many({"_id": {"$nin": list(counters)}})


@pytest.fixture(scope="module")
def ops():
    return login("chaitanyamehta2804@gmail.com", "Biglyp@2026")


@pytest.fixture(scope="module")
def admin():
    return login("admin@greenfield.demo")


@pytest.fixture(scope="module")
def apex_admin():
    return login("admin@apex.demo")


@pytest.fixture(scope="module")
def parent():
    return login("parent@greenfield.demo")


@pytest.fixture(scope="module")
def aarav():
    return mdb.students.find_one({"tenant_id": GF, "name": "Aarav Mehta"}, {"_id": 0})


# ---------- Platform / Ops ----------
class TestOps:
    def test_stats_and_tenants(self, ops, admin):
        s = ops.get(f"{BASE}/platform/stats").json()
        for k in ("tenants", "live", "mrr", "open_tickets", "unpaid_invoices", "prospects"):
            assert k in s
        ts = ops.get(f"{BASE}/platform/tenants").json()
        apex = next(t for t in ts if t["id"] == APEX)
        assert len(apex["checklist"]) == 9 and 0 <= apex["progress"] <= 100
        assert admin.get(f"{BASE}/platform/stats").status_code == 403

    def test_crm_patch_updates_checklist(self, ops):
        r = ops.patch(f"{BASE}/platform/tenants/{APEX}/crm", json={
            "spoc": {"name": "TEST_Spoc", "email": "s@x.in", "mobile": "999", "designation": "Dir"},
            "subscription": ["Admissions", "SIS"], "compliance": {"dpdpa": True, "rte": False, "ugc_aicte": True, "notes": "n"},
            "agreement": {"status": "Signed", "signatory": "X", "signed_on": "2026-01-01"},
            "billing": {"setup_fee": 1000, "monthly_fee": 500, "cycle": "Monthly"}, "data_import": "Done", "comm_tested": True})
        assert r.status_code == 200, r.text
        cl = {i["item"]: i["done"] for i in r.json()["checklist"]}
        assert cl["Agreement signed"] and cl["Communication channel configured and tested"]
        assert cl["Data import done or confirmed not required"]
        t = mdb.tenants.find_one({"id": APEX})
        assert t["spoc"]["name"] == "TEST_Spoc" and t["compliance"]["dpdpa"] is True and t["billing"]["monthly_fee"] == 500

    def test_crm_validation(self, ops):
        assert ops.patch(f"{BASE}/platform/tenants/{APEX}/crm", json={"agreement": {"status": "Maybe"}}).status_code == 400
        assert ops.patch(f"{BASE}/platform/tenants/{APEX}/crm", json={"subscription": ["Nope"]}).status_code == 400
        assert ops.patch(f"{BASE}/platform/tenants/{APEX}/crm", json={"billing": {"setup_fee": -1}}).status_code == 400

    def test_mark_live_blocked_when_incomplete(self, ops):
        r = ops.patch(f"{BASE}/platform/tenants/{APEX}/status", json={"status": "Live", "override_reason": "please"})
        assert r.status_code == 400 and "checklist incomplete" in r.json()["detail"]
        assert mdb.tenants.find_one({"id": APEX})["status"] == "Onboarding"

    def test_invoice_flow(self, ops):
        r = ops.post(f"{BASE}/platform/tenants/{APEX}/invoices", json={"kind": "Setup", "amount": 1234.5, "period": "TEST_Jan"})
        assert r.status_code == 200, r.text
        inv = r.json()
        CREATED["invoices"].append(inv["id"])
        assert re.fullmatch(r"BGL/INV/\d{2}/\d{4,}", inv["number"]) and inv["status"] == "Unpaid"
        assert any(i["id"] == inv["id"] for i in ops.get(f"{BASE}/platform/invoices").json())
        assert ops.patch(f"{BASE}/platform/invoices/{inv['id']}", json={"status": "Paid"}).status_code == 200
        assert mdb.saas_invoices.find_one({"id": inv["id"]})["status"] == "Paid"
        assert ops.post(f"{BASE}/platform/tenants/{APEX}/invoices", json={"amount": 0}).status_code == 400

    def test_prospect_create_update(self, ops):
        r = ops.post(f"{BASE}/platform/prospects", json={"name": "TEST_Prospect School", "stage": "New", "services": ["SIS"]})
        assert r.status_code == 200
        pid = r.json()["id"]
        CREATED["prospects"].append(pid)
        r = ops.put(f"{BASE}/platform/prospects/{pid}", json={"name": "TEST_Prospect School", "stage": "Demo", "services": ["SIS", "Fees"]})
        assert r.status_code == 200
        p = next(x for x in ops.get(f"{BASE}/platform/prospects").json() if x["id"] == pid)
        assert p["stage"] == "Demo" and "Fees" in p["services"]
        assert ops.post(f"{BASE}/platform/prospects", json={"name": "TEST_x", "stage": "Bad"}).status_code == 400


# ---------- Support tickets ----------
class TestSupport:
    def test_ticket_lifecycle(self, ops, admin):
        r = admin.post(f"{BASE}/support/tickets", json={"title": "TEST_ticket", "description": "d", "priority": "High"})
        assert r.status_code == 200, r.text
        t = r.json()
        CREATED["tickets"].append(t["id"])
        assert t["number"].startswith("TKT-") and t["status"] == "Open"
        assert any(x["id"] == t["id"] for x in ops.get(f"{BASE}/platform/tickets").json())
        for body in ({"status": "In Progress"}, {"assignee": "TEST_Agent"}, {"comment": "TEST_reply"}, {"escalate": True}):
            assert ops.patch(f"{BASE}/platform/tickets/{t['id']}", json=body).status_code == 200
        mine = next(x for x in admin.get(f"{BASE}/support/tickets").json() if x["id"] == t["id"])
        assert mine["status"] == "In Progress" and mine["assignee"] == "TEST_Agent"
        assert mine["priority"] == "Critical" and mine["escalated"] is True
        assert mine["comments"][0]["text"] == "TEST_reply"

    def test_ticket_invalid_priority(self, admin):
        assert admin.post(f"{BASE}/support/tickets", json={"title": "TEST_x", "priority": "Urgent"}).status_code == 400

    def test_ticket_empty_patch_not_500(self, ops):
        kid = CREATED["tickets"][0]
        r = ops.patch(f"{BASE}/platform/tickets/{kid}", json={})
        assert r.status_code != 500, "empty $set causes 500"

    def test_golive_view(self, admin):
        g = admin.get(f"{BASE}/go-live").json()
        assert g["status"] == "Live" and len(g["checklist"]) == 9

    def test_golive_confirm_apex(self, apex_admin):
        assert apex_admin.post(f"{BASE}/go-live/confirm").status_code == 200
        g = apex_admin.get(f"{BASE}/go-live").json()
        assert g["admin_ready"] is True
        assert g["checklist"][-1]["done"] is True


# ---------- Campus admin + roles + users ----------
class TestCampusRoles:
    def test_campus_admin_scoped_students(self, admin):
        ca = login("campus@greenfield.demo")
        me = ca.get(f"{BASE}/auth/me").json()
        assert "campus_admin" in str(me)
        mine = ca.get(f"{BASE}/students").json()
        allst = admin.get(f"{BASE}/students").json()
        camp_secs = {s["id"] for s in mdb.sections.find({"tenant_id": GF, "campus_id": "649e3ee61328"})}
        assert all(s["current"]["section_id"] in camp_secs for s in mine)
        assert len(mine) <= len(allst)
        print(f"campus admin sees {len(mine)} of {len(allst)}")
        assert ca.get(f"{BASE}/users").status_code == 403

    def test_create_campus_admin_staff_id(self, admin):
        r = admin.post(f"{BASE}/users", json={"name": "TEST_Campus", "email": "test_campus_it4@greenfield.demo", "roles": ["campus_admin"],
                                              "campus_ids": ["649e3ee61328"], "password": "Test@12345"})
        assert r.status_code == 200, r.text
        CREATED["users"].append(r.json()["user_id"])
        u = mdb.users.find_one({"user_id": r.json()["user_id"]})
        assert re.fullmatch(r"EMP\d{4}", u["staff_id"]) and u["campus_ids"] == ["649e3ee61328"]
        bad = admin.post(f"{BASE}/users", json={"name": "TEST_x", "email": "test_bad_it4@greenfield.demo", "roles": ["campus_admin"], "campus_ids": ["nope"]})
        assert bad.status_code == 400

    @pytest.mark.parametrize("role", ["vice_principal", "department_head", "accounts_staff", "sports_coordinator", "librarian",
                                      "transport_coordinator", "hostel_warden", "hr_staff", "counsellor", "external_auditor", "alumni"])
    def test_new_roles_accepted(self, admin, role):
        r = admin.post(f"{BASE}/users", json={"name": f"TEST_{role}", "email": f"test_{role}_it4@greenfield.demo", "roles": [role], "password": "Test@12345"})
        assert r.status_code == 200, r.text
        CREATED["users"].append(r.json()["user_id"])
        s = login(f"test_{role}_it4@greenfield.demo", "Test@12345")
        logs = s.get(f"{BASE}/logs/audit").status_code
        if role == "external_auditor":
            assert logs == 200
        elif role == "librarian":
            assert logs == 403
            assert s.get(f"{BASE}/students").status_code == 200


# ---------- Branding / years / numbering ----------
class TestConfig:
    def test_branding(self, admin):
        assert admin.put(f"{BASE}/config/tenant", json={"brand_color": "red"}).status_code == 400
        assert admin.put(f"{BASE}/config/tenant", json={"logo": "http://x/y.png"}).status_code == 400
        assert admin.put(f"{BASE}/config/tenant", json={"logo": "data:image/png;base64," + "A" * 500_000}).status_code == 400
        assert admin.put(f"{BASE}/config/tenant", json={"year_pattern": "Weird"}).status_code == 400
        r = admin.put(f"{BASE}/config/tenant", json={"brand_color": "#123abc", "trust_name": "TEST_Trust", "year_pattern": "June-May"})
        assert r.status_code == 200
        t = admin.get(f"{BASE}/config/all").json()["tenant"]
        assert t["brand_color"] == "#123abc" and t["trust_name"] == "TEST_Trust"

    def test_academic_year_status_limits(self, admin):
        assert admin.post(f"{BASE}/config/academic_years", json={"name": "TEST_bad", "status": "Open"}).status_code == 400
        r = admin.post(f"{BASE}/config/academic_years", json={"name": "TEST_2027-28", "status": "Active"})
        assert r.status_code == 200, r.text
        CREATED["years"].append(r.json()["id"])
        r3 = admin.post(f"{BASE}/config/academic_years", json={"name": "TEST_2028-29", "status": "Active"})
        assert r3.status_code == 400
        if r3.status_code == 200:
            CREATED["years"].append(r3.json()["id"])

    def test_rejected_current_year_does_not_clear_current(self, admin):
        # with two Active years, creating is_current year must be rejected WITHOUT clearing the existing current year
        r = admin.post(f"{BASE}/config/academic_years", json={"name": "TEST_cur", "is_current": True})
        if r.status_code == 200:
            CREATED["years"].append(r.json()["id"])
        n_cur = mdb.academic_years.count_documents({"tenant_id": GF, "is_current": True})
        # restore immediately for later tests
        mdb.academic_years.update_one({"tenant_id": GF, "name": "2026-27"}, {"$set": {"is_current": True}})
        assert r.status_code == 400
        assert n_cur == 1, "current year flag wiped by rejected request"

    def test_numbering(self, admin):
        g = admin.get(f"{BASE}/numbering").json()
        assert g["numbering"]["staff_id"] == "EMP{SEQ:4}" and g["preview"]["staff_id"] == "EMP0001"
        assert admin.put(f"{BASE}/numbering", json={"numbering": {"tc": "TC/{YYYY}"}}).status_code == 400
        r = admin.put(f"{BASE}/numbering", json={"numbering": {"certificate": "TESTC/{YY}/{SEQ:3}"}})
        assert r.status_code == 200 and r.json()["preview"]["certificate"].startswith("TESTC/")
        mdb.tenants.update_one({"id": GF}, {"$unset": {"numbering": ""}})


# ---------- Certificates / APAAR ----------
class TestCertificates:
    def test_templates(self, admin):
        tl = admin.get(f"{BASE}/certificates/templates").json()
        assert len(tl) == 7
        assert admin.put(f"{BASE}/certificates/templates/sports", json={"title": "TEST_Sports", "body": "Hi {{student_name}}"}).status_code == 200
        assert next(t for t in admin.get(f"{BASE}/certificates/templates").json() if t["type"] == "sports")["customised"]
        assert admin.delete(f"{BASE}/certificates/templates/sports").status_code == 200
        assert next(t for t in admin.get(f"{BASE}/certificates/templates").json() if t["type"] == "sports")["title"] == "Sports Certificate"

    def test_issue_and_view(self, admin, parent, aarav):
        b = admin.post(f"{BASE}/certificates", json={"student_id": aarav["id"], "type": "bonafide", "purpose": "TEST_passport"})
        assert b.status_code == 200, b.text
        CREATED["certs"].append(b.json()["id"])
        assert re.fullmatch(r"CERT/\d{4}/\d{4}", b.json()["number"]) and "Aarav Mehta" in b.json()["body"]
        tc = admin.post(f"{BASE}/certificates", json={"student_id": aarav["id"], "type": "transfer", "purpose": "TEST"})
        CREATED["certs"].append(tc.json()["id"])
        assert tc.json()["number"].startswith("TC/")
        v = admin.get(f"{BASE}/certificates/{b.json()['id']}").json()
        assert v["institution"]["name"] == "Greenfield International School"
        assert any(c["id"] == b.json()["id"] for c in parent.get(f"{BASE}/certificates", params={"student_id": aarav["id"]}).json())
        assert parent.post(f"{BASE}/certificates", json={"student_id": aarav["id"], "type": "bonafide"}).status_code == 403

    def test_apaar(self, admin, aarav):
        assert admin.patch(f"{BASE}/students/{aarav['id']}", json={"apaar_id": "12345"}).status_code == 400
        assert admin.patch(f"{BASE}/students/{aarav['id']}", json={"apaar_id": "123456789012"}).status_code == 200
        assert mdb.students.find_one({"id": aarav["id"]})["apaar_id"] == "123456789012"
        mdb.students.update_one({"id": aarav["id"]}, {"$set": {"apaar_id": aarav.get("apaar_id") or ""}})


# ---------- Message templates + consent ----------
class TestComm:
    DATE = "2025-12-20"

    def _mark_absent(self, admin, s):
        r = admin.post(f"{BASE}/attendance/mark", json={"section_id": s["current"]["section_id"], "date": self.DATE,
                                                         "records": [{"student_id": s["id"], "status": "Absent", "note": ""}]})
        assert r.status_code == 200, r.text
        notes = list(mdb.notifications.find({"student_id": s["id"], "event": "attendance.absent", "message": {"$regex": "TEST_TPL|"+self.DATE}}).sort("created_at", -1).limit(2))
        mdb.attendance.delete_many({"tenant_id": GF, "student_id": s["id"], "date": self.DATE})
        mdb.notifications.delete_many({"id": {"$in": [n["id"] for n in notes]}})
        return notes

    def test_template_and_opt_out(self, admin, parent, aarav):
        assert admin.post(f"{BASE}/comm-templates", json={"event": "nope", "body": "x"}).status_code == 400
        r = admin.post(f"{BASE}/comm-templates", json={"event": "attendance.absent", "language": "en", "body": "TEST_TPL {{student_name}} absent", "enabled": True})
        assert r.status_code == 200, r.text
        CREATED["comm"].append(r.json()["id"])
        notes = self._mark_absent(admin, aarav)
        assert notes and all(n["message"] == "TEST_TPL Aarav Mehta absent" for n in notes)
        # parent opts out of SMS
        orig = {k: aarav.get(k) for k in ("comm_opt_out", "preferred_language", "consent_updated")}
        assert parent.patch(f"{BASE}/students/{aarav['id']}/consent", json={"comm_opt_out": ["sms"], "preferred_language": "en"}).status_code == 200
        s2 = mdb.students.find_one({"id": aarav["id"]}, {"_id": 0})
        notes = self._mark_absent(admin, s2)
        sms = [n for n in notes if n["channel"] == "sms"]
        mdb.students.update_one({"id": aarav["id"]}, {"$set": {k: v for k, v in orig.items() if v is not None},
                                                      "$unset": {k: "" for k, v in orig.items() if v is None}})
        assert sms and sms[0]["status"] == "Opted out"
        assert admin.delete(f"{BASE}/comm-templates/{CREATED['comm'][0]}").status_code == 200
        assert not mdb.comm_templates.find_one({"id": CREATED["comm"][0]})


# ---------- AI ----------
def test_ai_query(admin):
    r = admin.post(f"{BASE}/ai/query", json={"question": "How many active students are there?"}, timeout=90, stream=True)
    assert r.status_code == 200
    text = r.text
    assert "[DONE]" in text and '"error"' not in text, text[:300]
    assert '"t"' in text
