import { Link } from "react-router-dom";
import {
  ArrowRight, Sparkles, UserPlus, Users, CalendarCheck, FileText, Building2, GraduationCap, HeartHandshake,
  BookOpen, ShieldCheck, Layers, Brain, Mail, School,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Wordmark } from "@/components/Brand";
import { usePlayful, ThemeSwitch } from "@/lib/theme";
import { ART, SchoolLogo } from "@/components/Playful";

const HERO = "/img/hero-classroom.jpg";
const HERO_2 = "/img/students-duo.jpg";
const HERO_PILLS = ["Admissions", "Student 360", "Attendance", "Timetable", "Exams & report cards", "Parent portal"];

const MODULES = [
  { icon: Building2, title: "Institution setup", text: "Campuses, academic years, grades, sections, subjects and teacher mapping — the foundation every module reads from.", span: "lg:col-span-5" },
  { icon: UserPlus, title: "Admissions pipeline", text: "Enquiry to enrolment on one board, with duplicate detection, waitlist auto-offers and AI lead scoring.", span: "lg:col-span-7", dark: true },
  { icon: Users, title: "Student 360", text: "One student ID across every year — enrolments, previous-school records, attendance and results on a single timeline.", span: "lg:col-span-7" },
  { icon: CalendarCheck, title: "Attendance & leave", text: "Mark a section in seconds, approved leave marks itself, and chronic absence is flagged early.", span: "lg:col-span-5" },
  { icon: FileText, title: "Exams & report cards", text: "Marks entry per subject, weighted CBSE grading, ranks and AI-written teacher remarks before publishing.", span: "lg:col-span-6" },
  { icon: Brain, title: "Ask your data", text: "Staff ask plain-English questions — \"Who in Class 10 is below 75% attendance?\" — and get answers from live records.", span: "lg:col-span-6", ai: true },
];

const PORTALS = [
  { icon: ShieldCheck, name: "Biglyp Ops", who: "Biglyp team", text: "Institution onboarding, KYC and go-live checklist." },
  { icon: School, name: "Institution", who: "Admins & principals", text: "Configuration, admissions, academics and oversight." },
  { icon: BookOpen, name: "Teacher", who: "Faculty", text: "Attendance, marks entry, leave approvals and remarks." },
  { icon: HeartHandshake, name: "Parent", who: "Families", text: "Every child in one place — attendance, results, leave." },
  { icon: GraduationCap, name: "Student", who: "Learners", text: "Own attendance, exams and published report cards." },
];

function Nav() {
  return (
    <>
      <div className="bg-[#1e1b4b] text-[11px] text-indigo-100">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-2 sm:px-8">
          <span className="flex items-center gap-2"><Mail className="h-3.5 w-3.5" /> contact@biglyp.com</span>
          <span className="hidden sm:block">Biglyp ERP — Education Institute Management ERP</span>
        </div>
      </div>
      <header className="sticky top-0 z-40 border-b border-indigo-100/60 bg-white/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-8">
          <div className="flex items-center gap-3">
            <Wordmark size={44} />
          </div>
          <nav className="hidden items-center gap-1 rounded-full bg-slate-50 p-1 text-sm md:flex">
            {[["Modules", "#modules"], ["Portals", "#portals"], ["AI", "#ai"]].map(([l, h]) => (
              <a key={h} href={h} className="rounded-full px-4 py-1.5 text-slate-600 transition-colors hover:bg-white hover:text-indigo-700" data-testid={`landing-nav-${l.toLowerCase()}`}>{l}</a>
            ))}
          </nav>
          <div className="flex items-center gap-3"><ThemeSwitch inline />
          <Link to="/login"><Button data-testid="landing-login-btn" className="rounded-xl bg-indigo-600 px-5 hover:bg-indigo-700">Login</Button></Link></div>
        </div>
      </header>
    </>
  );
}

