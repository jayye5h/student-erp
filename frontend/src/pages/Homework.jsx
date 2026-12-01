import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { useState, useMemo } from "react";
import { toast } from "sonner";
import { Plus, Trash2, BookOpenCheck, Clock, AlertTriangle, Check } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, Field, StatusPill, fmtDate } from "@/components/common";
import { AttachmentInput, AttachmentList } from "@/components/Attachments";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

function NewHomework({ cfg, scope, onDone }) {
  const [open, setOpen] = useState(false);
  const blank = { section_id: "", subject_id: "", title: "", description: "", due_date: "", max_marks: "", recurring: "None" };
  const [f, setF] = useState(blank);
  const [attachments, setAttachments] = useState([]);
  const sections = scope ? cfg.sortedSections.filter((s) => (scope.subjBySec[s.id] || []).length) : cfg.sortedSections;
  const subjects = scope && f.section_id ? cfg.subjects.filter((s) => (scope.subjBySec[f.section_id] || []).includes(s.id)) : cfg.subjects;
  const submit = async () => {
    try {
      await api.post("/homework", { ...f, max_marks: f.max_marks ? Number(f.max_marks) : null, attachments });
      toast.success("Homework assigned");
      setOpen(false); setF(blank); setAttachments([]); onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-homework-btn" className="rounded-xl bg-indigo-600"><Plus className="mr-2 h-4 w-4" /> Assign homework</Button></DialogTrigger>
      <DialogContent className="max-w-xl">
        <DialogHeader><DialogTitle>Assign homework</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Section"><Select value={f.section_id} onValueChange={(v) => setF({ ...f, section_id: v, subject_id: "" })}><SelectTrigger data-testid="hw-section"><SelectValue placeholder="Section" /></SelectTrigger><SelectContent>{sections.map((s) => <SelectItem key={s.id} value={s.id}>{cfg.sectionLabel(s.id)}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Subject"><Select value={f.subject_id} onValueChange={(v) => setF({ ...f, subject_id: v })}><SelectTrigger data-testid="hw-subject"><SelectValue placeholder="Subject" /></SelectTrigger><SelectContent>{subjects.map((s) => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent></Select></Field>
          <div className="sm:col-span-2"><Field label="Title"><Input data-testid="hw-title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field></div>
          <div className="sm:col-span-2"><Field label="Instructions"><Textarea data-testid="hw-desc" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field></div>
          <Field label="Due date"><Input data-testid="hw-due" type="date" value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} /></Field>
          <Field label="Max marks (optional)"><Input data-testid="hw-marks" type="number" value={f.max_marks} onChange={(e) => setF({ ...f, max_marks: e.target.value })} /></Field>
          <Field label="Repeats"><Select value={f.recurring} onValueChange={(v) => setF({ ...f, recurring: v })}><SelectTrigger data-testid="hw-recurring"><SelectValue /></SelectTrigger><SelectContent>{["None", "Daily", "Weekly"].map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent></Select></Field>
          <div className="sm:col-span-2"><Field label="Attachments"><AttachmentInput attachments={attachments} setAttachments={setAttachments} testid="hw-attach" /></Field></div>
        </div>
        <Button data-testid="hw-submit" onClick={submit} disabled={!f.section_id || !f.subject_id || !f.title || !f.due_date} className="bg-indigo-600">Assign</Button>
      </DialogContent>
    </Dialog>
  );
}

function SubmitDialog({ hw, child, onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ text: "", link: "" });
  const [attachments, setAttachments] = useState([]);
  const submit = async () => {
    try {
      await api.post(`/homework/${hw.id}/submit`, { student_id: child.id, ...f, attachments });
      toast.success("Submitted");
      setOpen(false); onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button size="sm" data-testid={`hw-submit-open-${hw.id}`} className="bg-indigo-600">Submit</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Submit — {hw.title}</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Answer / notes"><Textarea data-testid="hw-sub-text" value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} /></Field>
          <Field label="Link (optional)"><Input data-testid="hw-sub-link" value={f.link} onChange={(e) => setF({ ...f, link: e.target.value })} placeholder="https://" /></Field>
          <Field label="Files"><AttachmentInput attachments={attachments} setAttachments={setAttachments} testid="hw-sub-attach" /></Field>
          <Button data-testid="hw-sub-submit" onClick={submit} className="bg-indigo-600">Submit homework</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function EvaluateRow({ hw, sub, onDone }) {
  const [marks, setMarks] = useState(sub.marks ?? "");
  const [comments, setComments] = useState(sub.comments ?? "");
  const act = async (action) => {
    try {
      await api.post(`/homework/${hw.id}/evaluate`, { student_id: sub.student_id, action, marks: marks === "" ? null : Number(marks), comments });
      toast.success(action === "return" ? "Returned for revision" : "Saved");
      onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="border-b border-indigo-50 py-2.5 last:border-0" data-testid={`sub-row-${sub.id}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-sm font-semibold text-[#1e1b4b]">{sub.student_name} {sub.late && <span className="ml-1 inline-flex items-center gap-0.5 text-[11px] text-amber-600"><Clock className="h-3 w-3" />Late</span>}</div>
        <StatusPill status={sub.status} testid={`sub-status-${sub.id}`} />
      </div>
      {sub.text && <p className="mt-1 text-xs text-slate-600">{sub.text}</p>}
      {sub.link && <a href={sub.link} target="_blank" rel="noreferrer" className="text-xs text-indigo-600 underline">{sub.link}</a>}
      <AttachmentList attachments={sub.attachments} testid={`sub-attach-${sub.id}`} />
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {hw.max_marks != null && <Input data-testid={`sub-marks-${sub.id}`} type="number" value={marks} onChange={(e) => setMarks(e.target.value)} placeholder={`/${hw.max_marks}`} className="h-8 w-24" />}
        <Input data-testid={`sub-comment-${sub.id}`} value={comments} onChange={(e) => setComments(e.target.value)} placeholder="Comment" className="h-8 flex-1 min-w-[140px]" />
        <Button size="sm" data-testid={`sub-eval-${sub.id}`} onClick={() => act("evaluate")} className="bg-emerald-600">Save</Button>
        <Button size="sm" variant="outline" data-testid={`sub-return-${sub.id}`} onClick={() => act("return")}>Return</Button>
      </div>
    </div>
  );
}

function SubmissionsPanel({ hw }) {
  const { data, mutate } = useApi(`/homework/${hw.id}/submissions`);
  if (!data) return <Loader />;
  return data.length === 0 ? <Empty text="No submissions yet" testid={`subs-empty-${hw.id}`} /> : (
    <div data-testid={`subs-list-${hw.id}`}>{data.map((s) => <EvaluateRow key={s.id} hw={hw} sub={s} onDone={mutate} />)}</div>
  );
}

function HomeworkCard({ hw, cfg, isStaff, reload }) {
  const [openSubs, setOpenSubs] = useState(false);
  const del = async () => {
    if (!window.confirm("Delete this homework?")) return;
    try { await api.delete(`/homework/${hw.id}`); toast.success("Deleted"); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  const close = async () => {
    try { await api.patch(`/homework/${hw.id}`, { status: hw.status === "Open" ? "Closed" : "Open" }); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  const mySub = hw.my_submissions?.[0];
  const child = hw.children?.[0];
  return (
    <Panel testid={`hw-${hw.id}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="font-display text-sm font-bold text-[#1e1b4b]">{hw.title}</div>
          <div className="text-xs text-slate-500">{cfg.subjectName(hw.subject_id)} · {cfg.sectionLabel(hw.section_id)} · due {fmtDate(hw.due_date)}</div>
        </div>
        <div className="flex items-center gap-2">
          <StatusPill status={hw.status} testid={`hw-status-${hw.id}`} />
          {isStaff && <button onClick={del} data-testid={`hw-del-${hw.id}`} className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 className="h-4 w-4" /></button>}
        </div>
      </div>
      {hw.description && <p className="mt-2 text-xs text-slate-600">{hw.description}</p>}
      <AttachmentList attachments={hw.attachments} testid={`hw-attach-${hw.id}`} />
      {hw.max_marks != null && <div className="mt-2 text-[11px] text-slate-500">Max marks: {hw.max_marks}</div>}
      {isStaff ? (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" data-testid={`hw-view-subs-${hw.id}`} onClick={() => setOpenSubs((o) => !o)}>
            <BookOpenCheck className="mr-1 h-4 w-4" /> Submissions ({hw.submission_count})
          </Button>
          <Button size="sm" variant="ghost" data-testid={`hw-toggle-${hw.id}`} onClick={close}>{hw.status === "Open" ? "Close" : "Reopen"}</Button>
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {mySub ? (
            <>
              <StatusPill status={mySub.status} testid={`hw-mystatus-${hw.id}`} />
              {mySub.marks != null && <span className="text-xs font-semibold text-indigo-700">{mySub.marks}{hw.max_marks != null ? `/${hw.max_marks}` : ""}</span>}
              {mySub.status !== "Evaluated" && hw.status === "Open" && child && <SubmitDialog hw={hw} child={child} onDone={reload} />}
            </>
          ) : hw.status === "Open" && child ? <SubmitDialog hw={hw} child={child} onDone={reload} />
            : <span className="inline-flex items-center gap-1 text-xs text-slate-400"><AlertTriangle className="h-3 w-3" />{hw.status === "Open" ? "Not submitted" : "Closed"}</span>}
        </div>
      )}
      {openSubs && <div className="mt-3 border-t border-indigo-50 pt-3"><SubmissionsPanel hw={hw} /></div>}
    </Panel>
  );
}

export default function Homework() {
  const { cfg: raw, isLoading, sortedSections, sectionLabel, subjectName, gradeName } = useConfig();
  const cfg = raw ? { ...raw, sortedSections, sectionLabel, subjectName, gradeName } : null;
  const { has, user } = useAuth();
  const isAdmin = has("institution_admin", "principal", "vice_principal", "campus_admin");
  const isStaff = isAdmin || has("teacher");
  const isTeacherOnly = has("teacher") && !isAdmin;
  const scope = useMemo(() => {
    if (!raw || !isTeacherOnly) return null;
    const asg = (raw.assignments || []).filter((a) => a.teacher_id === user?.user_id);
    const classSecs = (raw.sections || []).filter((s) => s.class_teacher_id === user?.user_id).map((s) => s.id);
    const secIds = [...new Set([...asg.map((a) => a.section_id), ...classSecs])];
    const subjBySec = {};
    asg.forEach((a) => { (subjBySec[a.section_id] = subjBySec[a.section_id] || []).push(a.subject_id); });
    const gradeIds = [...new Set(secIds.map((id) => (raw.sections.find((s) => s.id === id) || {}).grade_id).filter(Boolean))];
    return { secIds, subjBySec, gradeIds };
  }, [raw, isTeacherOnly, user]);
  const [section, setSection] = useState("");
  const qs = section ? `?section_id=${section}` : "";
  const { data: hwRaw, mutate } = useApi(`/homework${qs}`);
  const cf = useChildFilter();
  const data = hwRaw && cf.isParent && cf.childId ? hwRaw.filter((hw) => hw.children?.some((c) => c.id === cf.childId))
    .map((hw) => ({ ...hw, children: hw.children.filter((c) => c.id === cf.childId), my_submissions: (hw.my_submissions || []).filter((s) => s.student_id === cf.childId) })) : hwRaw;
  if (isLoading || !cfg) return <Loader />;
  const filterSections = scope ? cfg.sortedSections.filter((s) => scope.secIds.includes(s.id)) : cfg.sortedSections;
  return (
    <div>
      <PageHeader eyebrow="Learning" title="Homework & assignments"
        subtitle={isStaff ? "Assign work, track submissions and evaluate." : "What's due, and your submissions."}
        actions={isStaff && <NewHomework cfg={cfg} scope={scope} onDone={mutate} />} />
      <ChildFilter f={cf} />
      {isStaff && (
        <div className="mb-4 flex flex-wrap gap-3">
          <Select value={section || "all"} onValueChange={(v) => setSection(v === "all" ? "" : v)}>
            <SelectTrigger data-testid="hw-section-filter" className="h-10 w-48 bg-white"><SelectValue placeholder="All sections" /></SelectTrigger>
            <SelectContent><SelectItem value="all">All sections</SelectItem>{filterSections.map((s) => <SelectItem key={s.id} value={s.id}>{cfg.sectionLabel(s.id)}</SelectItem>)}</SelectContent>
          </Select>
        </div>
      )}
      {!data ? <Loader /> : data.length === 0 ? <Empty text="No homework yet" testid="homework-empty" /> : (
        <div className="grid items-start gap-4 lg:grid-cols-2" data-testid="homework-list">
          {data.map((hw) => <HomeworkCard key={hw.id} hw={hw} cfg={cfg} isStaff={isStaff} reload={mutate} />)}
        </div>
      )}
    </div>
  );
}
