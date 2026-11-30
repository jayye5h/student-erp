import { BookOpenText, ArrowRight, Download } from "lucide-react";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";

const MODULES = [
  ["Admission CRM", "Lead → payment", ["Lead forms: drag-drop builder, fixed + custom fields, link / iframe / QR, auto source tag, dedupe on phone + name, auto-acknowledgement",
    "Walk-in, CSV and referral leads; counsellor auto-assignment (round-robin, grade, source, capacity), reassignment with reason, follow-ups",
    "Applicant 360: student, parents, siblings, previous school, academic history, tags, notes, timeline",
    "12-stage workflow (set up by Biglyp Ops) with entry rules, SLAs and alerts; Kanban / list / table",
    "Documents via no-login parent link; interviews + evaluation + waitlist auto-offer; branded offer letter with accept / decline and expiry",
    "Payment link (Razorpay, bank transfer UTR, cheque/DD) — Pending / Partial / Completed / Failed / Expired", "Analytics: funnel, sources, counsellors, seat fill, YoY; CSV + PDF"]],
  ["Student Adoption", "Student created → fully onboarded", ["Starts automatically when payment completes", "Re-verify originals vs copies (+ TC, medical fitness, migration)", "Fee plan from Fee setup → instalment schedule",
    "Rule-based section (capacity, siblings, gender) + balanced house + roll number", "Orientation sessions, invites, attendance and kit checklist", "Profile completion bar with parent nudges; lateral-entry gap checklist",
    "One-click Adopt → student active everywhere, welcome message"]],
  ["Meals Tracker", "Daily meals for staff and parents", ["Slots, meal type, days, allergen list, opt-out rules", "Weekly menu planner with allergen tags, copy last week, publish to parents",
    "Daily logging: present = Eaten-full by default, exceptions, tiffin tracking, notes, red allergy badges", "Dietary profiles (also pull food allergies from Health)",
    "Parent view: menu, child's log, weekly / monthly intake, skip alerts, opt-outs, notes", "Dashboard + reports: consumption, waste, low intake, kitchen counts, allergy compliance"]],
  ["Core school ERP", "Already live", ["Student Master, attendance, timetable, exams & year-on-year report cards", "Homework, diary, circulars, online classes, principal's desk",
    "Health room, library, transport, forms & certificates, helpdesk", "Parent & student portals; Biglyp Ops console"]],
];
const FLOWS = ["Lead form / walk-in / CSV → Applicant (CRM) → counsellor assigned",
  "Offer accepted → payment link → payment Completed → Student Master record created (never earlier)",
  "Student created → Student Adoption starts automatically → Adopt → student appears in attendance, timetable, gradebook, library, transport and meals",
  "Fee setup → offer letter fees → payment amount → adoption fee plan", "Health allergies → Meals dietary badges and the allergy compliance report",
  "Every stage change, message, document and payment → applicant / adoption timeline and audit log"];

export default function ProductGuide() {
  return (
    <Sheet>
      <SheetTrigger asChild><Button variant="outline" data-testid="product-guide-btn"><BookOpenText className="mr-1.5 h-4 w-4" /> Product guide</Button></SheetTrigger>
      <SheetContent className="w-full overflow-y-auto sm:max-w-xl" data-testid="product-guide">
        <SheetHeader><SheetTitle>Biglyp ERP — product guide</SheetTitle></SheetHeader>
        <a href="/docs/Biglyp-ERP-PRD.pdf" download="Biglyp-ERP-PRD.pdf" data-testid="prd-download-btn" className="mt-3 flex items-center gap-3 rounded-2xl border border-indigo-100 bg-indigo-50 p-3 text-sm transition-colors hover:bg-indigo-100">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-indigo-600 text-white"><Download className="h-4 w-4" /></span>
          <span><b className="block text-[#1e1b4b]">Download detailed PRD (PDF)</b><span className="text-xs text-slate-500">All modules, sub-features, user flows, roles and screenshots</span></span>
        </a>
        <p className="mt-1 text-xs text-slate-500">What each module does and how the modules connect.</p>
        <div className="mt-4 space-y-4">{MODULES.map(([name, tag, items]) => (
          <div key={name} className="rounded-xl border border-indigo-100 p-3">
            <div className="flex items-baseline justify-between"><div className="font-display font-extrabold text-[#1e1b4b]">{name}</div><div className="text-[11px] text-indigo-600">{tag}</div></div>
            <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs text-slate-600">{items.map((i) => <li key={i}>{i}</li>)}</ul>
          </div>))}
        </div>
        <div className="mt-5 font-display font-extrabold text-[#1e1b4b]">How it connects</div>
        <div className="mt-2 space-y-1.5">{FLOWS.map((f) => <div key={f} className="flex gap-2 rounded-lg bg-indigo-50/60 px-3 py-2 text-xs"><ArrowRight className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-500" />{f}</div>)}</div>
        <div className="mt-4 text-[11px] text-slate-400">Access: Admission Head (CRM + Adoption), Counsellor (own leads to offer), Coordinator (documents + orientation), Accountant (fees & payments), Class Teacher (own section), Kitchen Staff (menu, logging, dashboard), Parents (own child).</div>
      </SheetContent>
    </Sheet>
  );
}
