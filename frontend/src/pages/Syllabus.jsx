import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { useState } from "react";
import { toast } from "sonner";
import { Plus, Trash2 } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, Field } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const STATUSES = ["Planned", "In Progress", "Completed"];
const STATUS_TONE = { Planned: "bg-slate-100 text-slate-600", "In Progress": "bg-amber-100 text-amber-700", Completed: "bg-emerald-100 text-emerald-700" };

function ProgressBar({ pct }) {
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-indigo-50">
      <div className="h-full rounded-full bg-indigo-500 transition-all" style={{ width: `${pct}%` }} />
    </div>
  );
}

function StatusSelect({ value, onChange, testid }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger data-testid={testid} className="h-7 w-32 text-xs"><SelectValue /></SelectTrigger>
      <SelectContent>{STATUSES.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent>
    </Select>
  );
}

function NewUnit({ cfg, onDone }) {
  const [open, setOpen] = useState(false);
  const yr = cfg.academic_years.find((y) => y.is_current)?.id || "";
  const blank = { grade_id: "", subject_id: "", academic_year_id: yr, title: "", description: "", topics: "" };
  const [f, setF] = useState(blank);
  const subjects = cfg.subjects.filter((s) => !f.grade_id || (s.grade_ids || []).includes(f.grade_id));
  const submit = async () => {
    try {
      const topics = f.topics.split("\n").map((t) => t.trim()).filter(Boolean).map((title) => ({ title }));
      await api.post("/syllabus", { ...f, topics });
      toast.success("Unit added");
      setOpen(false);
      setF(blank);
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-unit-btn" className="rounded-xl bg-indigo-600"><Plus className="mr-2 h-4 w-4" /> New unit</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Add syllabus unit</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Grade"><Select value={f.grade_id} onValueChange={(v) => setF({ ...f, grade_id: v, subject_id: "" })}><SelectTrigger data-testid="unit-grade-select"><SelectValue placeholder="Grade" /></SelectTrigger><SelectContent>{cfg.grades.map((g) => <SelectItem key={g.id} value={g.id}>{g.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Subject"><Select value={f.subject_id} onValueChange={(v) => setF({ ...f, subject_id: v })}><SelectTrigger data-testid="unit-subject-select"><SelectValue placeholder="Subject" /></SelectTrigger><SelectContent>{subjects.map((s) => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Academic year"><Select value={f.academic_year_id} onValueChange={(v) => setF({ ...f, academic_year_id: v })}><SelectTrigger data-testid="unit-year-select"><SelectValue /></SelectTrigger><SelectContent>{cfg.academic_years.map((y) => <SelectItem key={y.id} value={y.id}>{y.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Unit title"><Input data-testid="unit-title-input" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <div className="sm:col-span-2"><Field label="Description"><Textarea data-testid="unit-desc-input" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field></div>
          <div className="sm:col-span-2"><Field label="Topics (one per line)"><Textarea data-testid="unit-topics-input" value={f.topics} onChange={(e) => setF({ ...f, topics: e.target.value })} placeholder={"Introduction\nKey concepts\nRevision"} /></Field></div>
        </div>
        <Button data-testid="unit-submit-btn" onClick={submit} disabled={!f.grade_id || !f.subject_id || !f.title || !f.academic_year_id} className="bg-indigo-600">Add unit</Button>
      </DialogContent>
    </Dialog>
  );
}

function UnitCard({ u, canManage, gradeName, subjectName, reload }) {
  const patch = async (body) => {
    try { await api.patch(`/syllabus/${u.id}`, body); reload(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  const del = async () => {
    if (!window.confirm("Delete this unit?")) return;
    try { await api.delete(`/syllabus/${u.id}`); toast.success("Unit deleted"); reload(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Panel testid={`unit-${u.id}`}>
      <div className="mb-2 flex items-start justify-between gap-3">
        <div>
          <div className="font-display text-sm font-bold text-[#1e1b4b]">{u.title}</div>
          <div className="text-xs text-slate-500">{subjectName(u.subject_id)} · {gradeName(u.grade_id)}</div>
        </div>
        <div className="flex items-center gap-2">
          {canManage
            ? <StatusSelect value={u.status} testid={`unit-status-${u.id}`} onChange={(v) => patch({ status: v })} />
            : <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${STATUS_TONE[u.status]}`} data-testid={`unit-status-${u.id}`}>{u.status}</span>}
          {canManage && <button onClick={del} data-testid={`unit-del-${u.id}`} className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600" aria-label="Delete"><Trash2 className="h-4 w-4" /></button>}
        </div>
      </div>
      {u.description && <p className="mb-2 text-xs text-slate-500">{u.description}</p>}
      <div className="mb-3 flex items-center gap-2"><ProgressBar pct={u.progress} /><span className="text-xs font-semibold text-indigo-700" data-testid={`unit-progress-${u.id}`}>{u.progress}%</span></div>
      {(u.topics || []).length > 0 && (
        <div className="divide-y divide-indigo-50">
          {u.topics.map((t) => (
            <div key={t.id} className="flex items-center justify-between gap-2 py-1.5 text-sm" data-testid={`topic-${u.id}-${t.id}`}>
              <span>{t.title}{t.planned_date ? <span className="ml-2 text-xs text-slate-400">{t.planned_date}</span> : null}</span>
              {canManage
                ? <StatusSelect value={t.status} testid={`topic-status-${u.id}-${t.id}`} onChange={(v) => patch({ topic_id: t.id, topic_status: v })} />
                : <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${STATUS_TONE[t.status]}`}>{t.status}</span>}
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}

export default function Syllabus() {
  const { cfg, gradeName, subjectName } = useConfig();
  const { has } = useAuth();
  const canManage = has("institution_admin", "principal", "vice_principal", "department_head", "teacher");
  const [grade, setGrade] = useState("");
  const [subject, setSubject] = useState("");
  const cf = useChildFilter();
  const g = cf.isParent ? cf.child?.current?.grade_id || "" : grade;
  const qs = [g && `grade_id=${g}`, subject && `subject_id=${subject}`].filter(Boolean).join("&");
  const { data, mutate } = useApi(cf.ready ? `/syllabus${qs ? `?${qs}` : ""}` : null);
  if (!cfg) return <Loader />;
  return (
    <div>
      <PageHeader eyebrow="Curriculum" title="Syllabus & progress" subtitle={canManage ? "Plan units and topics, then track completion through the term." : "Track how much of the syllabus has been covered."}
        actions={canManage && <NewUnit cfg={cfg} onDone={mutate} />} />
      <ChildFilter f={cf} />
      {canManage && (
        <div className="mb-4 flex flex-wrap gap-3">
          <Select value={grade || "all"} onValueChange={(v) => setGrade(v === "all" ? "" : v)}><SelectTrigger data-testid="syllabus-grade-filter" className="h-10 w-44 bg-white"><SelectValue placeholder="All grades" /></SelectTrigger><SelectContent><SelectItem value="all">All grades</SelectItem>{cfg.grades.map((g) => <SelectItem key={g.id} value={g.id}>{g.name}</SelectItem>)}</SelectContent></Select>
          <Select value={subject || "all"} onValueChange={(v) => setSubject(v === "all" ? "" : v)}><SelectTrigger data-testid="syllabus-subject-filter" className="h-10 w-44 bg-white"><SelectValue placeholder="All subjects" /></SelectTrigger><SelectContent><SelectItem value="all">All subjects</SelectItem>{cfg.subjects.map((s) => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent></Select>
        </div>
      )}
      {!data ? <Loader /> : data.length === 0 ? <Empty text="No syllabus units yet" testid="syllabus-empty" /> : (
        <div className="grid gap-4 lg:grid-cols-2" data-testid="syllabus-list">
          {data.map((u) => <UnitCard key={u.id} u={u} canManage={canManage} gradeName={gradeName} subjectName={subjectName} reload={mutate} />)}
        </div>
      )}
    </div>
  );
}
