"""Builds the downloadable platform PRD (HTML -> PDF via headless Chrome)."""
import base64
import html
import subprocess
from datetime import date
from pathlib import Path

SHOTS = Path("/app/memory/prd_shots")
OUT = Path("/app/frontend/public/docs/Biglyp-ERP-PRD.pdf")


def img(name, caption):
    p = SHOTS / name
    if not p.exists():
        return ""
    b = base64.b64encode(p.read_bytes()).decode()
    return f'<figure><img src="data:image/jpeg;base64,{b}"/><figcaption>{html.escape(caption)}</figcaption></figure>'


def ul(items):
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def flow(steps):
    return '<div class="flow">' + '<span class="arr">→</span>'.join(f"<span>{html.escape(s)}</span>" for s in steps) + "</div>"


def table(head, rows):
    h = "".join(f"<th>{c}</th>" for c in head)
    r = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{h}</tr></thead><tbody>{r}</tbody></table>"


MODULES = [
    ("1. Institution setup & Biglyp Ops", "Configure the institution once; every module reads from it.", [
        "Tenants for School, College/University and Coaching institutes, branded as <b>School ERP</b> or <b>Institute ERP</b>",
        "Campuses, academic years, grades / programmes, sections, subjects, teacher mapping, houses",
        "Branding (logo, colours, motto), users & roles, audit logs, Biglyp Ops console for multi-tenant management",
    ], [("03_admin_dashboard.jpeg", "School admin home: KPIs, attendance trend, AI data assistant, Product guide")]),
    ("2. Admission CRM (Part A)", "Every enquiry stays in the CRM until payment completes.", [
        "<b>Lead capture</b>: drag-and-drop lead form builder (fixed + custom fields, required/optional, re-order), share by link, iframe or QR; walk-in, CSV import and referral/partner leads; automatic source tagging; duplicate detection on phone + student name; SMS/email/WhatsApp acknowledgement",
        "<b>Assignment</b>: round-robin, grade-based, source-based or capacity-based; manual re-assignment with reason; follow-ups with reminders; open / due / overdue dashboards",
        "<b>Applicant 360</b>: student, parents, siblings, previous school, academic history, tags, notes, photo and a full timeline",
        "<b>12-stage pipeline</b> (configured by Biglyp Ops): Enquiry → Counsellor Assigned → Application Submitted → Docs Uploaded → Interview Scheduled → Interview Done → Offer Generated → Offer Sent → Offer Accepted → Payment Link Sent → Payment Received → Student Created; entry rules, SLA days, alerts; Kanban, list and table views with filters",
        "<b>Documents</b>: grade-wise checklist; parents upload via a no-login link; Received / Verified / Rejected with remarks; reminders",
        "<b>Interviews</b>: panel, mode, venue/link, invitations, grade-wise evaluation, Selected / Waitlisted / Not Selected, waitlist position and auto-offer on vacancy",
        "<b>Offers</b>: branded offer letter auto-filled with fees; accept/decline links; decline reason; expiry, reminders and auto-withdrawal",
        "<b>Payments</b>: payment link tied to the Application ID; online gateway (Razorpay), bank transfer with UTR, cheque/DD; Pending / Partial / Completed / Failed / Expired",
        "<b>Analytics</b>: funnel, source and counsellor performance, response and cycle time, seat fill, year-on-year; CSV / PDF export",
    ], [("06_crm_dashboard.jpeg", "Lead dashboard: open leads, follow-ups, SLA breaches, pipeline"),
        ("07_crm_applicants.jpeg", "All applicants – Kanban by stage with filters"),
        ("08_applicant_360.jpeg", "Applicant 360 – stage bar, documents, interview, offer, payment, timeline"),
        ("09_lead_forms.jpeg", "Lead forms builder with link, embed code and QR"),
        ("19_interviews.jpeg", "Interview calendar"),
        ("10_crm_reports.jpeg", "Admission reports – funnel, sources, counsellors, seat fill")]),
    ("3. Student Adoption (Part B)", "Starts automatically the moment a Student Master record is created.", [
        "Stages: Student Created → Docs Re-verified → Fee Plan Confirmed → Section + House Assigned → Orientation Complete → Fully Onboarded; SLAs, overdue flags, bulk moves",
        "Documents carried over from CRM plus originals (TC, medical fitness, migration) verified against copies",
        "Fee plan (Annual / Semester / Quarterly / Monthly) from Fee setup generates the instalment schedule",
        "Rule-based section (capacity, gender balance, siblings), balanced house, electives, roll number",
        "Orientation sessions, invites, attendance and kit checklist (uniform, books, ID card, transport, locker)",
        "Profile completion score with parent nudges; lateral-entry gap assessment and catch-up plan",
        "One-click <b>Adopt</b>: student becomes Active in timetable, attendance, gradebook, library, transport and meals; welcome message sent",
    ], [("11_adoption.jpeg", "Student Adoption board"), ("12_adoption_detail.jpeg", "Adoption detail – fee plan, placement, orientation, adopt")]),
    ("4. Student Master & academics", "One student ID across every year.", [
        "Student 360: enrolments, previous-school records, guardians, documents, health, attendance and results",
        "Daily and period-wise attendance with automatic leave application; parent alerts for absence and late arrival",
        "Timetable, homework, student diary, syllabus, datesheets and admit cards, online classes",
        "Exams & marks entry, weighted grading, ranks, AI-assisted teacher remarks, report-card publishing",
        "<b>Year-on-year report cards</b>: subject and exam-wise marks, teacher remarks, class rank, yearly attendance, progress charts, the current year shown as 'in progress', print / PDF",
    ], [("04_students.jpeg", "Student Master list – onboarding vs active"), ("16_report_cards.jpeg", "Report cards management")]),
    ("5. Health records", "Health room for staff, read-only health view for families.", [
        "Check-ups with height, weight and BMI charts; allergies (parents can report); vaccinations; medicines given at school",
        "Sick-room visits logged only by nurse, admin and principal; parents get an in-app alert, email and SMS",
        "Food allergies feed straight into Meals dietary badges",
    ], [("17_health.jpeg", "Health room")]),
    ("6. Meals Tracker (Part C)", "What was served, what was eaten, and who must avoid what.", [
        "Settings: meal slots, school / tiffin / hybrid, serving days, grade-group plans, allergen list, opt-out cutoff",
        "Weekly menu planner with veg / non-veg / egg and allergen tags, copy last week, publish to parents",
        "Daily logging: present students default to Eaten-full, mark exceptions (partial / skipped / absent), bulk mark a section, tiffin tracking, notes; red allergy badges and allergen-clash warnings",
        "Dietary profiles: veg / non-veg / egg / vegan / Jain, allergies and intolerances, special instructions; parents can update at any time",
        "Parent view: today's and this week's menu, child's log, weekly / monthly intake, skip-pattern alerts (e.g. skipped lunch 3 days), opt-outs and notes to the teacher",
        "Dashboard and reports: consumption by grade / section, waste (partial + skipped), low-intake alerts, kitchen counts, allergy compliance; CSV export",
    ], [("13_meals_today.jpeg", "Today's meals – logging with allergy badges"), ("14_meals_menu.jpeg", "Weekly menu planner"),
        ("15_meals_dashboard.jpeg", "Meals dashboard"), ("22_parent_meals.jpeg", "Parent meals view")]),
    ("7. Communication & services", "Everything else a campus runs on.", [
        "Circulars, principal's / director's desk, achievements, helpdesk tickets, notifications (in-app, email, SMS, WhatsApp)",
        "Leave requests with approval flow, staff attendance",
        "Library, transport, documents & forms, certificates",
        "Coaching: courses, batches with timing, teacher, seat limit, roster and attendance",
        "AI data assistant: staff ask plain-English questions and get answers from live records",
    ], []),
]

