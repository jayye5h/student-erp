import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useState, useEffect } from "react";
import { userKind, erpLabel } from "@/lib/erpKind";
import { LayoutDashboard, Building2, UserPlus, Users, CalendarCheck, CalendarOff, ClipboardList, FileText, Settings2, ShieldCheck, ScrollText, LogOut, Menu, X, Globe2, CalendarRange, Trophy, Video, Megaphone, Layers, LifeBuoy, CalendarClock, BookOpen, UserCheck, ImagePlus, BookOpenCheck, NotebookPen, Newspaper, FileSignature, BookMarked, Bus, LifeBuoy as LifeBuoyIcon, HeartPulse, GraduationCap, CalendarDays, BarChart3, Utensils, FileQuestion, PartyPopper, Bell, IdCard, Presentation, Wallet, MessageSquareText, Cake } from "lucide-react";
import { useAuth, OFFICE } from "@/context/AuthContext";
import { Wordmark } from "@/components/Brand";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { useConfig, selectYear, assetUrl } from "@/lib/api";
import { ROLE_LABEL, STUDENT_READERS } from "@/lib/roles";

function YearPicker() {
  const { cfg, currentYear } = useConfig();
  if (!cfg?.academic_years?.length) return null;
  return (
    <div className="mx-3 mb-3">
      <label className="mb-1 block px-1 text-[10px] uppercase tracking-widest text-indigo-300">Academic session</label>
      <select data-testid="year-picker" value={currentYear?.id || ""} onChange={(e) => selectYear(cfg.tenant.id, e.target.value)}
        className="h-8 w-full rounded-md border border-white/10 bg-white/10 px-2 text-xs text-white">
        {cfg.academic_years.map((y) => <option key={y.id} value={y.id} className="text-slate-900">{y.name}{y.is_current ? " (current)" : y.status === "Active" ? " (parallel)" : ""}</option>)}
      </select>
    </div>
  );
}

