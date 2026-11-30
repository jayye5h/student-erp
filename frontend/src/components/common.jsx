import { usePlayful } from "@/lib/theme";
import { PlayfulHero } from "@/components/Playful";
import { Loader2, Inbox } from "lucide-react";
import { Badge } from "@/components/ui/badge";

export function Loader({ full }) {
  return (
    <div data-testid="loader" className={`flex items-center justify-center ${full ? "min-h-screen" : "py-16"}`}>
      <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
    </div>
  );
}

export function PageHeader({ eyebrow, title, subtitle, actions, hero, badge, art }) {
  const playful = usePlayful();
  if (hero && playful) return <PlayfulHero eyebrow={eyebrow} title={title} subtitle={subtitle} actions={actions} badge={badge} art={art} />;
  return (
    <div className="mb-5 flex flex-col gap-3 md:flex-row md:items-end md:justify-between fade-up">
      <div>
        {eyebrow && <div className="mb-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-indigo-600">{eyebrow}</div>}
        <h1 data-testid="page-title" className="text-xl sm:text-2xl font-extrabold tracking-tight text-[#1e1b4b]">{title}</h1>
        {subtitle && <p className="mt-0.5 text-sm text-slate-500 max-w-2xl">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

const TONES = {
  indigo: "bg-indigo-50 text-indigo-600",
  emerald: "bg-emerald-50 text-emerald-600",
  amber: "bg-amber-50 text-amber-600",
  rose: "bg-rose-50 text-rose-600",
  violet: "bg-violet-50 text-violet-600",
  sky: "bg-sky-50 text-sky-600",
};

export function StatCard({ label, value, icon: Icon, tone = "indigo", hint, testid }) {
  return (
    <div data-testid={testid} className="surface lift p-4">
      <div className="flex items-start justify-between">
        <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500">{label}</div>
        {Icon && (
          <div className={`grid h-8 w-8 place-items-center rounded-lg ${TONES[tone]}`}>
            <Icon className="h-4 w-4" aria-hidden />
          </div>
        )}
      </div>
      <div className="mt-1.5 font-display text-2xl font-extrabold text-[#1e1b4b]">{value ?? "—"}</div>
      {hint && <div className="mt-0.5 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}

const PILL = {
  Present: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Absent: "bg-rose-50 text-rose-700 border-rose-200",
  Late: "bg-amber-50 text-amber-700 border-amber-200",
  "Half-Day": "bg-orange-50 text-orange-700 border-orange-200",
  Leave: "bg-indigo-50 text-indigo-700 border-indigo-200",
  Excused: "bg-slate-50 text-slate-600 border-slate-200",
  Pending: "bg-amber-50 text-amber-700 border-amber-200",
  Approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Rejected: "bg-rose-50 text-rose-700 border-rose-200",
  Published: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Draft: "bg-slate-50 text-slate-600 border-slate-200",
  Verified: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Unverified: "bg-amber-50 text-amber-700 border-amber-200",
  Submitted: "bg-sky-50 text-sky-700 border-sky-200",
  Locked: "bg-slate-100 text-slate-700 border-slate-300",
  Open: "bg-sky-50 text-sky-700 border-sky-200",
  Live: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Onboarding: "bg-amber-50 text-amber-700 border-amber-200",
  Active: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Promoted: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Compartment: "bg-amber-50 text-amber-700 border-amber-200",
  Detained: "bg-rose-50 text-rose-700 border-rose-200",
};

export function StatusPill({ status, testid }) {
  return (
    <Badge data-testid={testid} variant="outline" className={`rounded-full font-medium ${PILL[status] || "bg-slate-50 text-slate-600"}`}>
      {status || "—"}
    </Badge>
  );
}

export function Empty({ text = "Nothing here yet", testid }) {
  return (
    <div data-testid={testid} className="flex flex-col items-center justify-center gap-2 py-8 text-sm text-slate-400">
      <Inbox className="h-6 w-6" aria-hidden />
      {text}
    </div>
  );
}

export function Field({ label, children }) {
  return (
    <label className="grid gap-1.5 text-sm">
      <span className="text-xs font-medium text-slate-600">{label}</span>
      {children}
    </label>
  );
}

export function Panel({ title, action, children, className = "", testid }) {
  return (
    <section data-testid={testid} className={`surface p-4 ${className}`}>
      {(title || action) && (
        <div className="mb-3 flex items-center justify-between gap-3">
          <h3 className="font-display text-sm font-bold text-[#1e1b4b]">{title}</h3>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export const fmtDate = (s) => (s ? new Date(s).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "—");
export const fmtDateTime = (s) => (s ? new Date(s).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");
