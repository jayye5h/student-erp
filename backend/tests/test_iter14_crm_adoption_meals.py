# Iteration 14: Admission CRM (Part A), Student Adoption (Part B), Meals Tracker (Part C) API regression
import os, io, time, uuid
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
CREATED = {"applicants": [], "students": [], "adoptions": [], "optouts": [], "notes": []}


def login(email):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, f"login {email}: {r.status_code} {r.text[:200]}"
    return s


@pytest.fixture(scope="module")
def admin():
    return login("admin@greenfield.demo")


@pytest.fixture(scope="module")
def accounts():
    return login("accounts@greenfield.demo")


@pytest.fixture(scope="module")
def grade8():
    return DB.grades.find_one({"tenant_id": TID, "name": "Class 8"})["id"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for aid in CREATED["applicants"]:
        DB.applicants.delete_one({"tenant_id": TID, "id": aid})
        DB.applicant_events.delete_many({"tenant_id": TID, "applicant_id": aid})
    for sid in CREATED["students"]:
        DB.students.delete_one({"tenant_id": TID, "id": sid})
    for adid in CREATED["adoptions"]:
        DB.adoptions.delete_one({"tenant_id": TID, "id": adid})
        DB.adoption_events.delete_many({"tenant_id": TID, "adoption_id": adid})
    for oid in CREATED["optouts"]:
        DB.meal_optouts.delete_one({"tenant_id": TID, "id": oid})
    for nid in CREATED["notes"]:
        DB.meal_notes.delete_one({"tenant_id": TID, "id": nid})
    for k in CREATED.get("meal_logs", []):
        DB.meal_logs.delete_one({"tenant_id": TID, **k, "history": {"$size": 0}})
    # parent login auto-linked by create_student for the test-only email
    DB.users.delete_many({"email": "test_parent@example.invalid", "tenant_id": TID})


def _phone():
    return "9" + str(uuid.uuid4().int)[:9]


def _new(admin, grade8, name=None, phone=None):
    r = admin.post(f"{BASE_URL}/api/crm/applicants", json={"student_name": name or f"TEST_Kid {uuid.uuid4().hex[:5]}", "grade_id": grade8,
                                                          "parent_name": "TEST_Parent", "phone": phone or _phone(), "email": "test_parent@example.invalid", "source": "Walk-in"})
    assert r.status_code == 200, r.text
    d = r.json()
    if d["id"] not in CREATED["applicants"]:
        CREATED["applicants"].append(d["id"])
    return d


# ---------------- CRM: dashboard, list, 360, create, duplicate
class TestCrmBasics:
    def test_dashboard(self, admin):
        r = admin.get(f"{BASE_URL}/api/crm/dashboard")
        assert r.status_code == 200, r.text
        assert isinstance(r.json(), dict)

    def test_list_and_filters(self, admin, grade8):
        r = admin.get(f"{BASE_URL}/api/crm/applicants")
        assert r.status_code == 200
        d = r.json()
        assert len(d["applicants"]) >= 20 and "stages" in d
        r2 = admin.get(f"{BASE_URL}/api/crm/applicants", params={"grade_id": grade8})
        assert all(a["grade_id"] == grade8 for a in r2.json()["applicants"])
        r3 = admin.get(f"{BASE_URL}/api/crm/applicants", params={"stage": "enquiry"})
        assert all(a["stage"] == "enquiry" for a in r3.json()["applicants"])
        assert all("doc_token" not in a for a in d["applicants"])

    def test_create_duplicate_merge_and_360(self, admin, grade8):
        ph = _phone()
        a = _new(admin, grade8, name="TEST_Dup Child", phone=ph)
        assert a["duplicate"] in (False, 0)
        b = _new(admin, grade8, name="TEST_Dup Child", phone=ph)
        assert b["duplicate"] and b["id"] == a["id"]
        r = admin.get(f"{BASE_URL}/api/crm/applicants/{a['id']}")
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d["timeline"], list) and len(d["timeline"]) >= 1
        assert "_id" not in d

    def test_import_csv(self, admin):
        n = uuid.uuid4().hex[:5]
        csv = f"student_name,parent_name,phone,grade\nTEST_Csv {n},TEST_P,{_phone()},Class 8\nbad,row,,Class 99\n"
        r = admin.post(f"{BASE_URL}/api/crm/applicants/import", files={"file": ("x.csv", csv, "text/csv")})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["created"] == 1 and len(d["errors"]) == 1
        for a in DB.applicants.find({"tenant_id": TID, "student.name": f"TEST_Csv {n}"}):
            CREATED["applicants"].append(a["id"])

    def test_notes_followup_assign_reason(self, admin, grade8):
        a = _new(admin, grade8)
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/notes", json={"text": "TEST_note"}).status_code == 200
        r = admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/followups", json={"due_at": (date.today() + timedelta(days=1)).isoformat() + "T10:00", "note": "TEST_call"})
        assert r.status_code == 200 and r.json()["done"] is False
        cs = admin.get(f"{BASE_URL}/api/crm/applicants/{a['id']}").json()["counsellors"]
        uid = cs[0]["user_id"]
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/assign", json={"user_id": uid, "reason": ""}).status_code == 422
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/assign", json={"user_id": uid, "reason": "TEST reassign"}).status_code == 200

    def test_stage_entry_criteria(self, admin, grade8):
        a = _new(admin, grade8)
        r = admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/stage", json={"to": "docs"})
        assert r.status_code == 400 and "document" in r.text.lower()
        for st in ("payment_received", "student_created"):
            assert admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/stage", json={"to": st}).status_code == 400
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/stage", json={"to": "lost"}).status_code == 400
        d = admin.get(f"{BASE_URL}/api/crm/applicants/{a['id']}").json()
        doc = d["documents"][0]["name"]
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/documents", json={"name": doc, "status": "Rejected"}).status_code == 400

    def test_waitlisted_gets_pos(self, admin, grade8):
        a = _new(admin, grade8)
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/interview", json={"date": date.today().isoformat(), "time": "10:00"}).status_code == 200
        r = admin.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/interview/result", json={"result": "Waitlisted", "scores": {}})
        assert r.status_code == 200 and r.json()["waitlist_pos"] >= 1