function PlayfulLandingHero() {
  return (
    <section className="relative isolate overflow-hidden bg-[#4766c0]" data-testid="hero-section">
      <img src={ART.sky} alt="" className="absolute inset-0 -z-20 h-full w-full object-cover" />
      <div className="absolute inset-0 -z-10 bg-[#4766c0]/85 lg:bg-transparent lg:bg-gradient-to-r lg:from-[#4766c0] lg:via-[#4766c0]/80 lg:to-transparent" data-testid="hero-text-scrim" />
      <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 pb-24 pt-16 sm:px-8 lg:grid-cols-12 lg:pt-20">
        <div className="lg:col-span-6 fade-up text-white">
          <SchoolLogo className="text-5xl" />
          <h1 className="mt-6 text-4xl font-bold leading-[1.1] sm:text-5xl lg:text-6xl">Learning takes off when everyone is on board.</h1>
          <p className="mt-5 max-w-xl text-base text-white/85 sm:text-lg">From the first admission enquiry to the final report card, Biglyp keeps one record per student, so admins, teachers and parents all work from the same live data.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/login"><Button data-testid="hero-get-started-btn" className="h-12 rounded-full bg-[#fde047] px-7 text-base font-bold text-[#2d3e6e] hover:bg-yellow-300">Sign in to your portal <ArrowRight className="ml-2 h-4 w-4" /></Button></Link>
            <a href="#modules"><Button data-testid="hero-explore-btn" variant="outline" className="h-12 rounded-full border-white/60 bg-white/10 px-7 text-base text-white hover:bg-white/20 hover:text-white">Explore modules</Button></a>
          </div>
          <div className="mt-8 flex flex-wrap gap-2" data-testid="hero-module-pills">
            {HERO_PILLS.map((p) => <span key={p} className="rounded-full bg-white/15 px-3 py-1.5 text-xs font-semibold backdrop-blur">{p}</span>)}
          </div>
        </div>
        <div className="relative lg:col-span-6">
          <img src={ART.kid} alt="Cartoon student riding a flying pencil" className="playful-float mx-auto w-full max-w-xl" />
          <div className="absolute bottom-2 right-4 flex items-center gap-3 rounded-2xl bg-white p-3 text-[#2d3e6e] shadow-xl">
            <div className="grid h-12 w-12 place-items-center rounded-full border-4 border-amber-300 font-[Fredoka] text-sm font-bold">85%</div>
            <div className="text-xs"><div className="font-bold">Grade A report card</div><div className="text-slate-500">Published to parents instantly</div></div>
          </div>
        </div>
      </div>
      <svg className="absolute bottom-0 left-0 w-full text-white" viewBox="0 0 1200 60" preserveAspectRatio="none" aria-hidden><path fill="currentColor" d="M0 60V30c150-30 330-30 520-6s360 20 480 0 160-14 200-6v42z" /></svg>
    </section>
  );
}

function Hero() {
  if (usePlayful()) return <PlayfulLandingHero />;
  return (
    <section className="relative isolate overflow-hidden bg-[#1e1b4b]" data-testid="hero-section">
      <img src={HERO} alt="Students in uniform attentively listening in an Indian public school classroom" className="absolute inset-0 -z-20 h-full w-full object-cover" />
      <div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#1e1b4b] via-[#1e1b4b]/90 to-[#1e1b4b]/35" />
      <div className="mx-auto grid max-w-7xl gap-12 px-4 pb-20 pt-16 sm:px-8 lg:grid-cols-12 lg:pb-28 lg:pt-24">
        <div className="lg:col-span-7 fade-up">
          <span className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-indigo-100 backdrop-blur"><Sparkles className="h-3 w-3 text-[#fde047]" /> Built for Indian schools · CBSE · ICSE · State Boards</span>
          <h1 className="mt-6 text-4xl font-extrabold leading-[1.05] tracking-tight text-white sm:text-5xl lg:text-6xl">
            Every classroom.<br />Every student.<br /><span className="relative inline-block text-[#fde047]">One school ERP.<span className="absolute -bottom-1 left-0 h-1.5 w-full rounded-full bg-[#fde047]/40" /></span>
          </h1>
          <p className="mt-6 max-w-xl text-base leading-relaxed text-indigo-100 sm:text-lg">
            From the first admission enquiry to the final report card, Biglyp ERP keeps one record per student, so admins, teachers and parents all work from the same live data.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/login"><Button data-testid="hero-get-started-btn" className="h-12 rounded-full bg-[#fde047] px-7 text-base font-bold text-[#1e1b4b] transition-transform hover:-translate-y-0.5 hover:bg-yellow-300">Sign in to your portal <ArrowRight className="ml-2 h-4 w-4" /></Button></Link>
            <a href="#modules"><Button data-testid="hero-explore-btn" variant="outline" className="h-12 rounded-full border-white/40 bg-white/5 px-7 text-base text-white backdrop-blur hover:bg-white/15 hover:text-white">Explore modules</Button></a>
          </div>
          <div className="mt-10 flex flex-wrap gap-2" data-testid="hero-module-pills">
            {HERO_PILLS.map((p, i) => (
              <span key={p} className="fade-up rounded-full border border-white/15 bg-white/10 px-3 py-1.5 text-xs font-medium text-white backdrop-blur" style={{ animationDelay: `${200 + i * 60}ms` }}>{p}</span>
            ))}
          </div>
          <div className="mt-8 overflow-hidden rounded-2xl border-2 border-white/80 shadow-xl lg:hidden">
            <img src={HERO_2} alt="Two smart Indian school students, a girl and a boy in uniform, holding books" className="h-64 w-full object-cover object-[center_20%]" />
          </div>
        </div>
        <div className="relative hidden lg:col-span-5 lg:block fade-up" style={{ animationDelay: "150ms" }}>
          <div className="ml-auto w-[22rem] overflow-hidden rounded-3xl border-4 border-white/90 shadow-2xl rotate-2">
            <img src={HERO_2} alt="Two smart Indian school students, a girl and a boy in uniform, holding books in a classroom" className="h-[26rem] w-full object-cover object-top" />
          </div>
          <div className="absolute -left-6 top-6 w-52 rounded-2xl border border-white/20 bg-[#1e1b4b]/70 p-3.5 text-white shadow-xl backdrop-blur-xl">
            <div className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-widest text-indigo-100"><CalendarCheck className="h-3.5 w-3.5 text-[#fde047]" /> Today, Class 10-A</div>
            <div className="mt-1.5 text-sm font-bold">Attendance in seconds</div>
            <div className="mt-0.5 text-xs text-indigo-100">Parents of absentees alerted by SMS</div>
          </div>
          <div className="absolute -bottom-6 -left-2 w-56 rounded-2xl bg-white p-3.5 shadow-xl">
            <div className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-widest text-violet-600"><Brain className="h-3.5 w-3.5" /> AI report remarks</div>
            <div className="mt-1 text-sm font-bold text-[#1e1b4b]">Drafted from real marks and attendance</div>
          </div>
        </div>
      </div>
    </section>
  );
}

function Modules() {
  return (
    <section id="modules" className="mx-auto max-w-7xl px-4 py-20 sm:px-8">
      <span className="eyebrow"><Layers className="h-3 w-3" /> Modules</span>
      <h2 className="mt-4 max-w-2xl text-3xl font-extrabold tracking-tight text-[#1e1b4b] sm:text-4xl">Every module writes to the same student profile.</h2>
      <div className="mt-10 grid gap-5 lg:grid-cols-12">
        {MODULES.map((m, i) => (
          <div key={m.title} data-testid={`module-card-${i}`} style={{ animationDelay: `${i * 70}ms` }}
            className={`fade-up lift rounded-3xl border p-7 ${m.span} ${m.dark ? "border-transparent bg-[#1e1b4b] text-white" : m.ai ? "border-violet-200 bg-gradient-to-br from-violet-50 via-white to-indigo-50" : "border-indigo-100 bg-white"}`}>
            <div className={`grid h-11 w-11 place-items-center rounded-2xl ${m.dark ? "bg-white/10 text-indigo-200" : m.ai ? "bg-violet-100 text-violet-700" : "bg-indigo-50 text-indigo-600"}`}><m.icon className="h-5 w-5" /></div>
            <h3 className={`mt-5 text-xl font-bold ${m.dark ? "text-white" : "text-[#1e1b4b]"}`}>{m.title}</h3>
            <p className={`mt-2 text-sm leading-relaxed ${m.dark ? "text-indigo-200" : "text-slate-600"}`}>{m.text}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

function Portals() {
  return (
    <section id="portals" className="bg-[#f3f4ff] py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-8">
        <span className="eyebrow">Role-based portals</span>
        <h2 className="mt-4 text-3xl font-extrabold tracking-tight text-[#1e1b4b] sm:text-4xl">One login page. Five portals.</h2>
        <p className="mt-3 max-w-2xl text-slate-600">People can hold several roles — a teacher who is also a parent sees both, never anyone else's children.</p>
        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {PORTALS.map((p) => (
            <div key={p.name} className="lift rounded-2xl border border-indigo-100 bg-white p-6" data-testid={`portal-card-${p.name.toLowerCase().replace(/\s/g, "-")}`}>
              <p.icon className="h-6 w-6 text-indigo-600" />
              <div className="mt-4 font-display text-lg font-bold text-[#1e1b4b]">{p.name}</div>
              <div className="text-xs font-semibold uppercase tracking-wider text-indigo-500">{p.who}</div>
              <p className="mt-3 text-sm text-slate-600">{p.text}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function AISection() {
  return (
    <section id="ai" className="mx-auto max-w-7xl px-4 py-20 sm:px-8">
      <div className="grid items-center gap-10 rounded-[2rem] bg-[#1e1b4b] p-8 text-white sm:p-12 lg:grid-cols-2">
        <div>
          <span className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-[11px] font-bold uppercase tracking-widest text-violet-200"><Sparkles className="h-3 w-3" /> AI where it matters</span>
          <h2 className="mt-5 text-3xl font-extrabold sm:text-4xl">AI that works from your records — not around them.</h2>
          <p className="mt-4 text-indigo-200">Lead scoring for admissions, narrative report-card remarks and natural-language questions over institutional data. AI suggestions stay advisory; staff approve before anything is published.</p>
        </div>
        <div className="rounded-2xl border border-white/10 bg-white/5 p-5 font-mono-ui text-sm">
          <div className="text-violet-200">› Which Class 10 students are below 75% attendance?</div>
          <div className="mt-3 text-indigo-100/90">Two students in Class 10 are below the threshold, both in section A. Their recent absences cluster on Mondays…</div>
        </div>
      </div>
    </section>
  );
}

export default function Landing() {
  return (
    <div className="bg-white">
      <Nav />
      <Hero />
      <Modules />
      <Portals />
      <AISection />
      {usePlayful() && <img src={ART.doodle} alt="" className="mx-auto -mb-2 block w-full max-w-7xl" />}
      <footer className="border-t border-indigo-100">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-4 px-4 py-10 text-sm text-slate-500 sm:flex-row sm:items-center sm:px-8">
          <div className="flex items-center gap-3"><Wordmark /></div>
          <div>© {new Date().getFullYear()} 360EDFIN Technologies Private Limited</div>
        </div>
      </footer>
    </div>
  );
}