PORTALS = [
    ("Admin / Principal", "Institution dashboard, all modules, settings, reports", "03_admin_dashboard.jpeg"),
    ("Teacher", "My sections, attendance pending, subject classes, leave approvals, own-section meals", "20_teacher_dashboard.jpeg"),
    ("Parent", "Children switcher, attendance ring, timetable, results, health, meals, leave, notifications", "21_parent_dashboard.jpeg"),
    ("College student", "Institute ERP student portal with a university-student persona", "25_college_student_dashboard.jpeg"),
    ("Coaching aspirant", "My batches with an exam-aspirant persona", "27_coaching_student_dashboard.jpeg"),
]

FLOWS = [
    ("Admission to active student", ["Lead form / walk-in / CSV", "Applicant in CRM", "Counsellor assigned", "Docs + interview", "Offer accepted", "Payment link", "Payment Completed", "Student Master created", "Adoption starts", "Adopt → Active"]),
    ("Parent document upload", ["Counsellor sends link", "Parent opens without login", "Uploads files", "Status Received", "Coordinator verifies / rejects with remarks"]),
    ("Offer & payment", ["Offer generated with fees", "Sent by email / WhatsApp", "Parent accepts", "Payment link auto-created", "Gateway / UTR / cheque recorded", "Completed → admission number"]),
    ("Daily meals", ["Kitchen publishes menu", "Teacher / kitchen logs section", "Allergy clashes flagged", "Parent sees log + summary", "Skip-pattern alert"]),
    ("Sick-room visit", ["Nurse logs visit", "Medicine recorded", "Parent alert: in-app + email + SMS", "Visible on family health view"]),
    ("Report card", ["Marks entered per exam", "Grades + rank computed", "Teacher remarks", "Published", "Parent / student view year-on-year + PDF"]),
]