# ---------------- CRM full lifecycle → student + adoption → adopt
class TestLifecycle:
    st = {}

    def test_01_docs_interview_offer(self, admin, grade8):
        a = _new(admin, grade8)
        aid = a["id"]
        self.st["aid"] = aid
        d = admin.get(f"{BASE_URL}/api/crm/applicants/{aid}").json()
        for doc in d["documents"]:
            if doc["mandatory"]:
                assert admin.post(f"{BASE_URL}/api/crm/applicants/{aid}/documents", json={"name": doc["name"], "status": "Received"}).status_code == 200
        d = admin.get(f"{BASE_URL}/api/crm/applicants/{aid}").json()
        assert d["stage"] == "docs", d["stage"]
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{aid}/offer").status_code == 400
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{aid}/interview", json={"date": date.today().isoformat(), "time": "11:00", "panel": ["TEST"]}).status_code == 200
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{aid}/interview/result", json={"result": "Selected", "scores": {"x": 8}}).status_code == 200
        r = admin.post(f"{BASE_URL}/api/crm/applicants/{aid}/offer")
        assert r.status_code == 200, r.text
        self.st["offer_token"] = r.json()["token"]
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{aid}/offer/send").status_code == 200
        assert admin.get(f"{BASE_URL}/api/crm/applicants/{aid}").json()["stage"] == "offer_sent"

    def test_02_public_offer_accept(self):
        t = self.st["offer_token"]
        r = requests.get(f"{BASE_URL}/api/public/crm/offer/{t}")
        assert r.status_code == 200 and r.json()["offer"]["status"] == "Sent"
        assert requests.post(f"{BASE_URL}/api/public/crm/offer/{t}/respond", json={"accept": False}).status_code == 400
        r = requests.post(f"{BASE_URL}/api/public/crm/offer/{t}/respond", json={"accept": True})
        assert r.status_code == 200 and r.json()["payment_token"]
        self.st["pay_token"] = r.json()["payment_token"]

    def test_03_public_pay(self):
        t = self.st["pay_token"]
        r = requests.get(f"{BASE_URL}/api/public/crm/pay/{t}")
        assert r.status_code == 200
        d = r.json()
        assert d["online"] is False and d["status"] == "Pending"
        self.st["amount"] = d["amount"]
        r2 = requests.post(f"{BASE_URL}/api/public/crm/pay/{t}/order")
        assert r2.status_code == 400 and "not enabled" in r2.text

    def test_04_manual_payment_partial_dup_full(self, accounts, admin):
        aid, amt = self.st["aid"], self.st["amount"]
        assert amt > 0, "admission fee amount is 0"
        ref = "TESTUTR" + uuid.uuid4().hex[:6]
        assert accounts.post(f"{BASE_URL}/api/crm/applicants/{aid}/payment/manual", json={"mode": "UPI", "amount": 10, "reference": ref}).status_code == 400
        r = accounts.post(f"{BASE_URL}/api/crm/applicants/{aid}/payment/manual", json={"mode": "Bank transfer", "amount": 1000, "reference": ref})
        assert r.status_code == 200 and r.json()["status"] == "Partial"
        d = admin.get(f"{BASE_URL}/api/crm/applicants/{aid}").json()
        assert not d.get("student_id") and d["stage"] == "payment_link"
        assert accounts.post(f"{BASE_URL}/api/crm/applicants/{aid}/payment/manual", json={"mode": "Bank transfer", "amount": 5, "reference": ref}).status_code == 400
        r = accounts.post(f"{BASE_URL}/api/crm/applicants/{aid}/payment/manual", json={"mode": "Cheque/DD", "amount": amt - 1000, "reference": ref + "C"})
        assert r.status_code == 200 and r.json()["status"] == "Completed"
        d = admin.get(f"{BASE_URL}/api/crm/applicants/{aid}").json()
        assert d["stage"] == "student_created" and d["student_id"] and d["admission_no"]
        CREATED["students"].append(d["student_id"])
        s = DB.students.find_one({"tenant_id": TID, "id": d["student_id"]})
        assert s["status"] == "Onboarding" and s["admission_no"] == d["admission_no"]
        ad = DB.adoptions.find_one({"tenant_id": TID, "student_id": d["student_id"]})
        assert ad and ad["stage"] == "created"
        CREATED["adoptions"].append(ad["id"])
        self.st["adp"] = ad["id"]
        self.st["sid"] = d["student_id"]
        assert admin.post(f"{BASE_URL}/api/crm/applicants/{aid}/stage", json={"to": "lost", "note": "x"}).status_code == 400

    def test_05_adoption_flow(self, admin):
        adp = self.st["adp"]
        r = admin.get(f"{BASE_URL}/api/adoption")
        assert r.status_code == 200 and any(x["id"] == adp for x in r.json()["adoptions"])
        d = admin.get(f"{BASE_URL}/api/adoption/{adp}").json()
        assert admin.post(f"{BASE_URL}/api/adoption/{adp}/adopt").status_code == 400
        for i, doc in enumerate(d["documents"]):
            assert admin.post(f"{BASE_URL}/api/adoption/{adp}/documents", json={"name": doc["name"], "original": "Verified" if i % 2 == 0 else "Not required"}).status_code == 200
        assert admin.get(f"{BASE_URL}/api/adoption/{adp}").json()["stage"] == "docs"
        r = admin.post(f"{BASE_URL}/api/adoption/{adp}/fee-plan", json={"plan": "Quarterly"})
        assert r.status_code == 200, r.text
        assert len(r.json()["schedule"]) >= 1
        r = admin.post(f"{BASE_URL}/api/adoption/{adp}/placement", json={})
        assert r.status_code == 200, r.text
        pl = r.json()
        assert pl["section_id"] and pl["house"] and pl["roll_no"] >= 1
        cl = [{"item": c["item"], "done": True} for c in d["orientation"]["checklist"]]
        r = admin.post(f"{BASE_URL}/api/adoption/{adp}/orientation", json={"attended": True, "checklist": cl})
        assert r.status_code == 200
        assert admin.get(f"{BASE_URL}/api/adoption/{adp}").json()["stage"] == "orientation"
        r = admin.post(f"{BASE_URL}/api/adoption/{adp}/adopt")
        assert r.status_code == 200, r.text
        s = DB.students.find_one({"tenant_id": TID, "id": self.st["sid"]})
        assert s["status"] == "Active" and s["current"]["section_id"] == pl["section_id"]
        # revert to not pollute active rosters during other tests
        DB.students.update_one({"id": s["id"]}, {"$set": {"status": "TEST_Inactive"}})

    def test_06_bulk_and_reports(self, admin):
        r = admin.post(f"{BASE_URL}/api/adoption/bulk", json={"ids": [self.st["adp"]], "to": "onboarded"})
        assert r.status_code == 200 and r.json()["moved"] == 0 and len(r.json()["skipped"]) == 1
        r = admin.get(f"{BASE_URL}/api/adoption-reports")
        assert r.status_code == 200 and r.json()["total"] >= 1


