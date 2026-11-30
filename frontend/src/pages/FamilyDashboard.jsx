import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { CalendarCheck, FileText, Bell, CalendarPlus, ClipboardList } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { GradeRing, studentArt } from "@/components/Playful";
import { kindFromType } from "@/lib/erpKind";
import { PageHeader, StatCard, Panel, Loader, Empty, StatusPill, Field, fmtDate, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { TodayTimetable, SubjectPerformance, MonthlyAttendance, ProfileCard, Onboarding } from "@/components/FamilyPanels";
import { ActivitiesPanel, OnlineClassesPanel, MessagesPanel } from "@/components/StudentExtras";
import HealthRecords, { HealthAlert } from "@/components/HealthRecords";
import { BirthdaysPanel, BirthdayPopup } from "@/components/Birthdays";
import { CertificatesPanel, ConsentPanel } from "@/components/Certificates";

const DOT = { Present: "bg-emerald-500", Absent: "bg-rose-500", Late: "bg-amber-500", Leave: "bg-indigo-500", "Half-Day": "bg-orange-400" };

export function LeaveDialog({ studentId, onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ from_date: "", to_date: "", type: "Casual", reason: "" });
  const submit = async () => {
    try {
      await api.post("/leaves", { ...f, student_id: studentId });
      toast.success("Leave request submitted");
      setOpen(false);
      onDone?.();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="apply-leave-btn" className="rounded-xl bg-indigo-600"><CalendarPlus className="mr-2 h-4 w-4" /> Apply for leave</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Apply for leave</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="From"><Input data-testid="leave-from-input" type="date" value={f.from_date} onChange={(e) => setF({ ...f, from_date: e.target.value })} /></Field>
            <Field label="To"><Input data-testid="leave-to-input" type="date" value={f.to_date} onChange={(e) => setF({ ...f, to_date: e.target.value })} /></Field>
          </div>
          <Field label="Type">
            <Select value={f.type} onValueChange={(v) => setF({ ...f, type: v })}>
              <SelectTrigger data-testid="leave-type-select"><SelectValue /></SelectTrigger>
              <SelectContent>{["Casual", "Medical", "Family emergency", "Religious", "Other"].map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent>
            </Select>
          </Field>
          <Field label="Reason"><Textarea data-testid="leave-reason-input" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></Field>
          <Button data-testid="leave-submit-btn" onClick={submit} disabled={!f.from_date || !f.to_date || !f.reason} className="bg-indigo-600">Submit request</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function ChildView({ c, idx = 0, isParent, reload }) {
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <TodayTimetable c={c} />
      <SubjectPerformance c={c} />
      <div className="space-y-6"><ProfileCard c={c} isParent={isParent} />{isParent && <Onboarding c={c} />}</div>
      <Panel title="Last 14 school days" className="lg:col-span-2" testid="child-attendance-strip">
        <div className="flex flex-wrap gap-2">
          {c.recent.map((a) => (
            <div key={a.date} className="flex w-12 flex-col items-center gap-1 rounded-lg border border-indigo-50 py-1.5 text-[10px] text-slate-500" title={a.status}>
              <span className={`h-3 w-3 rounded-full ${DOT[a.status] || "bg-slate-300"}`} />{a.date.slice(8)}/{a.date.slice(5, 7)}
            </div>
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-600">
          {Object.entries(c.attendance.counts).map(([k, v]) => <span key={k}><b>{v}</b> {k}</span>)}
        </div>
      </Panel>
      <MonthlyAttendance c={c} />
      <OnlineClassesPanel sectionId={c.section_id} />
      <BirthdaysPanel sectionId={c.section_id} />
      <MessagesPanel />
      <div className="lg:col-span-2"><ActivitiesPanel sid={c.id} key={`a-${c.id}`} /></div>
      <div className="lg:col-span-3"><HealthRecords sid={c.id} key={`h-${c.id}`} /></div>
      <CertificatesPanel sid={c.id} key={`c-${c.id}`} canIssue={false} />
      {isParent && <ConsentPanel sid={c.id} key={`cs-${c.id}`} />}
      <Panel title="Report cards" testid="child-report-cards" action={<Link to={`/app/report-cards?child=${idx}`} data-testid="child-rc-history-link" className="text-xs font-semibold text-indigo-600">Year-on-year →</Link>}>
        {c.report_cards.length === 0 ? <Empty text="No published report cards yet" /> : c.report_cards.map((r) => (
          <Link key={r.id} to={`/app/report-cards/${r.id}`} data-testid={`child-report-${r.id}`} className="lift mb-2 flex items-center justify-between rounded-xl border border-indigo-100 px-4 py-3">
            <div><div className="font-semibold">{r.academic_year}</div><div className="text-xs text-slate-500">Rank {r.rank ?? "—"}</div></div>
            <div className="font-display text-xl font-extrabold text-indigo-700">{r.overall?.percentage}%</div>
          </Link>
        ))}
      </Panel>
      <Panel title="Upcoming & recent exams" testid="child-exams">
        {c.exams.length === 0 ? <Empty /> : c.exams.map((e) => (
          <div key={e.id} className="flex items-center justify-between border-b border-indigo-50 py-2 text-sm last:border-0">
            <span className="flex items-center gap-2"><ClipboardList className="h-4 w-4 text-indigo-400" /> {e.name}</span><span className="text-xs text-slate-500">{fmtDate(e.start_date)}</span>
          </div>
        ))}
      </Panel>
      <Panel title="Leave requests" className="lg:col-span-2" testid="child-leaves" action={isParent && <LeaveDialog studentId={c.id} onDone={reload} />}>
        {c.leaves.length === 0 ? <Empty text="No leave requests" /> : c.leaves.map((l) => (
          <div key={l.id} className="flex items-center justify-between border-b border-indigo-50 py-2.5 text-sm last:border-0">
            <div><div className="font-medium">{fmtDate(l.from_date)} → {fmtDate(l.to_date)}</div><div className="text-xs text-slate-500">{l.type} · {l.reason}</div></div>
            <StatusPill status={l.status} />
          </div>
        ))}
      </Panel>
    </div>
  );
}

export default function FamilyDashboard() {
  const { data, mutate } = useApi("/dashboard/family");
  const { user, has } = useAuth();
  const [idx, setIdx] = useState(0);
  if (!data) return <Loader />;
  const c = data.children[idx];
  const isParent = has("parent");
  return (
    <div>
      <BirthdayPopup />
      <PageHeader hero art={studentArt(kindFromType(user.tenant?.type))} eyebrow={isParent ? "Parent portal" : "Student portal"} title={`Welcome, ${user.name.split(" ")[0]}`}
        badge={c && c.attendance?.percentage != null && <div className="flex items-center gap-3"><GradeRing pct={Math.round(c.attendance.percentage)} /><div className="text-sm leading-tight"><div className="text-white/80">{c.attendance.percentage >= 90 ? "You are Excellent," : "Keep it up,"}</div><div className="font-[Fredoka] text-lg font-semibold uppercase">{c.name} !!</div><div className="text-[11px] text-white/70">Attendance this year</div></div></div>}
        subtitle={isParent ? "Everything about your children at school, in one place." : "Your attendance, exams and results."} />
      {data.children.length === 0 ? <Empty text="No student is linked to your account yet. Please contact the school office." testid="no-children" /> : (
        <>
          {data.children.length > 1 && (
            <div className="mb-6 flex flex-wrap gap-2" data-testid="child-selector">
              {data.children.map((k, i) => (
                <button key={k.id} data-testid={`child-tab-${i}`} onClick={() => setIdx(i)}
                  className={`rounded-2xl border px-4 py-2.5 text-left transition-colors ${i === idx ? "border-indigo-600 bg-indigo-600 text-white" : "border-indigo-100 bg-white hover:border-indigo-300"}`}>
                  <div className="text-sm font-semibold">{k.name}</div><div className={`text-xs ${i === idx ? "text-indigo-100" : "text-slate-500"}`}>{k.class}</div>
                </button>
              ))}
            </div>
          )}
          <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard testid="child-today-status" label="Today" value={c.today || "Not marked"} icon={CalendarCheck} tone={c.today === "Absent" ? "rose" : "emerald"} hint={`${c.name} · ${c.class}`} />
            <StatCard testid="child-attendance-pct" label="Attendance (year)" value={c.attendance.percentage != null ? `${c.attendance.percentage}%` : "—"} icon={CalendarCheck} hint={`${c.attendance.total} days recorded`} />
            <StatCard testid="child-latest-result" label="Latest result" value={c.latest_card ? `${c.latest_card.overall?.percentage}%` : "—"} icon={FileText} tone="violet" />
            <StatCard testid="child-roll" label="Roll no." value={c.roll_no} icon={FileText} tone="sky" hint={c.admission_no} />
          </div>
          <HealthAlert sid={c.id} key={`ha-${c.id}`} />
          <ChildView c={c} idx={idx} isParent={isParent} reload={mutate} />
          <Panel title={<span className="flex items-center gap-2"><Bell className="h-4 w-4" /> Notifications</span>} className="mt-6" testid="family-notifications">
            {data.notifications.filter((n) => n.student_id === c.id).length === 0 ? <Empty text="No notifications" /> : data.notifications.filter((n) => n.student_id === c.id).map((n) => (
              <div key={n.id} className="border-b border-indigo-50 py-2.5 text-sm last:border-0"><div>{n.message}</div><div className="text-xs text-slate-400">{fmtDateTime(n.created_at)}</div></div>
            ))}
          </Panel>
        </>
      )}
    </div>
  );
}
