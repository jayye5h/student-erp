import { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { BedDouble, Home, ShieldAlert, Syringe, Pill, Search, Plus, HeartPulse } from "lucide-react";
import { useApi, api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, StatCard, Panel, Loader, Empty, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import HealthRecords, { HealthForm, visitFields, visitPayload } from "@/components/HealthRecords";

const OUT = { "Returned to class": "text-emerald-700 bg-emerald-50", "Rested & returned": "text-sky-700 bg-sky-50", "Sent home": "text-amber-800 bg-amber-50",
  "Picked up by parent": "text-amber-800 bg-amber-50", "Referred to hospital": "text-rose-700 bg-rose-50" };

function StudentPicker({ onPick }) {
  const [q, setQ] = useState("");
  const { data } = useApi(q.trim().length >= 2 ? `/students?q=${encodeURIComponent(q.trim())}&status=Active` : null);
  return (
    <div className="relative">
      <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
      <Input data-testid="health-student-search" placeholder="Find a student by name or admission no." value={q} onChange={(e) => setQ(e.target.value)} className="pl-9" />
      {q.trim().length >= 2 && (
        <div className="absolute z-20 mt-1 max-h-72 w-full overflow-y-auto rounded-xl border border-indigo-100 bg-white shadow-lg">
          {!data ? <div className="p-3 text-xs text-slate-400">Searching…</div> : data.length === 0 ? <div className="p-3 text-xs text-slate-400">No students found</div> : data.slice(0, 12).map((s) => (
            <button key={s.id} data-testid={`health-pick-${s.id}`} onClick={() => { onPick(s); setQ(""); }} className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-indigo-50">
              <span className="font-medium">{s.name}</span><span className="text-xs text-slate-500">{s.admission_no}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function HealthRoom() {
  const { data, mutate } = useApi("/health-room/overview");
  const [student, setStudent] = useState(null);
  const [open, setOpen] = useState(null);
  if (!data) return <Loader />;
  const s = data.stats;
  const today = new Date().toISOString().slice(0, 10);
  const todays = data.visits.filter((v) => v.date === today);
  const logVisit = async (f) => {
    await api.post(`/health/${student.id}/visits`, visitPayload(f));
    toast.success(f.notify_parent ? "Visit logged — parent alerted by app, SMS and email" : "Visit logged");
    mutate();
  };
  return (
    <div>
      <PageHeader eyebrow="Health room" title="Student health" subtitle="Sick-room visits, allergies, check-ups, vaccinations and medicines — parents see their own child's record." />
      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-6">
        <StatCard testid="hs-visits-today" label="Visits today" value={s.visits_today} icon={BedDouble} />
        <StatCard testid="hs-visits-week" label="Visits (7 days)" value={s.visits_week} icon={BedDouble} tone="sky" />
        <StatCard testid="hs-sent-home" label="Sent home (7 days)" value={s.sent_home_week} icon={Home} tone="amber" />
        <StatCard testid="hs-severe" label="Severe allergies" value={s.severe_allergies} icon={ShieldAlert} tone="rose" hint={`${s.unverified_allergies} awaiting verification`} />
        <StatCard testid="hs-vax-due" label="Vaccines due" value={s.vaccines_due} icon={Syringe} tone="violet" />
        <StatCard testid="hs-meds" label="Medicines (7 days)" value={s.medicines_week} icon={Pill} tone="emerald" />
      </div>

      <Panel title="Log a sick-room visit" className="mb-5" testid="health-log-panel">
        <div className="grid gap-3 md:grid-cols-[1fr_auto] md:items-center">
          <StudentPicker onPick={setStudent} />
          {student && (
            <div className="flex flex-wrap items-center gap-2" data-testid="health-picked">
              <span className="rounded-lg bg-indigo-50 px-3 py-2 text-sm font-semibold text-indigo-800">{student.name}</span>
              <HealthForm testid="room-visit-form" title={`Sick-room visit — ${student.name}`} onSubmit={logVisit} fields={visitFields(data.options)}
                trigger={<Button className="bg-indigo-600" data-testid="room-visit-btn"><Plus className="mr-1 h-4 w-4" /> Log visit</Button>} />
              <Button variant="outline" data-testid="room-open-record" onClick={() => setOpen(student.id)}>Full record</Button>
            </div>
          )}
        </div>
      </Panel>

      <div className="grid gap-5 lg:grid-cols-3">
        <Panel title={`Today's visits (${todays.length})`} className="lg:col-span-2" testid="health-today">
          {data.visits.length === 0 ? <Empty text="No visits in the last 30 days" /> : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead><tr className="border-b border-indigo-100 text-left text-[11px] uppercase tracking-wider text-slate-500"><th className="py-2 pr-3">When</th><th className="pr-3">Student</th><th className="pr-3">Complaint</th><th className="pr-3">Temp</th><th className="pr-3">Outcome</th><th>Parent</th></tr></thead>
                <tbody>{(todays.length ? todays : data.visits).slice(0, 25).map((v) => (
                  <tr key={v.id} className="cursor-pointer border-b border-indigo-50 hover:bg-indigo-50/40" onClick={() => setOpen(v.student_id)} data-testid={`room-visit-${v.id}`}>
                    <td className="py-2 pr-3 whitespace-nowrap">{v.date === today ? "Today" : fmtDate(v.date)} {v.time_in}</td>
                    <td className="pr-3"><div className="font-semibold">{v.student_name}</div><div className="text-[10px] text-slate-400">{v.class}</div></td>
                    <td className="pr-3">{v.complaint}</td><td className="pr-3">{v.temperature_f ? `${v.temperature_f}°F` : "—"}</td>
                    <td className="pr-3"><span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${OUT[v.outcome]}`}>{v.outcome}</span></td>
                    <td>{v.parent_notified ? <span className="text-emerald-700">Alerted</span> : <span className="text-slate-400">—</span>}</td>
                  </tr>))}</tbody>
              </table>
              {!todays.length && <div className="mt-2 text-[11px] text-slate-400">No visits yet today — showing the last 30 days.</div>}
            </div>
          )}
        </Panel>
        <Panel title="Allergy register" testid="health-allergy-register">
          {data.allergies.length === 0 ? <Empty text="No allergies recorded" /> : (
            <div className="max-h-96 space-y-1.5 overflow-y-auto">
              {data.allergies.map((a) => (
                <button key={a.id} onClick={() => setOpen(a.student_id)} className="flex w-full items-center justify-between rounded-lg border border-indigo-50 px-2.5 py-1.5 text-left text-xs hover:bg-indigo-50/50">
                  <span><b>{a.student_name}</b> <span className="text-slate-400">{a.class}</span><div className="text-slate-600">{a.allergen} · {a.type}</div></span>
                  <span className="text-right"><span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${a.severity === "Severe" ? "bg-rose-100 text-rose-700" : a.severity === "Moderate" ? "bg-amber-100 text-amber-800" : "bg-emerald-50 text-emerald-700"}`}>{a.severity}</span>
                    {a.status === "Unverified" && <div className="mt-0.5 text-[10px] italic text-amber-700">unverified</div>}</span>
                </button>
              ))}
            </div>
          )}
        </Panel>
        <Panel title="Vaccinations due" testid="health-vax-due-list">
          {data.vaccinations_due.length === 0 ? <Empty text="Nothing due" /> : data.vaccinations_due.map((v) => (
            <button key={v.id} onClick={() => setOpen(v.student_id)} className="flex w-full items-center justify-between border-b border-indigo-50 py-1.5 text-left text-xs last:border-0">
              <span><b>{v.student_name}</b> <span className="text-slate-400">{v.class}</span><div>{v.vaccine} {v.dose}</div></span>
              <span className={v.status === "Overdue" ? "font-semibold text-rose-600" : "text-amber-700"}>{v.status} · {fmtDate(v.due_date)}</span>
            </button>
          ))}
        </Panel>
        <Panel title="Medicines given (7 days)" className="lg:col-span-2" testid="health-med-log">
          {data.medicines.length === 0 ? <Empty text="No medicines given this week" /> : data.medicines.map((m) => (
            <div key={m.id} className="flex items-center justify-between border-b border-indigo-50 py-1.5 text-xs last:border-0">
              <span><b>{m.student_name}</b> <span className="text-slate-400">{m.class}</span> · {m.medicine} {m.dose} · {m.reason}</span>
              <span className="text-slate-500">{fmtDate(m.date)} {m.time} · {m.parent_consent}</span>
            </div>
          ))}
        </Panel>
      </div>

      <Dialog open={!!open} onOpenChange={(o) => !o && setOpen(null)}>
        <DialogContent className="max-h-[92vh] overflow-y-auto sm:max-w-5xl">
          <DialogHeader><DialogTitle>Health record <Link to={`/app/students/${open}`} className="ml-2 text-xs font-normal text-indigo-600">Open student profile →</Link></DialogTitle></DialogHeader>
          {open && <HealthRecords sid={open} key={open} />}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function FamilyHealth() {
  const { data } = useApi("/dashboard/family");
  const { has } = useAuth();
  const [idx, setIdx] = useState(0);
  const kids = useMemo(() => data?.children || [], [data]);
  if (!data) return <Loader />;
  const c = kids[idx];
  return (
    <div>
      <PageHeader eyebrow={has("parent") ? "Parent portal" : "Student portal"} title="Health"
        subtitle={has("parent") ? "Your child's sick-room visits, allergies, check-ups, vaccinations, medicines and growth. Report an allergy and the school nurse will verify it." : "Your health record at school."} />
      {kids.length === 0 ? <Empty text="No student is linked to your account yet." /> : (
        <>
          {kids.length > 1 && (
            <div className="mb-5 flex flex-wrap gap-2" data-testid="health-child-selector">
              {kids.map((k, i) => (
                <button key={k.id} data-testid={`health-child-${i}`} onClick={() => setIdx(i)}
                  className={`rounded-xl border px-4 py-2 text-left text-sm ${i === idx ? "border-indigo-600 bg-indigo-600 text-white" : "border-indigo-100 bg-white"}`}>
                  <div className="font-semibold">{k.name}</div><div className={`text-xs ${i === idx ? "text-indigo-100" : "text-slate-500"}`}>{k.class}</div>
                </button>
              ))}
            </div>
          )}
          <HealthRecords sid={c.id} key={c.id} />
        </>
      )}
    </div>
  );
}

export default function HealthPage() {
  const { user, has } = useAuth();
  const staff = has("institution_admin", "principal", "health_officer");
  if (!user) return null;
  return staff ? <HealthRoom /> : has("parent", "student") ? <FamilyHealth /> : <Empty text={<span><HeartPulse className="mr-1 inline h-4 w-4" />Health records are restricted to the school nurse and administrators.</span>} />;
}