# ---------------- public forms
class TestPublicForms:
    def test_form_get_submit(self, grade8):
        f = DB.lead_forms.find_one({"tenant_id": TID, "active": True, "fields.required": True})
        r = requests.get(f"{BASE_URL}/api/public/crm/forms/{f['slug']}")
        assert r.status_code == 200
        body = {"student_name": "TEST_Form Kid", "dob": "2014-01-01", "grade_id": grade8, "parent_name": "TEST_FP", "phone": _phone(), "email": "tp@example.invalid", "custom": {}}
        r = requests.post(f"{BASE_URL}/api/public/crm/forms/{f['slug']}/submit", json=body)
        assert r.status_code == 400 and "required" in r.text
        body["custom"] = {k["key"]: "TEST" for k in f["fields"]}
        r = requests.post(f"{BASE_URL}/api/public/crm/forms/{f['slug']}/submit", json=body)
        assert r.status_code == 200 and r.json()["app_no"], r.text
        a = DB.applicants.find_one({"tenant_id": TID, "app_no": r.json()["app_no"]})
        CREATED["applicants"].append(a["id"])
        n0 = DB.applicants.count_documents({"tenant_id": TID})
        r = requests.post(f"{BASE_URL}/api/public/crm/forms/{f['slug']}/submit", json={**body, "phone": _phone(), "website": "spam"})
        assert r.status_code == 200 and DB.applicants.count_documents({"tenant_id": TID}) == n0

    def test_inactive_form_404(self):
        f = DB.lead_forms.find_one({"tenant_id": TID, "active": False})
        assert requests.get(f"{BASE_URL}/api/public/crm/forms/{f['slug']}").status_code == 404

    def test_public_docs(self, admin, grade8):
        a = _new(admin, grade8)
        tok = DB.applicants.find_one({"id": a["id"]})["doc_token"]
        r = requests.get(f"{BASE_URL}/api/public/crm/docs/{tok}")
        assert r.status_code == 200 and len(r.json()["documents"]) >= 1
        name = r.json()["documents"][0]["name"]
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
        r = requests.post(f"{BASE_URL}/api/public/crm/docs/{tok}/upload", params={"name": name}, files={"file": ("a.png", png, "image/png")})
        assert r.status_code == 200, r.text
        assert requests.get(f"{BASE_URL}/api/public/crm/docs/{tok}").json()["documents"][0]["status"] == "Received"