ROLES = [
    ("Admission Head", "Full Admission CRM + Student Adoption"),
    ("Counsellor", "Own leads, from enquiry to offer"),
    ("Admission Coordinator", "Documents and orientation"),
    ("Accountant", "Fee setup, payments and fee-plan stages"),
    ("Class Teacher", "Section handover, own-section attendance and meals"),
    ("Kitchen Staff", "Menu, meal logging, meals dashboard"),
    ("Nurse / Health officer", "Health room, sick-room visits, medicines"),
    ("Parent / Student", "Own child / own records only"),
    ("Biglyp Ops", "Pipeline stage configuration, tenants, platform console"),
]


def build():
    body = [f"""
<section class="cover">
  <div class="brand">biglyp <small>ERP</small></div>
  <h1>Product Requirements Document</h1>
  <p class="sub">Complete platform – School ERP &amp; Institute ERP (College / University, Coaching)</p>
  <p class="meta">Version {date.today():%d %b %Y} · Admission CRM · Student Adoption · Meals · Academics · Health · Portals</p>
  {img('01_landing.jpeg', 'Public website (Playful theme)')}
</section>
<section><h2>1. Product overview</h2>
<p>Biglyp ERP is a multi-tenant education management platform. One student record is shared by every module: admissions, academics, health, meals, transport and the family portals. Institutions pick their type at login. Schools see <b>School ERP</b>; colleges, universities and coaching institutes see <b>Institute ERP</b>.</p>
<h3>Core principles</h3>{ul([
    "<b>Single source of truth</b>: one Student Master record per learner, enriched module by module",
    "<b>Payment-gated enrolment</b>: an applicant becomes a student only when admission payment is Completed",
    "<b>Role-scoped access</b>: every user sees only what their role allows; parents see only their own child",
    "<b>Tenant isolation</b>: each institution's data is fully isolated; every change is audit-logged",
    "<b>Two themes</b>: Classic and Playful (switch at the top of every screen during evaluation)"])}
<h3>Login</h3>{img('02_login.jpeg', 'Unified login – institution type, staff or family, Google or email')}
</section>"""]
    body.append('<section><h2>2. Portals & personas</h2>' + table(["Portal", "What they see"], [(a, b) for a, b, _ in PORTALS]) + "".join(img(s, a) for a, _, s in PORTALS[1:]) + img("24_college_login.jpeg", "Institute ERP login – university persona") + img("26_coaching_login.jpeg", "Institute ERP login – coaching persona") + "</section>")
    body.append("<section><h2>3. Modules & sub-features</h2>")
    for title, lead, feats, shots in MODULES:
        body.append(f'<div class="mod"><h3>{title}</h3><p class="lead">{lead}</p>{ul(feats)}{"".join(img(s, c) for s, c in shots)}</div>')
    body.append("</section>")
    body.append("<section><h2>4. Key user flows</h2>" + "".join(f"<h3>{t}</h3>{flow(s)}" for t, s in FLOWS) + img("23_parent_report_history.jpeg", "Family dashboard – exams, leave requests and notifications") + "</section>")
    body.append("<section><h2>5. How modules connect</h2>" + ul([
        "Lead forms / CSV / walk-in → Admission CRM applicant (dedupe on phone + name)",
        "Fee setup → offer letter amounts → payment link → adoption fee plan and instalment schedule",
        "Payment Completed → Student Master record + admission number → Student Adoption record (automatic)",
        "Adopt → student activated in timetable, attendance, gradebook, library, transport and meals",
        "Health allergies → Meals dietary badges, allergen-clash warnings and the allergy-compliance report",
        "Attendance → parent alerts, report-card attendance and meals defaults (absent = no meal)",
        "Exams → report cards → year-on-year history and progress charts on the parent / student portal",
        "Every stage change, document, message and payment → applicant / adoption timeline and audit log"]) + "</section>")
    body.append("<section><h2>6. Roles & permissions</h2>" + table(["Role", "Access"], ROLES) + "</section>")
    body.append("<section><h2>7. Integrations & status</h2>" + table(["Integration", "Use", "Status"], [
        ("Razorpay", "Online admission fee payments", "Ready – needs live keys"),
        ("Email (Emergent-managed)", "Acknowledgements, offers, alerts", "Live"),
        ("SMS (Twilio)", "Parent alerts, reminders", "Needs keys"),
        ("WhatsApp", "Acknowledgements, offers, reminders", "Logged only – provider pending"),
        ("Gemini (LLM)", "AI data assistant, teacher remarks", "Live"),
        ("Object storage", "Documents, photos, uploads", "Live")]) + "</section>")
    css = """
    @page { size: A4; margin: 16mm 14mm; }
    body { font-family: 'Nunito','Segoe UI',Arial,sans-serif; color:#1f2a4d; font-size:10.5pt; line-height:1.5; }
    h1,h2,h3 { font-family:'Fredoka','Segoe UI',Arial,sans-serif; color:#2d3e6e; }
    h1 { font-size:30pt; margin:6mm 0 2mm; } h2 { font-size:18pt; border-bottom:3px solid #4766c0; padding-bottom:2mm; margin-top:0; }
    h3 { font-size:13pt; margin:6mm 0 2mm; color:#3b55a6; }
    section { page-break-before: always; } section.cover { page-break-before: auto; }
    .brand { font-size:28pt; font-weight:800; color:#4766c0; } .brand small { font-size:10pt; letter-spacing:3px; color:#2d3e6e; }
    .sub { font-size:14pt; color:#3b55a6; margin:0; } .meta { color:#6b7280; font-size:9.5pt; }
    .lead { color:#4b5563; font-style:italic; margin:0 0 2mm; }
    ul { margin:0 0 3mm; padding-left:5mm; } li { margin-bottom:1.2mm; }
    figure { margin:4mm 0; page-break-inside: avoid; } figure img { width:100%; border:1px solid #dfe6f8; border-radius:8px; }
    figcaption { font-size:8.5pt; color:#6b7280; text-align:center; margin-top:1mm; }
    table { width:100%; border-collapse:collapse; margin:3mm 0; font-size:9.5pt; } th { background:#4766c0; color:#fff; text-align:left; padding:2mm; }
    td { border-bottom:1px solid #dfe6f8; padding:2mm; vertical-align:top; } tr:nth-child(even) td { background:#f4f7fd; }
    .flow { display:flex; flex-wrap:wrap; gap:1.5mm; align-items:center; margin-bottom:2mm; }
    .flow span { background:#eef2fc; border:1px solid #c3d0f1; border-radius:20px; padding:1mm 3mm; font-size:9pt; }
    .flow span.arr { background:none; border:none; color:#4766c0; font-weight:700; padding:0; }
    .mod { page-break-inside: auto; }
    """
    doc = f"<!doctype html><html><head><meta charset='utf-8'><title>Biglyp ERP – PRD</title><style>{css}</style></head><body>{''.join(body)}</body></html>"
    src = Path("/tmp/biglyp_prd.html")
    src.write_text(doc)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={OUT}", str(src)], check=True, capture_output=True, timeout=120)
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    build()
