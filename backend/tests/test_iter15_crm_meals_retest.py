# Iteration 15: retest of iteration 14 fixes (CRM closed/student guards, UTR uniqueness, date validation, dashboard follow-ups, meals opt-out)
import os, uuid
from datetime import date, timedelta
import pytest, requests
from pymongo import MongoClient


def _env(path, key):
    for ln in open(path):
        if ln.startswith(key + "="):
            return ln.split("=", 1)[1].strip().strip('"')


BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or _env("/app/frontend/.env", "REACT_APP_BACKEND_URL")).rstrip("/")
DB = MongoClient(_env("/app/backend/.env", "MONGO_URL"))[_env("/app/backend/.env", "DB_NAME")]
TID = "t_greenfield"
PW = "Demo@1234"
C = {"applicants": [], "students": [], "adoptions": [], "optouts": []}
TEST_EMAIL = "test_parent15@example.invalid"


def login(email):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text[:200]
    return s


@pytest.fixture(scope="module")
def admin():
    return login("admin@greenfield.demo")


@pytest.fixture(scope="module")
def accounts():
    return login("accounts@greenfield.demo")


@pytest.fixture(scope="module")
def parent():
    return login("parent@greenfield.demo")


@pytest.fixture(scope="module")
def grade8():
    return DB.grades.find_one({"tenant_id": TID, "name": "Class 8"})["id"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for aid in C["applicants"]:
        a = DB.applicants.find_one({"tenant_id": TID, "id": aid}) or {}
        if a.get("student_id"):
            DB.students.delete_one({"tenant_id": TID, "id": a["student_id"]})
            for ad in DB.adoptions.find({"tenant_id": TID, "student_id": a["student_id"]}):
                DB.adoption_events.delete_many({"tenant_id": TID, "adoption_id": ad["id"]})
                DB.adoptions.delete_one({"tenant_id": TID, "id": ad["id"]})
        DB.applicants.delete_one({"tenant_id": TID, "id": aid})
        DB.applicant_events.delete_many({"tenant_id": TID, "applicant_id": aid})
    for oid in C["optouts"]:
        DB.meal_optouts.delete_one({"tenant_id": TID, "id": oid})
    DB.users.delete_many({"email": TEST_EMAIL, "tenant_id": TID})


def U(p):
    return f"{BASE_URL}/api{p}"


def new_app(admin, grade8):
    r = admin.post(U("/crm/applicants"), json={"student_name": f"TEST_R15 {uuid.uuid4().hex[:5]}", "grade_id": grade8, "parent_name": "TEST_Parent",
                                               "phone": "9" + str(uuid.uuid4().int)[:9], "email": TEST_EMAIL, "source": "Walk-in"})
    assert r.status_code == 200, r.text
    C["applicants"].append(r.json()["id"])
    return r.json()["id"]


def to_offer_sent(admin, grade8):
    aid = new_app(admin, grade8)
    d = admin.get(U(f"/crm/applicants/{aid}")).json()
    for doc in d["documents"]:
        if doc["mandatory"]:
            admin.post(U(f"/crm/applicants/{aid}/documents"), json={"name": doc["name"], "status": "Received"})
    assert admin.post(U(f"/crm/applicants/{aid}/interview"), json={"date": date.today().isoformat(), "time": "10:00", "panel": ["TEST"]}).status_code == 200
    assert admin.post(U(f"/crm/applicants/{aid}/interview/result"), json={"result": "Selected", "scores": {"x": 7}}).status_code == 200
    r = admin.post(U(f"/crm/applicants/{aid}/offer"))
    assert r.status_code == 200, r.text
    assert admin.post(U(f"/crm/applicants/{aid}/offer/send")).status_code == 200
    return aid, r.json()["token"]


def accept(token):
    r = requests.post(U(f"/public/crm/offer/{token}/respond"), json={"accept": True})
    assert r.status_code == 200, r.text
    return r.json()["payment_token"]


# (1) closed/withdrawn applicants cannot accept offers
class TestOfferClosed:
    @pytest.mark.parametrize("to", ["withdrawn", "lost"])
    def test_closed_offer_rejected(self, admin, grade8, to):
        aid, tok = to_offer_sent(admin, grade8)
        assert admin.post(U(f"/crm/applicants/{aid}/stage"), json={"to": to, "note": "TEST reason"}).status_code == 200
        d = admin.get(U(f"/crm/applicants/{aid}")).json()
        assert d["status"] == "closed" and d["offer"]["status"] == "Withdrawn", (d["status"], d["offer"]["status"])
        r = requests.post(U(f"/public/crm/offer/{tok}/respond"), json={"accept": True})
        assert r.status_code == 400, r.text
        assert admin.get(U(f"/crm/applicants/{aid}")).json()["stage"] == to

    def test_withdrawn_after_accept_blocks_manual_payment(self, admin, accounts, grade8):
        """Gap probe: offer Accepted -> payment link -> withdraw -> manual payment must not create a student."""
        aid, tok = to_offer_sent(admin, grade8)
        accept(tok)
        assert admin.post(U(f"/crm/applicants/{aid}/stage"), json={"to": "withdrawn", "note": "TEST changed mind"}).status_code == 200
        amt = admin.get(U(f"/crm/applicants/{aid}")).json()["payment"]["amount"]
        r = accounts.post(U(f"/crm/applicants/{aid}/payment/manual"), json={"mode": "Bank transfer", "amount": amt, "reference": "TESTW" + uuid.uuid4().hex[:8]})
        d = admin.get(U(f"/crm/applicants/{aid}")).json()
        assert r.status_code == 400 and not d.get("student_id"), f"manual pay on withdrawn applicant: {r.status_code}, stage={d['stage']}, student={d.get('student_id')}"


# (2)+(3) guards on student_created applicants, accepted offers, UTR uniqueness
class TestStudentGuards:
    st = {}

    def test_01_accepted_offer_cannot_regenerate(self, admin, grade8):
        aid, tok = to_offer_sent(admin, grade8)
        self.st["aid"], self.st["pay"] = aid, accept(tok)
        r = admin.post(U(f"/crm/applicants/{aid}/offer"))
        assert r.status_code == 400, r.text

    def test_02_utr_unique_tenant_wide_and_completed(self, admin, accounts, grade8):
        aid = self.st["aid"]
        amt = admin.get(U(f"/crm/applicants/{aid}")).json()["payment"]["amount"]
        used = DB.applicants.find_one({"tenant_id": TID, "id": {"$ne": aid}, "payment.txns.0": {"$exists": True}}, {"payment.txns.reference": 1})
        assert used, "need an existing txn in the tenant"
        ref_used = used["payment"]["txns"][0]["reference"]
        r = accounts.post(U(f"/crm/applicants/{aid}/payment/manual"), json={"mode": "Bank transfer", "amount": amt, "reference": ref_used})
        assert r.status_code == 400 and "already" in r.text.lower(), r.text
        r = accounts.post(U(f"/crm/applicants/{aid}/payment/manual"), json={"mode": "Cheque/DD", "amount": amt, "reference": "TESTCQ" + uuid.uuid4().hex[:8]})
        assert r.status_code == 200 and r.json()["status"] == "Completed", r.text
        r = accounts.post(U(f"/crm/applicants/{aid}/payment/manual"), json={"mode": "Cash", "amount": 10, "reference": "TESTX" + uuid.uuid4().hex[:8]})
        assert r.status_code == 400, r.text
        d = admin.get(U(f"/crm/applicants/{aid}")).json()
        assert d["stage"] == "student_created" and d["student_id"]

    @pytest.mark.parametrize("path,body", [
        ("/interview", {"date": "2026-12-20", "time": "10:00", "panel": []}),
        ("/interview/result", {"result": "Not Selected"}),
        ("/offer", None),
        ("/offer/send", None),
        ("/payment", {"amount": 500}),
    ])
    def test_03_student_created_blocked(self, admin, path, body):
        aid = self.st["aid"]
        before = admin.get(U(f"/crm/applicants/{aid}")).json()
        r = admin.post(U(f"/crm/applicants/{aid}{path}"), json=body) if body is not None else admin.post(U(f"/crm/applicants/{aid}{path}"))
        assert r.status_code == 400, f"{path}: {r.status_code} {r.text[:150]}"
        after = admin.get(U(f"/crm/applicants/{aid}")).json()
        assert after["stage"] == "student_created" and after["offer"]["token"] == before["offer"]["token"]

    @pytest.mark.parametrize("path,body", [
        ("/interview", {"date": "2026-12-20", "time": "10:00", "panel": []}),
        ("/interview/result", {"result": "Selected"}),
        ("/offer", None),
        ("/offer/send", None),
    ])
    def test_04_closed_blocked(self, admin, grade8, path, body):
        if "closed" not in self.st:
            aid, _ = to_offer_sent(admin, grade8)
            admin.post(U(f"/crm/applicants/{aid}/stage"), json={"to": "lost", "note": "TEST"})
            self.st["closed"] = aid
        aid = self.st["closed"]
        r = admin.post(U(f"/crm/applicants/{aid}{path}"), json=body) if body is not None else admin.post(U(f"/crm/applicants/{aid}{path}"))
        assert r.status_code == 400, f"{path}: {r.status_code}"
        assert admin.get(U(f"/crm/applicants/{aid}")).json()["stage"] == "lost"


# (4) bad dates
class TestDates:
    def test_calendar_bad(self, admin):
        assert admin.get(U("/crm/interviews"), params={"start": "bad"}).status_code == 400
        assert admin.get(U("/crm/interviews"), params={"start": date.today().isoformat()}).status_code == 200

    def test_calendar_huge_days(self, admin):
        r = admin.get(U("/crm/interviews"), params={"days": 99999999})
        assert r.status_code in (200, 400, 422), r.status_code

    def test_meals_log_bad_day(self):
        k = login("kitchen@greenfield.demo")
        sec = DB.sections.find_one({"tenant_id": TID})
        assert k.get(U("/meals/log"), params={"section_id": sec["id"], "day": "bad"}).status_code == 400

    def test_interview_and_followup_bad(self, admin, grade8):
        aid = new_app(admin, grade8)
        assert admin.post(U(f"/crm/applicants/{aid}/interview"), json={"date": "notadate", "time": "10:00", "panel": []}).status_code == 400
        assert admin.post(U(f"/crm/applicants/{aid}/followups"), json={"due_at": "notadate", "note": "TEST fu"}).status_code == 400
        r = admin.post(U(f"/crm/applicants/{aid}/followups"), json={"due_at": "2020-01-01T09:00", "note": "TEST fu"})
        assert r.status_code == 200

    def test_optout_validation(self, parent):
        kid = DB.students.find_one({"tenant_id": TID, "name": "Myra Mehta"})
        base = U(f"/meals/child/{kid['id']}/optout")
        assert parent.post(base, json={"date": "bad"}).status_code == 400
        d = (date.today() + timedelta(days=9)).isoformat()
        assert parent.post(base, json={"date": d, "slot": "TEST_nope"}).status_code == 400
        r = parent.post(base, json={"date": d, "slot": "all", "reason": "TEST_"})
        assert r.status_code == 200, r.text
        C["optouts"].append(r.json()["id"])
        r2 = parent.post(base, json={"date": d, "slot": "all", "reason": "TEST_"})
        if r2.status_code == 200:
            C["optouts"].append(r2.json()["id"])
        assert r2.status_code == 400


# (5) dashboard follow-ups exclude closed applicants
class TestDashboard:
    def test_followups_exclude_closed(self, admin, grade8):
        aid = new_app(admin, grade8)
        assert admin.post(U(f"/crm/applicants/{aid}/followups"), json={"due_at": "2019-01-01T09:00", "note": "TEST overdue"}).status_code == 200
        d = admin.get(U("/crm/dashboard")).json()
        assert any(f["applicant_id"] == aid for f in d["followups"])
        k1 = d["kpis"]
        assert admin.post(U(f"/crm/applicants/{aid}/stage"), json={"to": "lost", "note": "TEST"}).status_code == 200
        d2 = admin.get(U("/crm/dashboard")).json()
        assert not any(f["applicant_id"] == aid for f in d2["followups"])
        assert d2["kpis"]["overdue"] == k1["overdue"] - 1 and d2["kpis"]["followups_due"] == k1["followups_due"] - 1
