# BiglypEnroll ERP — PRD

## Original problem statement
"sharing you the prompt for biglyp ERP prompt , make the robust web platform and web app" — with attached spec `BiglypEnroll_ERP_Prompt.md` (AI-powered multi-tenant Education Institute Management ERP by Biglyp / 360EDFIN Technologies; 30 sections covering tenancy, onboarding, admissions, SIS, fees, academics, attendance, portals, analytics, career, alumni, coaching, higher-ed, security, integrations, acceptance tests). Later: "for colour/ web design, take inspiration from http://biglyp.com".

## User choices
- V1 modules: Institution setup, students & admissions; Attendance & leave; Exams, marks & report cards; Parent, student & teacher portals
- Fee module excluded (client has its own; integrate later)
- Login: Emergent Google sign-in + email/password
- AI: Claude Opus 4.6 (Emergent LLM key)
- SMS/email notifications: logged in-app only (not sent)
- Design: biglyp.com palette (navy #1e1b4b, indigo #4f46e5, yellow highlight), Plus Jakarta Sans + Outfit

## Architecture
- FastAPI (`/app/backend`): core.py (auth helpers, Principal, PERMS RBAC, tenant-scoped Repo, student visibility scopes, audit, notify), ai.py (Claude streaming), routes/{auth, platform, config, admissions, students, attendance, exams, dashboard}.py, seed.py (demo tenants)
- MongoDB collections: tenants, users, user_sessions, login_attempts, counters, campuses, academic_years, grades, sections, subjects, assignments, leads, students, attendance, leaves, exams, marks, report_cards, notifications, audit_logs
- React (`/app/frontend`): SWR data hooks (lib/api.js), AuthContext, AppShell with role-based nav, pages per module
- Auth: JWT access/refresh httpOnly cookies (password) or Emergent session_token (Google); Google only for pre-registered emails. Roles composable per user; platform_role super_admin separate from tenant roles

## Personas
Biglyp Ops super admin · Institution admin · Principal · Admission staff · Teacher / class teacher · Parent (multi-child) · Student

## Implemented (2026-10-20)
- Landing page + unified login with role routing
- Biglyp Ops: tenant list, onboarding, KYC verify, go-live checklist with override reason
- Institution setup: profile, threshold, campuses, academic years, grades, sections, subjects, teacher mapping
- Admissions: kanban pipeline with SLA delay, enquiry form, duplicate detection, applicant 360 (docs, timeline, scores/composite, remarks, comms, siblings), AI lead score, waitlist auto-offer on withdrawal, enrolment → student ID, section, parent account, onboarding checklist, seat matrix
- SIS: student list, 360 profile (timeline, onboarding, personal w/ restricted medical, year-wise history + monthly attendance, previous-school records with source/verification, comms trail), transfer certificate, bulk promotion (promoted/compartment/detained, history preserved)
- Attendance: class-teacher marking grid, leave auto-applied, absent/late parent alerts (logged), YTD summary, chronic absentee alerts
- Leave: parent apply, class teacher/admin approve/reject → attendance "Leave"
- Exams: create, lock/unlock, marks entry per assigned subject with validation
- Report cards: CBSE/ICSE generation (weighted %, grades, CGPA, rank, attendance), AI remark (Claude), publish → parent portal, printable sheet, missing-marks warning
- Dashboards: admin (stats, trend, funnel, results, AI NL query streaming), teacher, parent/student (child selector, attendance strip, report cards, leaves, notifications)
- Users & roles, notifications log, audit trail
- Security fixes after test round 1: lockout keyed by email, regex escaping, class-teacher-only attendance/leave, status enum, config validation, atomic counters

## Implemented (2026-10-20, round 2)
- Twilio SMS sending wired (TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN / TWILIO_FROM in backend/.env); keys not provided yet → SMS logged only, status banner on Logs page; email deferred (logged only)
- Timetable: editable days/periods structure, per-section weekly grid with clash detection, activities, rooms, teacher "My week", substitutions with free-teacher suggestions + in-app notice, read-only parent/student view
- Login page: School admin/staff and Parent/Student tabs with pre-filled demo credentials (user request)
- Parent/student dashboard: today's timetable with Now badge, subject-wise performance chart + teacher remark, student profile, onboarding checklist (parent), monthly attendance, plus existing attendance strip, report cards, exams, leaves, per-child notifications
- Landing hero redesigned with Indian classroom photo + generated boy/girl students photo
- Compact, sharper density across the app (smaller paddings, radius, sidebar)
- 4 extra demo teachers; seeded timetable complete for all sections

## Backlog
- P0: Fee module integration with client's existing system; real SMS/email/WhatsApp sending
- P1: Timetable & substitutions, homework/assignments, Principal's desk, bulk CSV import, custom form builder, admission workflow builder, period-wise attendance, document upload (object storage) + AI document verification
- P2: Health records, activities/achievements/Hall of Fame, library, transport/hostel, career guidance, alumni, coaching batches/test series, college credits/placements, custom report builder, MFA, PWA

## Next tasks
- Decide fee integration contract; add messaging provider; timetable module

## 2026-06 — Part 2: Academics, Datesheets, Admit Cards, Staff, Branding (built + tested)
- Board-wise grading incl IB (percentage + band) via core.grade_for/pass_mark; report cards wired
- Syllabus/curriculum (routes/syllabus.py): teachers/admins create units+topics, track status/progress; parents/students strictly view-only, scoped to their child's grade (grade_id widening fixed)
- Exam datesheets: editor lives inside each exam on Exams & Marks page (DatesheetDialog in Exams.jsx -> PUT /exams/{eid}/datesheet). Dedicated /app/datesheets page; parents/students see only their grade with per-student admit-card links
- Printable admit cards (/app/admit-card/:eid/:sid): photo, name, class+section, roll/admission no, exam, full datesheet table, institution logo+header, signature lines; print via .print-area/.no-print
- Staff attendance & leave (/app/staff-attendance, routes/staff.py): managers (institution_admin/principal/hr_staff/campus_admin) mark daily attendance + approve/reject leave (can't approve own); any staff applies leave; approval auto-marks On Leave. Bad dates -> 400
- Branding (/app/branding): institution_admin & campus_admin upload/replace logo (POST /branding/logo, <1MB, PNG/JPG/WEBP/GIF; SVG dropped for XSS safety). Logo stored as RELATIVE /api/files/{id} and resolved client-side via assetUrl() against REACT_APP_BACKEND_URL (fixes internal-host 403). Non-admins redirected from /app/branding
- Branding fix: browser title now "Biglyp ERP"; sidebar wordmark Biglyp; logo renders via assetUrl in AppShell/AdmitCard/CertificatePrint/LogoUploader
- Tested iteration_7: 7/7 logins, tenant isolation (apex can't see greenfield), no ObjectId leaks, all 6 flows pass; 3 backend fails fixed & re-verified (logo URL, syllabus widening, leave bad-date 400)
- Known low-pri remaining: syllabus _can_manage matches subject only (teacher sees status controls on non-taught subjects -> backend 403 toast); no datesheet draft/publish state; no staff leave withdraw; staff attendance defaults unmarked to "Present" in selects; campus_admin leave decisions not campus-scoped
- EXCLUDED by user: fees/payments of any kind

## 2026-10-20 — 44-point audit follow-up fixes
- Enrolment roll no = highest roll in section + 1 (no duplicates); re-admission closes the old active enrolment
- Period-wise attendance has its own section picker (teachers can mark subject sections they teach)
- Family dashboard online classes filtered to the child's section
- Health officer: lands on Students, can read attendance; period summary shows a friendly message on errors
- Online-class recording links must be https://
- Still open: configurable admission form (#2), coaching/college modes (#35-37); fees excluded by user

## 2026-10-21 — Admission form builder, Coaching mode, Birthdays
- Institution type (School/College/University/Coaching/Vocational) set by Biglyp Ops only (Configure dialog); admins can't change it
- Custom admission form: extra fields (text/number/date/dropdown/yes-no), reorder, required, show/hide; core fields locked. Editable in Setup and Biglyp Ops. Public form /apply/{CODE} (rate-limited), "Form link" button in Admissions, answers on applicant page
- Coaching mode (type = Coaching Institute only): courses, batches (days, time, teacher, seats, clash check), enrol new/existing students, batch attendance (absent alerts), parent "My batches". Seeded Apex demo data
- Birthdays: parent/student "Class birthdays" panel (next 30 days, day+month only); Happy Birthday pop-up for the birthday child (once per day); personalised email via Emergent-managed Resend (student email, else parent) through daily cron 07:00 IST (.emergent/crons.yml -> /api/cron/birthdays); admin POST /api/birthdays/send-today
- Not yet run through full automated testing: admission form + coaching round (testing stopped on credits)

## 2026-06 — Part 3 Phase 1: Daily Academics & Parent Comms (built + tested)
- Scope confirmed with user: build all Part 3 phases (Daily Academics & Parent Comms → Student Life → Facilities → HR & Forms → Insights); payments stay EXCLUDED; college-specific modules (placement/transcripts/affiliation) SKIPPED for now
- Homework/Assignments (routes/learning.py): teachers assign to own section+subject (403 otherwise); parents/students scoped list + submit (own child only, late-flag past due); evaluate (marks 0..max_marks, negatives rejected) or return-for-revision; close/reopen/delete by owner/admin
- Student Diary (routes/learning.py): categories (Homework summary/Class notes/Teacher remark/Behaviour/Reminder); teachers post to own classes; parents acknowledge own child only; invalid category/date → 400
- Circulars/Notices (routes/comms.py): admins target all/staff/parents/students/grade/section; teachers limited to own grade/section; mark-as-read; read_count admins-only; delete by admin or author (author_id); regex-escaped feed (/notifications/feed)
- Uploads (routes/uploads.py): POST /api/uploads (PDF/PNG/JPG/WEBP/GIF <5MB) → relative /api/files/{id}; serve_file auth-scopes non-logo files (401 logged-out, 403 cross-tenant); logos public; clearing logo soft-deletes old file
- Frontend: Homework.jsx/Diary.jsx/Circulars.jsx + shared Attachments.jsx; sidebar links in AppShell.jsx; teacher dropdowns scoped via cfg.assignments + user.user_id
- Demo data: scripts/seed_phase1.py (idempotent) → 22 homework, 127 submissions, 15 diary, 5 circulars, 220 notifications for Greenfield
- Tested: backend iteration 9 = 15/15 pass; frontend iteration 10 = 100% pass (teacher/admin/parent)
- Open (low-pri): PATCH /homework raw dict no validation; list_homework N+1; submit allowed for student outside homework section; uploads trust client content-type; parent cards don't show which child; diary subject dropdown not scoped; teacher-scope useMemo duplicated across 3 pages

## Next tasks (Part 3)
- Phase 2: Student Life (health, sports, library per Part 3 spec)
- Then: Facilities (transport/hostel, no fees) → HR & Forms → Insights

## 2026-06 — Part 4: Security, Library, Transport, Forms, Helpdesk, Profile hub (built + tested)
- Scope confirmed with user: build all 5 areas on the existing React+FastAPI+MongoDB stack as a full functional demo (user's production is Next.js/Cloudflare — this stands in as the demo). Payments stay EXCLUDED. College-specific modules skipped.
- Account security & login device management (auth.py + core.py): access & refresh JWTs now carry a session id (sid); current_principal checks login_sessions so a revoked session 401s immediately. GET /auth/sessions (device/ip/last-seen, current flagged), revoke one / revoke-others, change-password (policy: 8+ chars, upper/lower/digit; revokes other sessions). Existing lockout (5 fails→15min) and Google login preserved. Sessions list filters to last 7 days.
- Parent Forms & Certificate requests (forms.py): Bonafide/Character/Transfer/Authority/Bus-pass/Other. Parent/student request for own child; staff (forms:manage) approve→issue (document_url must be /api/files or https)→or reject. /app/forms page + profile Documents tab.
- Library (library.py): books CRUD (library:manage), issue (atomic decrement)/return(fine=overdue×₹2)/renew (no past dates), parent catalogue search + book requests + own loans. /app/library page + profile Library tab. Fines informational only (no payment).
- Transport (transport.py): routes CRUD with driver/helper/stops (transport:manage), assign student→route+stop (upsert), parent sees child's route card. /app/transport page + profile Transport tab. No fees.
- Helpdesk (helpdesk.py): tickets by any user, threaded replies, staff (helpdesk:manage) set status. /app/helpdesk page.
- Student-profile hub: added Documents, Library, Transport tabs + authorised-pickup persons editor. APAAR already present.
- New perms added to core.py: forms:manage, library:manage (+librarian), transport:manage (+transport_coordinator), helpdesk:manage.
- Demo data: scripts/seed_phase2.py (idempotent) → 8 books, 18 loans, 4 book-requests, 3 routes, 20 transport assignments, 8 form requests, 4 tickets.
- Tested: backend iteration 11 = 19/19 pytest pass (sessions, change-pwd, forms, library, transport, helpdesk, pickup, tenant isolation); frontend ~95% (all flows work). Fixed after test: library loans table refresh after issue, edit_book Pydantic validation (was 500), reject past-dated due dates, atomic copy decrement, stale-session filtering.
- Open (low-pri): parents can't see their own library book-requests list; reopen Resolved ticket on owner reply; block replies to Closed tickets server-side.



## 2026-11 — Health module, complete demo data, School/Institute ERP (built + tested, iteration 12: 82/82 backend pytest, frontend flows pass)
- Health (routes/health.py, components/HealthRecords.jsx, pages/Health.jsx): allergies (parent-reported → Unverified until nurse verifies; soft delete), check-ups (height/weight adds growth point + BMI), sick-room visits (parent alert: in-app + SMS via Twilio when keys set + email via Emergent managed Resend; .demo/example addresses skipped), vaccinations (Given/Due/Overdue, mark given), medicines given at school (consent required), growth/BMI charts, staff soft-remove of mistaken entries. Recording: institution_admin, principal, health_officer only. Health Room page for staff (stats, today's visits, allergy register, vaccines due, medicine log, student search → log visit). Parents: Health nav page + dashboard health alert banner + full record per child.
- Login: institution type picker (School / College-University / Coaching) → "School ERP" vs "Institute ERP" wordmark/title; after login label follows the tenant's real type. Non-school tenants show "Director's Desk".
- Demo data (scripts/seed_complete.py, runs in background on startup, idempotent): new tenant Chitkara University (type University, board UGC with O/A+/A/B+/B/C/P/F scale, 40 students, programmes B.Tech CSE Y1/Y2, BBA Y1), datesheets for every exam, syllabus units, online classes, substitutions, staff attendance/leave, period attendance, chronic absentees, health data, family extras (all leave states, homework incl. evaluated, diary, library loan/request, transport, forms, certificates, birthdays, achievements, helpdesk), Apex coaching top-up (3rd course/batch, student login, leads, circulars, academic year). seed_phase1/2 parameterised by tenant.
- Fixed: coaching parents crashed /online-classes, /principal-messages, /dashboard/family (students without sections).
- SMS: Twilio keys (TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN / TWILIO_FROM) still needed; until then SMS rows are "Logged (not sent)".

## 2026-11 — Year-on-year Report Card section (iteration 13: 13/13 backend, frontend all pass)
- GET /api/students/{sid}/report-history (routes/report_history.py): all years newest-first + trend; families see Published only, staff also past drafts; current year computed live from Locked exams as "In progress" (rank among section), draft_id for staff.
- UI: components/ReportHistory.jsx (stat tiles, overall+attendance chart, subject trends, expandable full cards with exam-wise marks, rank, attendance detail, remarks, Download PDF via print-only portal), shared components/ReportSheet.jsx (provisional watermark, previous-school records, UGC legend/SGPA). Parents/students: nav "Report Cards" (/app/report-cards with child selector, ?child=N). Staff: student profile "Report cards" tab; staff Report Cards management page unchanged.
- Demo: 5 past years for every Greenfield student (Class N-5..N-1, ranks per class), Chitkara students' earlier years as verified previous-school CBSE records; Chitkara current-year cards set back to Draft so the in-progress view shows.

## Nov 28 2026 — Admission CRM + Student Adoption + Meals Tracker (iterations 14–15 passed)
- Part A, Admission CRM (backend/routes/crm.py, pages/Crm.jsx and CrmDetail.jsx):
  - Lead forms builder with link, iframe and QR code. Public form at /enquire/<slug>. Walk-in and CSV leads. Duplicates matched on phone + name.
  - Round-robin assignment, the 12-stage pipeline with entry rules and SLAs, and kanban, list and table views.
  - Applicant 360 page, documents uploaded by parents through a link with no login, and interviews with a waitlist.
  - Offers that parents accept or decline online, payment links, and manual bank, cheque or DD payments.
  - Reports with CSV export, and Ops settings (sources, fees per grade, templates).
- Rule: a Student Master record is created only when payment is Completed, and the student then goes straight to Adoption. Closed applicants are locked against further changes.
- Part B, Student Adoption (routes/adoption.py): document re-check, fee plan and schedule, section, house and roll number, orientation checklist, one-click adopt (student becomes Active), bulk moves and reports.
- Part C, Meals (routes/meals.py, pages/Meals.jsx):
  - Meal slots and settings, weekly menu (publish and copy), and daily logging (present students default to Eaten-full).
  - Allergy badges and clash detection, dietary profiles, and a parent view with alerts, opt-out and notes.
  - Dashboard and reports.
- Product guide sheet is at the top right of the admin home page (components/ProductGuide.jsx).
- Pending:
  - Razorpay keys are not set, so online pay is disabled (bank transfer and cheque work).
  - WhatsApp is logged only. SMS needs Twilio keys.
  - Date inputs still use the native date picker, and some actions use prompt() dialogs.

## Nov 30 2026 — Playful "School ERP" theme + Classic/Playful switch (iteration 16 + fixes)
- The theme switch (lib/theme.jsx) sits at top centre of every screen on desktop and top right on tablet. On the landing page it sits inside the nav. The choice is saved in localStorage (erp_theme) and the default is playful.
- Playful theme works by setting html[data-theme=playful]:
  - Tailwind's indigo palette is mapped to CSS variables (--ix-*), which the playful theme swaps for a periwinkle scale.
  - Headings use Fredoka and body text uses Nunito.
  - Pill buttons, a blue-gradient sidebar and rounder cards.
- Artwork lives in frontend/public/playful (sky, kid riding a pencil, school-doodle strip). It was AI-generated and its background was removed.
- Playful screens:
  - Landing hero.
  - Login: art pane, "Hi there/Parent/Student", underline inputs, SIGN IN pill.
  - Dashboard hero (PageHeader `hero` prop) for admin, teacher, parent and student, with the attendance grade ring.
- Backlog:
  - Playful report card: 85% ring and subject table bands.
  - Remove one theme after comparison.
- Nov 30 2026 fix (iteration 17 passed): staff and admin dashboard heroes use the professional illustration (public/playful/professional.webp). Parent and student heroes keep the kid art (PageHeader art="kid"). The landing hero has a text scrim below lg, so the headline stays readable over the clouds on tablets.
- Nov 30 2026 (iteration 18 passed):
  - The Product guide has a "Download detailed PRD (PDF)" button linking to /docs/Biglyp-ERP-PRD.pdf (27 pages, with screenshots).
  - Regenerate it with `python3 backend/scripts/build_prd.py`. Screenshots are stored in memory/prd_shots.
  - Personas by audience: school uses the kid art, college a university student, coaching an exam aspirant (login + student/parent heroes), and staff the professional art.
- Dec 1 2026 (iteration 19 passed): per-child filter for parents (components/ChildFilter.jsx, saved in localStorage erp_selected_child) on Syllabus, Datesheets, Homework, Leaves, Library and Forms. The request dialogs preselect the child, and the selection also survives a reset after a submit.
