import { useState, useMemo } from "react";
import { toast } from "sonner";
import { Plus, Trash2, Check, NotebookPen } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, Field, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const CAT_TONE = {
  "Homework summary": "bg-indigo-50 text-indigo-700", "Class notes": "bg-sky-50 text-sky-700",
  "Teacher remark": "bg-violet-50 text-violet-700", "Behaviour observation": "bg-amber-50 text-amber-700",
  "Reminder": "bg-emerald-50 text-emerald-700",
};

function NewEntry({ cfg, scope, categories, onDone }) {
  const [open, setOpen] = useState(false);
  const today = new Date().toISOString().slice(0, 10);
  const blank = { grade_id: "", section_id: "", date: today, category: categories[0], title: "", content: "", subject_id: "" };
  const [f, setF] = useState(blank);
  const [who, setWho] = useState("all");
  const [picked, setPicked] = useState([]);
  const allSections = scope ? cfg.sortedSections.filter((s) => scope.secIds.includes(s.id)) : cfg.sortedSections;
  const grades = cfg.grades.filter((g) => allSections.some((s) => s.grade_id === g.id));
  const sections = f.grade_id ? allSections.filter((s) => s.grade_id === f.grade_id) : allSections;
  const single = f.section_id && f.section_id !== "__all";
  const { data: studs } = useApi(open && single && who === "pick" ? `/students?section_id=${f.section_id}` : null);
  const submit = async () => {
    const targets = f.section_id === "__all" ? sections.map((s) => s.id) : [f.section_id];
    try {
      for (const sid of targets) {
        await api.post("/diary", { section_id: sid, date: f.date, category: f.category, title: f.title, content: f.content,
          subject_id: f.subject_id === "none" ? "" : f.subject_id, student_ids: single && who === "pick" ? picked : [] });
      }
      toast.success(targets.length > 1 ? `Diary entry added to ${targets.length} sections` : "Diary entry added");
      setOpen(false); setF(blank); setWho("all"); setPicked([]); onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-diary-btn" className="rounded-xl bg-indigo-600"><Plus className="mr-2 h-4 w-4" /> New entry</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Add diary entry</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Class"><Select value={f.grade_id || "any"} onValueChange={(v) => { setF({ ...f, grade_id: v === "any" ? "" : v, section_id: "" }); setPicked([]); }}><SelectTrigger data-testid="diary-grade"><SelectValue placeholder="Class" /></SelectTrigger><SelectContent><SelectItem value="any">Any class</SelectItem>{grades.map((g) => <SelectItem key={g.id} value={g.id}>{g.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Section"><Select value={f.section_id} onValueChange={(v) => { setF({ ...f, section_id: v }); setPicked([]); if (v === "__all") setWho("all"); }}><SelectTrigger data-testid="diary-section"><SelectValue placeholder="Section" /></SelectTrigger><SelectContent>{f.grade_id && sections.length > 1 && <SelectItem value="__all">All sections of this class</SelectItem>}{sections.map((s) => <SelectItem key={s.id} value={s.id}>{cfg.sectionLabel(s.id)}</SelectItem>)}</SelectContent></Select></Field>
          {single && <div className="sm:col-span-2" data-testid="diary-recipients">
            <div className="mb-1.5 flex gap-1">{[["all", "Whole section"], ["pick", "Selected students"]].map(([k, l]) => <button key={k} type="button" onClick={() => setWho(k)} data-testid={`diary-who-${k}`} className={`rounded-full border px-3 py-1 text-xs ${who === k ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-200"}`}>{l}</button>)}</div>
            {who === "pick" && (!studs ? <div className="text-xs text-slate-400">Loading students…</div> : <div className="max-h-40 overflow-y-auto rounded-lg border border-slate-100 p-2">
              <label className="mb-1 flex items-center gap-2 text-xs font-semibold"><input type="checkbox" checked={picked.length === studs.length && studs.length > 0} onChange={(e) => setPicked(e.target.checked ? studs.map((s) => s.id) : [])} data-testid="diary-pick-all" />Select all ({picked.length}/{studs.length})</label>
              <div className="grid grid-cols-2 gap-1">{studs.map((s) => <label key={s.id} className="flex items-center gap-2 text-xs"><input type="checkbox" checked={picked.includes(s.id)} onChange={(e) => setPicked(e.target.checked ? [...picked, s.id] : picked.filter((x) => x !== s.id))} data-testid={`diary-pick-${s.id}`} />{s.name}</label>)}</div>
            </div>)}
          </div>}
          <Field label="Date"><Input data-testid="diary-date" type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} /></Field>
          <Field label="Category"><Select value={f.category} onValueChange={(v) => setF({ ...f, category: v })}><SelectTrigger data-testid="diary-category"><SelectValue /></SelectTrigger><SelectContent>{categories.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Subject (optional)"><Select value={f.subject_id || "none"} onValueChange={(v) => setF({ ...f, subject_id: v })}><SelectTrigger data-testid="diary-subject"><SelectValue placeholder="—" /></SelectTrigger><SelectContent><SelectItem value="none">—</SelectItem>{cfg.subjects.map((s) => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent></Select></Field>
          <div className="sm:col-span-2"><Field label="Title"><Input data-testid="diary-title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field></div>
          <div className="sm:col-span-2"><Field label="Details"><Textarea data-testid="diary-content" value={f.content} onChange={(e) => setF({ ...f, content: e.target.value })} /></Field></div>
        </div>
        <Button data-testid="diary-submit" onClick={submit} disabled={!f.section_id || !f.date || !f.title || (single && who === "pick" && !picked.length)} className="bg-indigo-600">Add entry</Button>
      </DialogContent>
    </Dialog>
  );
}

function EntryCard({ e, cfg, isStaff, isFamily, reload }) {
  const del = async () => {
    if (!window.confirm("Delete this entry?")) return;
    try { await api.delete(`/diary/${e.id}`); toast.success("Deleted"); reload(); } catch (err) { toast.error(errMsg(err)); }
  };
  const ack = async () => {
    const child = e.children?.[0];
    if (!child) return;
    try { await api.post(`/diary/${e.id}/ack`, { student_id: child.id }); toast.success("Acknowledged"); reload(); } catch (err) { toast.error(errMsg(err)); }
  };
  return (
    <Panel testid={`diary-${e.id}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${CAT_TONE[e.category] || "bg-slate-100 text-slate-600"}`} data-testid={`diary-cat-${e.id}`}>{e.category}</span>
            <span className="text-xs text-slate-400">{fmtDate(e.date)}</span>
          </div>
          <div className="mt-1 font-display text-sm font-bold text-[#1e1b4b]">{e.title}</div>
          <div className="text-xs text-slate-500">{cfg.sectionLabel(e.section_id)}{e.subject_id ? ` · ${cfg.subjectName(e.subject_id)}` : ""} · {e.teacher}</div>
          {e.student_count > 0 && <div className="mt-0.5 text-[11px] font-medium text-indigo-600" data-testid={`diary-for-${e.id}`}>For {isStaff ? `${e.student_count} student${e.student_count > 1 ? "s" : ""}: ${(e.student_names || []).slice(0, 4).join(", ")}${e.student_count > 4 ? "…" : ""}` : (e.children || []).map((c) => c.name.split(" ")[0]).join(", ")}</div>}
        </div>
        {isStaff && <button onClick={del} data-testid={`diary-del-${e.id}`} className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 className="h-4 w-4" /></button>}
      </div>
      {e.content && <p className="mt-2 whitespace-pre-wrap text-xs text-slate-600">{e.content}</p>}
      <div className="mt-3 flex items-center justify-between">
        {isStaff ? <span className="text-[11px] text-slate-400" data-testid={`diary-acks-${e.id}`}>{e.ack_count} acknowledged</span> : <span />}
        {isFamily && (e.my_ack
          ? <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600" data-testid={`diary-acked-${e.id}`}><Check className="h-3.5 w-3.5" /> Acknowledged</span>
          : <Button size="sm" variant="outline" data-testid={`diary-ack-${e.id}`} onClick={ack}>Acknowledge</Button>)}
      </div>
    </Panel>
  );
}

export default function Diary() {
  const { cfg: raw, isLoading, sortedSections, sectionLabel, subjectName, gradeName } = useConfig();
  const cfg = raw ? { ...raw, sortedSections, sectionLabel, subjectName, gradeName } : null;
  const { has, user } = useAuth();
  const isAdmin = has("institution_admin", "principal", "vice_principal", "campus_admin");
  const isStaff = isAdmin || has("teacher");
  const isFamily = has("parent", "student") && !isStaff;
  const isTeacherOnly = has("teacher") && !isAdmin;
  const scope = useMemo(() => {
    if (!raw || !isTeacherOnly) return null;
    const asg = (raw.assignments || []).filter((a) => a.teacher_id === user?.user_id);
    const classSecs = (raw.sections || []).filter((s) => s.class_teacher_id === user?.user_id).map((s) => s.id);
    const secIds = [...new Set([...asg.map((a) => a.section_id), ...classSecs])];
    return { secIds };
  }, [raw, isTeacherOnly, user]);
  const [section, setSection] = useState("");
  const qs = section ? `?section_id=${section}` : "";
  const { data, mutate } = useApi(`/diary${qs}`);
  if (isLoading || !cfg) return <Loader />;
  const categories = data?.categories || ["Homework summary"];
  const filterSections = scope ? cfg.sortedSections.filter((s) => scope.secIds.includes(s.id)) : cfg.sortedSections;
  return (
    <div>
      <PageHeader eyebrow="Daily diary" title={<span className="inline-flex items-center gap-2"><NotebookPen className="h-5 w-5 text-indigo-500" /> Student diary</span>}
        subtitle={isStaff ? "Share homework summaries, notes, remarks and reminders with parents." : "Daily updates from your class and subject teachers."}
        actions={isStaff && <NewEntry cfg={cfg} scope={scope} categories={categories} onDone={mutate} />} />
      {isStaff && (
        <div className="mb-4 flex flex-wrap gap-3">
          <Select value={section || "all"} onValueChange={(v) => setSection(v === "all" ? "" : v)}>
            <SelectTrigger data-testid="diary-section-filter" className="h-10 w-48 bg-white"><SelectValue placeholder="All sections" /></SelectTrigger>
            <SelectContent><SelectItem value="all">All sections</SelectItem>{filterSections.map((s) => <SelectItem key={s.id} value={s.id}>{cfg.sectionLabel(s.id)}</SelectItem>)}</SelectContent>
          </Select>
        </div>
      )}
      {!data ? <Loader /> : data.entries.length === 0 ? <Empty text="No diary entries yet" testid="diary-empty" /> : (
        <div className="grid gap-4 lg:grid-cols-2" data-testid="diary-list">
          {data.entries.map((e) => <EntryCard key={e.id} e={e} cfg={cfg} isStaff={isStaff} isFamily={isFamily} reload={mutate} />)}
        </div>
      )}
    </div>
  );
}
