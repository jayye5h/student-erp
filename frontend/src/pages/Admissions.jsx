import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Plus, Search, Sparkles, Clock, Link2 } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { PageHeader, Loader, Field, Panel } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { CustomFieldInputs, missingRequired } from "@/components/AdmissionForm";

const SLA_DAYS = 5;
const EMPTY = { student_name: "", dob: "", gender: "", parent_name: "", parent_mobile: "", parent_email: "", grade_id: "", source: "Walk-in", school: "", board: "", last_class: "" };

function NewLead({ sources, onDone }) {
  const { cfg } = useConfig();
  const { data: form } = useApi("/admissions/form");
  const [custom, setCustom] = useState({});
  const [open, setOpen] = useState(false);
  const [f, setF] = useState(EMPTY);
  const set = (k) => (e) => setF({ ...f, [k]: e?.target ? e.target.value : e });
  const submit = async () => {
    try {
      const { school, board, last_class, ...rest } = f;
      await api.post("/admissions/leads", { ...rest, custom, previous_school: school ? { school, board, last_class } : {} });
      toast.success("Enquiry created — acknowledgement logged");
      setOpen(false);
      setF(EMPTY);
      setCustom({});
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-lead-btn" disabled={!cfg} className="rounded-xl bg-indigo-600"><Plus className="mr-2 h-4 w-4" /> New enquiry</Button></DialogTrigger>
      <DialogContent className="max-w-2xl">
        <DialogHeader><DialogTitle>New admission enquiry</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Student name"><Input data-testid="lead-student-name-input" value={f.student_name} onChange={set("student_name")} /></Field>
          <Field label="Date of birth"><Input data-testid="lead-dob-input" type="date" value={f.dob} onChange={set("dob")} /></Field>
          <Field label="Gender">
            <Select value={f.gender} onValueChange={set("gender")}><SelectTrigger data-testid="lead-gender-select"><SelectValue placeholder="Select" /></SelectTrigger>
              <SelectContent>{["Female", "Male", "Other"].map((g) => <SelectItem key={g} value={g}>{g}</SelectItem>)}</SelectContent></Select>
          </Field>
          <Field label="Grade applied for">
            <Select value={f.grade_id} onValueChange={set("grade_id")}><SelectTrigger data-testid="lead-grade-select"><SelectValue placeholder="Select grade" /></SelectTrigger>
              <SelectContent>{cfg?.grades.map((g) => <SelectItem key={g.id} value={g.id}>{g.name}</SelectItem>)}</SelectContent></Select>
          </Field>
          <Field label="Parent / guardian name"><Input data-testid="lead-parent-name-input" value={f.parent_name} onChange={set("parent_name")} /></Field>
          <Field label="Parent mobile"><Input data-testid="lead-parent-mobile-input" value={f.parent_mobile} onChange={set("parent_mobile")} placeholder="+91" /></Field>
          <Field label="Parent email (used for portal access)"><Input data-testid="lead-parent-email-input" type="email" value={f.parent_email} onChange={set("parent_email")} /></Field>
          <Field label="Lead source">
            <Select value={f.source} onValueChange={set("source")}><SelectTrigger data-testid="lead-source-select"><SelectValue /></SelectTrigger>
              <SelectContent>{sources.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent></Select>
          </Field>
          <Field label="Previous school (optional)"><Input data-testid="lead-prev-school-input" value={f.school} onChange={set("school")} /></Field>
          <Field label="Previous board / last class"><div className="flex gap-2"><Input value={f.board} onChange={set("board")} placeholder="Board" /><Input value={f.last_class} onChange={set("last_class")} placeholder="Class" /></div></Field>
          <CustomFieldInputs fields={form?.fields} value={custom} onChange={setCustom} />
        </div>
        <Button data-testid="lead-submit-btn" onClick={submit} disabled={!f.student_name || !f.dob || !f.parent_name || !f.parent_mobile || !f.grade_id || missingRequired(form?.fields, custom)} className="mt-2 bg-indigo-600">Create enquiry</Button>
      </DialogContent>
    </Dialog>
  );
}

const daysSince = (iso) => Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);

function LeadCard({ l, gradeName }) {
  const last = l.stage_history?.[l.stage_history.length - 1];
  const d = last ? daysSince(last.at) : 0;
  const delayed = d > SLA_DAYS && !["Enrolled", "Rejected", "Withdrawn"].includes(l.stage);
  return (
    <Link to={`/app/admissions/${l.id}`} data-testid={`lead-card-${l.id}`} className={`lift block rounded-xl border bg-white p-3 ${delayed ? "border-rose-200" : "border-indigo-100"}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="text-sm font-semibold text-[#1e1b4b]">{l.student_name}</div>
        {l.ai_score != null && <span className="flex items-center gap-1 rounded-full bg-violet-50 px-2 py-0.5 text-[10px] font-bold text-violet-700"><Sparkles className="h-3 w-3" />{l.ai_score}</span>}
      </div>
      <div className="mt-1 text-xs text-slate-500">{gradeName(l.grade_id)} · {l.source}</div>
      <div className="mt-2 flex items-center justify-between text-[10px] text-slate-400">
        <span className="font-mono-ui">{l.ref}</span>
        <span className={`flex items-center gap-1 ${delayed ? "font-semibold text-rose-600" : ""}`}><Clock className="h-3 w-3" />{d}d</span>
      </div>
    </Link>
  );
}

function SeatMatrix() {
  const { data } = useApi("/admissions/stats");
  if (!data) return null;
  return (
    <Panel title="Seat availability" testid="seat-matrix" className="mt-6">
      <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {data.seats.map((s) => (
          <div key={s.section} className="rounded-xl border border-indigo-100 p-3 text-sm">
            <div className="font-semibold">{s.section}</div>
            <div className="mt-1 text-xs text-slate-500">{s.filled}/{s.capacity} filled · {s.available} free · {s.waitlisted} waitlisted</div>
            <div className="mt-2 h-1.5 rounded-full bg-indigo-50"><div className="h-1.5 rounded-full bg-indigo-500" style={{ width: `${(100 * s.filled) / s.capacity}%` }} /></div>
          </div>
        ))}
      </div>
    </Panel>
  );
}

export default function Admissions() {
  const [q, setQ] = useState("");
  const { data: meta } = useApi("/admissions/meta");
  const { data, mutate } = useApi(`/admissions/leads${q ? `?q=${encodeURIComponent(q)}` : ""}`);
  const { gradeName, cfg } = useConfig();
  if (!meta || !data) return <Loader />;
  const copyLink = () => {
    navigator.clipboard?.writeText(`${window.location.origin}/apply/${cfg?.tenant?.code}`);
    toast.success("Online admission form link copied");
  };
  const cols = [...meta.stages, ...meta.side_stages];
  return (
    <div>
      <PageHeader eyebrow="Admissions" title="Enquiry-to-enrolment pipeline" subtitle={`Cards turn red after ${SLA_DAYS} days in a stage. Open any card for the full applicant view.`}
        actions={<><div className="relative"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><Input data-testid="lead-search-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name, mobile, ref" className="h-10 w-64 rounded-xl pl-9" /></div><Button variant="outline" data-testid="copy-form-link-btn" onClick={copyLink} disabled={!cfg} className="rounded-xl"><Link2 className="mr-2 h-4 w-4" /> Form link</Button><NewLead sources={meta.sources} onDone={mutate} /></>} />
      <div className="flex gap-4 overflow-x-auto pb-4" data-testid="kanban-board">
        {cols.map((c) => {
          const items = data.filter((l) => l.stage === c);
          return (
            <div key={c} className="w-64 shrink-0 rounded-2xl bg-indigo-50/50 p-3" data-testid={`kanban-col-${c.replace(/\W/g, "").toLowerCase()}`}>
              <div className="mb-3 flex items-center justify-between px-1">
                <span className="text-xs font-bold uppercase tracking-wider text-[#1e1b4b]">{c}</span>
                <span className="rounded-full bg-white px-2 py-0.5 text-xs font-semibold text-indigo-700">{items.length}</span>
              </div>
              <div className="space-y-2">{items.map((l) => <LeadCard key={l.id} l={l} gradeName={gradeName} />)}</div>
            </div>
          );
        })}
      </div>
      <SeatMatrix />
    </div>
  );
}