function buildNav(user) {
  const r = new Set(user.roles || []);
  const has = (...x) => x.some((y) => r.has(y));
  const items = [];
  const coach = user.tenant?.type === "Coaching Institute";
  if (user.platform_role) items.push({ to: "/app/platform", label: "Biglyp Ops", icon: Globe2, id: "platform" });
  if (r.size && (!coach || has(...OFFICE))) items.push({ to: "/app", label: "Dashboard", icon: LayoutDashboard, id: "dashboard", end: true });
  if (coach && r.size) items.push({ to: "/app/coaching", label: "Courses & Batches", icon: Layers, id: "coaching" });
  if (r.size && !coach) items.push({ to: "/app/timetable", label: "Timetable", icon: CalendarRange, id: "timetable" });
  if (r.size && !coach) items.push({ to: "/app/online-classes", label: "Online Classes", icon: Video, id: "online-classes" });
  if (r.size) items.push({ to: "/app/achievements", label: "Achievements", icon: Trophy, id: "achievements" });
  if (r.size) items.push({ to: "/app/principal-desk", label: coach || userKind(user) !== "school" ? "Director's Desk" : "Principal's Desk", icon: Megaphone, id: "principal-desk" });
  const CRM = ["institution_admin", "principal", "admission_head", "admission_staff", "counsellor", "admission_coordinator", "accounts_staff"];
  if (has(...CRM)) {
    const g = "Admissions";
    items.push({ to: "/app/crm", end: true, label: "Lead Dashboard", icon: UserPlus, id: "crm-dashboard", group: g });
    items.push({ to: "/app/crm/applicants", label: "All Applicants", icon: Users, id: "crm-applicants", group: g });
    if (!has("counsellor") || has("institution_admin", "principal", "admission_head")) items.push({ to: "/app/adoption", label: "Student Adoption", icon: GraduationCap, id: "adoption", group: g });
    items.push({ to: "/app/crm/interviews", label: "Interview Calendar", icon: CalendarDays, id: "crm-interviews", group: g });
    if (has("institution_admin", "principal", "admission_head")) items.push({ to: "/app/crm/forms", label: "Lead Forms", icon: FileText, id: "crm-forms", group: g });
    if (has("institution_admin", "principal", "admission_head", "accounts_staff")) items.push({ to: "/app/crm/reports", label: "Admission Reports", icon: BarChart3, id: "crm-reports", group: g });
    if (has("institution_admin", "principal", "admission_head", "accounts_staff")) items.push({ to: "/app/crm/settings", label: "Admission Settings", icon: Settings2, id: "crm-settings", group: g });
  }
  if (!coach && has("institution_admin", "principal", "kitchen_staff", "teacher")) {
    const g = "Meals";
    items.push({ to: "/app/meals", end: true, label: "Today's Meals", icon: Utensils, id: "meals-today", group: g });
    if (has("institution_admin", "principal", "kitchen_staff")) items.push({ to: "/app/meals/menu", label: "Weekly Menu", icon: CalendarDays, id: "meals-menu", group: g });
    items.push({ to: "/app/meals/dietary", label: "Dietary Profiles", icon: HeartPulse, id: "meals-dietary", group: g });
    if (has("institution_admin", "principal", "kitchen_staff")) {
      items.push({ to: "/app/meals/dashboard", label: "Meals Dashboard", icon: BarChart3, id: "meals-dashboard", group: g });
      items.push({ to: "/app/meals/reports", label: "Meals Reports", icon: FileText, id: "meals-reports", group: g });
    }
    if (has("institution_admin", "principal")) items.push({ to: "/app/meals/settings", label: "Meals Settings", icon: Settings2, id: "meals-settings", group: g });
  }
  if (!coach && has("parent", "student") && !has("institution_admin", "principal", "teacher")) items.push({ to: "/app/meals/child", label: "Meals", icon: Utensils, id: "meals-child" });
  if (has(...OFFICE, "teacher", "health_officer", ...STUDENT_READERS)) items.push({ to: "/app/students", label: "Students", icon: Users, id: "students" });
  const fam = has("parent", "student") && !has(...OFFICE, "teacher", "department_head");
  if (r.size) items.push({ to: "/app/events", label: "Events & Calendar", icon: PartyPopper, id: "events" });
  if (r.size) items.push({ to: "/app/notifications", label: "Notifications", icon: Bell, id: "notifications" });
  if (fam) {
    items.push({ to: "/app/student-profile", label: "Student Profile", icon: IdCard, id: "student-profile" });
    items.push({ to: "/app/my-teachers", label: "My Teachers", icon: Presentation, id: "my-teachers" });
    items.push({ to: "/app/fees", label: "Biglyp Fee Management", icon: Wallet, id: "fees" });
    items.push({ to: "/app/sms-history", label: "SMS History", icon: MessageSquareText, id: "sms-history" });
  }
  if (!coach && (fam || has("institution_admin", "principal", "teacher"))) items.push({ to: "/app/birthdays", label: "Birthdays", icon: Cake, id: "birthdays" });
  if (has(...OFFICE, "teacher", "parent", "student", "department_head")) {
    items.push({ to: "/app/attendance-calendar", label: "Attendance Calendar", icon: CalendarDays, id: "attendance-calendar" });
    items.push({ to: "/app/question-papers", label: "Question Papers", icon: FileQuestion, id: "question-papers" });
  }
  if (coach) {
    // section-based modules do not apply to coaching institutes
  } else if (has("institution_admin", "principal", "teacher", "campus_admin", "vice_principal")) {
    items.push({ to: "/app/attendance", label: "Attendance", icon: CalendarCheck, id: "attendance" });
    items.push({ to: "/app/leaves", label: "Leave Requests", icon: CalendarOff, id: "leaves" });
    items.push({ to: "/app/exams", label: "Exams & Marks", icon: ClipboardList, id: "exams" });
    items.push({ to: "/app/datesheets", label: "Datesheets", icon: CalendarClock, id: "datesheets" });
    items.push({ to: "/app/syllabus", label: "Syllabus", icon: BookOpen, id: "syllabus" });
    items.push({ to: "/app/homework", label: "Homework", icon: BookOpenCheck, id: "homework" });
    items.push({ to: "/app/diary", label: "Student Diary", icon: NotebookPen, id: "diary" });
    items.push({ to: "/app/report-cards", label: "Report Cards", icon: FileText, id: "report-cards" });
  } else if (has("parent", "student")) {
    items.push({ to: "/app/leaves", label: "Leave Requests", icon: CalendarOff, id: "leaves" });
    items.push({ to: "/app/datesheets", label: "Datesheets", icon: CalendarClock, id: "datesheets" });
    items.push({ to: "/app/syllabus", label: "Syllabus", icon: BookOpen, id: "syllabus" });
    items.push({ to: "/app/homework", label: "Homework", icon: BookOpenCheck, id: "homework" });
    items.push({ to: "/app/diary", label: "Student Diary", icon: NotebookPen, id: "diary" });
    if (!coach) items.push({ to: "/app/report-cards", label: "Report Cards", icon: FileText, id: "report-cards" });
  }
  if (r.size) items.push({ to: "/app/circulars", label: "Circulars", icon: Newspaper, id: "circulars" });
  if (!coach) {
    if (has("institution_admin", "principal", "librarian", "parent", "student") || has(...OFFICE)) items.push({ to: "/app/library", label: "Library", icon: BookMarked, id: "library" });
    if (has("institution_admin", "principal", "transport_coordinator", "parent", "student") || has(...OFFICE)) items.push({ to: "/app/transport", label: "Transport", icon: Bus, id: "transport" });
  }
  if (!coach && has("institution_admin", "principal", "health_officer", "parent", "student")) items.push({ to: "/app/health", label: has("institution_admin", "principal", "health_officer") ? "Health Room" : "Health", icon: HeartPulse, id: "health" });
  if (r.size) items.push({ to: "/app/forms", label: "Documents & Forms", icon: FileSignature, id: "forms" });
  if (r.size) items.push({ to: "/app/helpdesk", label: "Helpdesk", icon: LifeBuoyIcon, id: "helpdesk" });
  if (r.size) items.push({ to: "/app/account", label: "Account & Security", icon: UserCheck, id: "account" });
  const nonStaff = ["parent", "student", "alumni"];
  if (!coach && (user.roles || []).some((x) => !nonStaff.includes(x))) {
    items.push({ to: "/app/staff-attendance", label: "Staff Attendance", icon: UserCheck, id: "staff-attendance" });
  }
  if (has("institution_admin")) {
    items.push({ to: "/app/setup", label: "Institution Setup", icon: Settings2, id: "setup" });
    items.push({ to: "/app/users", label: "Users & Roles", icon: ShieldCheck, id: "users" });
    items.push({ to: "/app/support", label: "Biglyp Support", icon: LifeBuoy, id: "support" });
  }
  if (has("institution_admin", "campus_admin")) items.push({ to: "/app/branding", label: "Branding", icon: ImagePlus, id: "branding" });
  if (has("institution_admin", "principal", "campus_admin", "external_auditor")) items.push({ to: "/app/logs", label: "Logs & Audit", icon: ScrollText, id: "logs" });
  return items;
}