# ---------------- role access
class TestRoles:
    def test_counsellor_only_own(self):
        s = login("counsellor@greenfield.demo")
        uid = s.get(f"{BASE_URL}/api/auth/me").json().get("user_id") or s.get(f"{BASE_URL}/api/me").json().get("user_id")
        rows = s.get(f"{BASE_URL}/api/crm/applicants").json()["applicants"]
        assert rows and all(a["counsellor_id"] == uid for a in rows)

    def test_coordinator_docs_no_assign(self, admin, grade8):
        a = _new(admin, grade8)
        c = login("coordinator@greenfield.demo")
        d = c.get(f"{BASE_URL}/api/crm/applicants/{a['id']}").json()
        assert c.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/documents", json={"name": d["documents"][0]["name"], "status": "Received"}).status_code == 200
        assert c.post(f"{BASE_URL}/api/crm/applicants/{a['id']}/assign", json={"user_id": d["counsellors"][0]["user_id"], "reason": "TEST x"}).status_code == 403

    def test_accounts_analytics(self, accounts):
        assert accounts.get(f"{BASE_URL}/api/crm/analytics").status_code == 200
        assert accounts.get(f"{BASE_URL}/api/crm/analytics/export").status_code == 200

    @pytest.mark.parametrize("email", ["teacher@greenfield.demo", "parent@greenfield.demo"])
    def test_403(self, email):
        s = login(email)
        assert s.get(f"{BASE_URL}/api/crm/applicants").status_code == 403
        assert s.get(f"{BASE_URL}/api/crm/dashboard").status_code == 403