function Sidebar({ user, onNav }) {
  const items = buildNav(user);
  return (
    <nav className="flex flex-1 flex-col gap-0.5 px-3">
      {items.map((it, i) => (
        <div key={it.to}>
        {it.group && items[i - 1]?.group !== it.group && <div className="mt-3 px-3 pb-1 text-[10px] font-bold uppercase tracking-[0.18em] text-indigo-200/60" data-testid={`nav-group-${it.group.toLowerCase()}`}>{it.group}</div>}
        <NavLink
          key={it.to}
          to={it.to}
          end={it.end}
          onClick={onNav}
          data-testid={`nav-${it.id}`}
          className={({ isActive }) =>
            `group flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${
              isActive ? "bg-white text-[#1e1b4b] shadow-sm brand-active" : "text-indigo-100/80 hover:bg-white/10 hover:text-white"
            }`
          }
        >
          <it.icon className="h-4 w-4" aria-hidden /> {it.label}
        </NavLink>
        {it.group && items[i + 1]?.group !== it.group && <div className="mb-2" />}
        </div>
      ))}
    </nav>
  );
}

export default function AppShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    document.title = `${user.tenant?.name ? `${user.tenant.name} · ` : ""}${erpLabel(userKind(user))} · Biglyp`;
  }, [user]);
  const doLogout = async () => {
    await logout();
    navigate("/login");
  };
  const side = (
    <div className="flex h-full flex-col overflow-y-auto bg-[#1e1b4b] py-4" style={user.tenant?.brand_color ? { "--brand": user.tenant.brand_color } : undefined}>
      <div className="mb-4 px-4"><div className="inline-flex rounded-lg bg-white px-3 py-1.5"><Wordmark label={erpLabel(userKind(user))} /></div></div>
      {user.tenant && (
        <div className="mx-3 mb-3 rounded-lg border border-white/10 bg-white/5 px-3 py-2" data-testid="tenant-badge" style={user.tenant.brand_color ? { borderLeft: `3px solid ${user.tenant.brand_color}` } : undefined}>
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-widest text-indigo-300">{user.tenant.logo ? <img src={assetUrl(user.tenant.logo)} alt="" className="h-6 w-6 rounded bg-white object-contain p-0.5" data-testid="tenant-logo" /> : <Building2 className="h-3 w-3" />} Institution</div>
          <div className="mt-1 text-sm font-semibold text-white leading-snug">{user.tenant.name}</div>
          <div className="text-xs text-indigo-300">{[user.tenant.board !== "None" && user.tenant.board, user.tenant.code].filter(Boolean).join(" · ")}</div>
          {user.tenant.motto && <div className="mt-1 text-[11px] italic text-indigo-200" data-testid="tenant-motto">“{user.tenant.motto}”</div>}
        </div>
      )}
      {user.tenant && <YearPicker />}
      <Sidebar user={user} onNav={() => setOpen(false)} />
      <div className="mx-3 mt-3 flex items-center gap-3 rounded-lg bg-white/5 p-2.5">
        <Avatar className="h-9 w-9">
          <AvatarImage src={user.picture} />
          <AvatarFallback className="bg-indigo-500 text-white">{user.name?.[0]}</AvatarFallback>
        </Avatar>
        <div className="min-w-0 flex-1">
          <div data-testid="current-user-name" className="truncate text-sm font-semibold text-white">{user.name}</div>
          <div data-testid="current-user-roles" className="truncate text-[11px] text-indigo-300">
            {[user.platform_role && "Super Admin", ...(user.roles || []).map((r) => ROLE_LABEL[r])].filter(Boolean).join(" · ")}
          </div>
        </div>
        <button data-testid="logout-btn" onClick={doLogout} className="rounded-lg p-2 text-indigo-200 hover:bg-white/10 hover:text-white" aria-label="Log out">
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
  return (
    <div className="min-h-screen bg-[#f6f7ff]">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-60 lg:block">{side}</aside>
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-72">{side}</div>
        </div>
      )}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-indigo-100 bg-white/80 px-4 backdrop-blur-xl lg:hidden">
        <button data-testid="mobile-menu-btn" onClick={() => setOpen(true)} aria-label="Open menu">{open ? <X /> : <Menu />}</button>
        <Wordmark label={erpLabel(userKind(user))} />
        <span className="w-6" />
      </header>
      <main className="app-main lg:pl-60">
        <div className="mx-auto max-w-[1440px] px-4 py-5 sm:px-5 lg:px-6">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