# ---------------- Meals
class TestMeals:
    def test_settings_menu(self, admin):
        assert admin.get(f"{BASE_URL}/api/meals/settings").status_code == 200
        k = login("kitchen@greenfield.demo")
        r = k.get(f"{BASE_URL}/api/meals/menu")
        assert r.status_code == 200
        assert k.put(f"{BASE_URL}/api/meals/settings", json={}).status_code in (403, 422)
        assert login("teacher@greenfield.demo").put(f"{BASE_URL}/api/meals/menu", json={"week_start": "2026-01-05", "days": {}}).status_code == 403

    def test_log_get_and_save(self):
        t = login("teacher@greenfield.demo")
        tu = DB.users.find_one({"email": "teacher@greenfield.demo"})
        sec = DB.sections.find_one({"tenant_id": TID, "class_teacher_id": tu["user_id"]})
        other = DB.sections.find_one({"tenant_id": TID, "id": {"$ne": sec["id"]}})
        r = t.get(f"{BASE_URL}/api/meals/log", params={"section_id": sec["id"]})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["students"] and all(x["status"] in d["statuses"] for x in d["students"])
        assert all("allergen_clash" in x and "badges" in x for x in d["students"])
        assert t.get(f"{BASE_URL}/api/meals/log", params={"section_id": other["id"]}).status_code == 403
        fut = (date.today() + timedelta(days=2)).isoformat()
        tgt = next((x for x in d["students"] if not x["logged"]), d["students"][0])
        row = {"student_id": tgt["student_id"], "status": tgt["status"]}
        if not tgt["logged"]:
            CREATED.setdefault("meal_logs", []).append({"date": d["date"], "slot": d["slot"], "student_id": tgt["student_id"]})
        assert t.post(f"{BASE_URL}/api/meals/log", json={"section_id": sec["id"], "date": fut, "slot": d["slot"], "rows": [row]}).status_code == 400
        r = t.post(f"{BASE_URL}/api/meals/log", json={"section_id": sec["id"], "date": d["date"], "slot": d["slot"], "rows": [row]})
        assert r.status_code == 200 and r.json()["saved"] == 1

    def test_parent_child_dietary_optout_note(self):
        p = login("parent@greenfield.demo")
        kid = DB.students.find_one({"tenant_id": TID, "name": "Myra Mehta"})
        r = p.get(f"{BASE_URL}/api/meals/child/{kid['id']}")
        assert r.status_code == 200
        d = r.json()
        for k in ("menu", "logs", "week", "month", "alerts"):
            assert k in d
        diet = kid.get("dietary") or {}
        body = {"preference": diet.get("preference") or "", "allergies": diet.get("allergies", []), "intolerances": diet.get("intolerances", []),
                "other": diet.get("other", ""), "medical": diet.get("medical", ""), "instructions": diet.get("instructions", "")}
        assert p.put(f"{BASE_URL}/api/meals/dietary/{kid['id']}", json=body).status_code == 200
        assert p.post(f"{BASE_URL}/api/meals/child/{kid['id']}/optout", json={"date": date.today().isoformat()}).status_code == 400
        r = p.post(f"{BASE_URL}/api/meals/child/{kid['id']}/optout", json={"date": (date.today() + timedelta(days=3)).isoformat(), "reason": "TEST_"})
        assert r.status_code == 200
        CREATED["optouts"].append(r.json()["id"])
        r = p.post(f"{BASE_URL}/api/meals/child/{kid['id']}/note", json={"text": "TEST_note meal"})
        assert r.status_code == 200
        CREATED["notes"].append(r.json()["id"])
        other = DB.students.find_one({"tenant_id": TID, "parent_user_ids": {"$ne": DB.users.find_one({"email": "parent@greenfield.demo"})["user_id"]}, "status": "Active"})
        assert p.get(f"{BASE_URL}/api/meals/child/{other['id']}").status_code in (403, 404)

    def test_dashboard_reports_roles(self):
        k = login("kitchen@greenfield.demo")
        for u in ("dashboard", "reports/daily", "reports/monthly", "reports/allergy-compliance"):
            r = k.get(f"{BASE_URL}/api/meals/{u}")
            assert r.status_code == 200, f"{u}: {r.status_code} {r.text[:200]}"
        assert login("teacher@greenfield.demo").get(f"{BASE_URL}/api/meals/dashboard").status_code == 403
