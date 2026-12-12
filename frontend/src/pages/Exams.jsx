import { useState, useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Plus, Lock, Unlock, Loader2, Save, CalendarClock } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, StatusPill, Field, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const TYPES = ["Unit Test", "Periodic Test", "Mid-Term", "Pre-Board", "Final", "Practical", "Internal Assessment", "Project"];

function Pick({ value, onChange, items, placeholder, testid, className = "w-44" }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger data-testid={testid} className={`h-10 rounded-xl bg-white ${className}`}><SelectValue placeholder={placeholder} /></SelectTrigger>
      <SelectContent>{items.map((i) => <SelectItem key={i.value} value={i.value}>{i.label}</SelectItem>)}</SelectContent>
    </Select>
  );
}

function NewExam({ cfg, onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ name: "", type: "Unit Test", grade_id: "", academic_year_id: cfg.academic_years.find((y) => y.is_current)?.id || "", max_marks: 25, weightage: 1, start_date: "" });
  const submit = async () => {
    try {
      await api.post("/exams", { ...f, max_marks: Number(f.max_marks), weightage: Number(f.weightage) });
      toast.success("Exam created");
      setOpen(false);
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-exam-btn" className="rounded-xl bg-indigo-600"><Plus className="mr-2 h-4 w-4" /> New exam</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Create exam</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Name"><Input data-testid="exam-name-input" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Type"><Pick testid="exam-type-select" className="w-full" value={f.type} onChange={(v) => setF({ ...f, type: v })} items={TYPES.map((t) => ({ value: t, label: t }))} /></Field>
          <Field label="Grade"><Pick testid="exam-grade-select" className="w-full" value={f.grade_id} onChange={(v) => setF({ ...f, grade_id: v })} placeholder="Grade" items={cfg.grades.map((g) => ({ value: g.id, label: g.name }))} /></Field>
          <Field label="Academic year"><Pick testid="exam-year-select" className="w-full" value={f.academic_year_id} onChange={(v) => setF({ ...f, academic_year_id: v })} items={cfg.academic_years.map((y) => ({ value: y.id, label: y.name }))} /></Field>
          <Field label="Max marks"><Input data-testid="exam-max-input" type="number" value={f.max_marks} onChange={(e) => setF({ ...f, max_marks: e.target.value })} /></Field>
          <Field label="Weightage"><Input data-testid="exam-weight-input" type="number" value={f.weightage} onChange={(e) => setF({ ...f, weightage: e.target.value })} /></Field>
          <Field label="Date"><Input data-testid="exam-date-input" type="date" value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} /></Field>
        </div>
        <Button data-testid="exam-submit-btn" onClick={submit} disabled={!f.name || !f.grade_id} className="bg-indigo-600">Create</Button>
      </DialogContent>
    </Dialog>
  );
}

function MarksGrid({ exam, section, subject }) {
  const { data, mutate } = useApi(exam && section && subject ? `/exams/${exam}/marks?section_id=${section}&subject_id=${subject}` : null);
  const [vals, setVals] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (data) setVals(Object.fromEntries(data.students.map((s) => [s.id, { marks: s.marks ?? "", absent: s.absent }])));
  }, [data]);
  if (!exam || !section || !subject) return <Empty text="Choose exam, section and subject to enter marks" />;
  if (!data) return <Loader />;
  const locked = data.exam.status === "Locked";
  const save = async () => {
    setBusy(true);
    try {
      await api.post(`/exams/${exam}/marks`, { section_id: section, subject_id: subject, entries: Object.entries(vals).filter(([, v]) => v.marks !== "" || v.absent).map(([student_id, v]) => ({ student_id, marks: v.absent ? null : Number(v.marks), absent: v.absent })) });
      toast.success("Marks saved");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Panel testid="marks-grid" title={`${data.exam.name} · out of ${data.exam.max_marks}`} action={<StatusPill status={data.exam.status} />}>
      <div className="divide-y divide-indigo-50">
        {data.students.map((s) => {
          const v = vals[s.id] || { marks: "", absent: false };
          const bad = v.marks !== "" && (Number(v.marks) < 0 || Number(v.marks) > data.exam.max_marks);
          return (
            <div key={s.id} className="flex items-center justify-between gap-3 py-2" data-testid={`marks-row-${s.id}`}>
              <span className="text-sm"><span className="mr-3 text-xs text-slate-400">{s.current.roll_no}</span>{s.name}</span>
              <div className="flex items-center gap-3">
                <label className="flex items-center gap-1 text-xs text-slate-500"><input type="checkbox" disabled={locked} checked={v.absent} onChange={(e) => setVals({ ...vals, [s.id]: { ...v, absent: e.target.checked } })} data-testid={`marks-absent-${s.id}`} /> Absent</label>
                <Input data-testid={`marks-input-${s.id}`} type="number" disabled={locked || v.absent} value={v.marks} onChange={(e) => setVals({ ...vals, [s.id]: { ...v, marks: e.target.value } })} className={`h-9 w-20 text-right ${bad ? "border-rose-400" : ""}`} />
              </div>
            </div>
          );
        })}
      </div>
      {!locked && <Button data-testid="marks-save-btn" onClick={save} disabled={busy} className="mt-4 bg-indigo-600">{busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />} Save marks</Button>}
    </Panel>
  );
}

function DatesheetDialog({ exam, cfg, onDone }) {
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState({});
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const subs = cfg.subjects.filter((s) => (s.grade_ids || []).includes(exam.grade_id));
  useEffect(() => {
    if (!open) { setLoaded(false); return; }
    api.get(`/exams/${exam.id}/datesheet`).then(({ data }) => {
      setRows(Object.fromEntries((data.entries || []).map((e) => [e.subject_id, { date: e.date || "", time: e.time || "", duration_min: e.duration_min || "", room: e.room || "" }])));
      setLoaded(true);
    }).catch((e) => { toast.error(errMsg(e)); setLoaded(true); });
  }, [open, exam.id]);
  const set = (sid, patch) => setRows((r) => ({ ...r, [sid]: { ...(r[sid] || {}), ...patch } }));
  const save = async () => {
    const dropped = Object.values(rows).filter((v) => !v.date && (v.time || v.room || v.duration_min)).length;
    if (dropped) toast.warning(`${dropped} subject(s) have a time or room but no date and will be skipped.`);
    setBusy(true);
    try {
      const entries = Object.entries(rows).filter(([, v]) => v.date).map(([subject_id, v]) => ({ subject_id, date: v.date, time: v.time || "", duration_min: Number(v.duration_min) || 0, room: v.room || "" }));
      await api.put(`/exams/${exam.id}/datesheet`, { entries });
      toast.success("Datesheet saved");
      setOpen(false);
      onDone?.();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><button data-testid={`exam-datesheet-${exam.id}`} className="rounded-lg p-1.5 text-slate-500 hover:bg-indigo-50" aria-label="Edit datesheet"><CalendarClock className="h-4 w-4" /></button></DialogTrigger>
      <DialogContent className="max-w-2xl">
        <DialogHeader><DialogTitle>Datesheet · {exam.name}</DialogTitle></DialogHeader>
        {subs.length === 0 ? <Empty text="No subjects configured for this grade" /> : !loaded ? <Loader /> : (
          <div className="max-h-[60vh] space-y-2 overflow-y-auto pr-1">
            {subs.map((s) => {
              const v = rows[s.id] || {};
              return (
                <div key={s.id} className="flex flex-wrap items-center gap-2 border-b border-indigo-50 pb-2" data-testid={`ds-row-${s.id}`}>
                  <div className="w-full text-sm font-medium sm:w-36">{s.name}</div>
                  <Input data-testid={`ds-date-${s.id}`} type="date" value={v.date || ""} onChange={(e) => set(s.id, { date: e.target.value })} className="h-8 w-36" />
                  <Input data-testid={`ds-time-${s.id}`} type="time" value={v.time || ""} onChange={(e) => set(s.id, { time: e.target.value })} className="h-8 w-28" />
                  <Input data-testid={`ds-dur-${s.id}`} type="number" placeholder="min" value={v.duration_min || ""} onChange={(e) => set(s.id, { duration_min: e.target.value })} className="h-8 w-16" />
                  <Input data-testid={`ds-room-${s.id}`} placeholder="Room" value={v.room || ""} onChange={(e) => set(s.id, { room: e.target.value })} className="h-8 w-24" />
                </div>
              );
            })}
          </div>
        )}
        <Button data-testid={`ds-save-${exam.id}`} onClick={save} disabled={busy || !loaded || subs.length === 0} className="bg-indigo-600">{busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />} Save datesheet</Button>
      </DialogContent>
    </Dialog>
  );
}

export default function Exams() {
  const [params] = useSearchParams();
  const { cfg, sectionLabel, sortedSections, subjectName, gradeName } = useConfig();
  const { has } = useAuth();
  const isManager = has("institution_admin", "principal");
  const { data: exams, mutate } = useApi("/exams");
  const { data: tdash } = useApi(!isManager ? "/dashboard/teacher" : null);
  const [section, setSection] = useState(params.get("section") || "");
  const [subject, setSubject] = useState(params.get("subject") || "");
  const [exam, setExam] = useState("");
  const sec = cfg?.sections.find((s) => s.id === section);
  const sectionItems = !cfg ? [] : (isManager ? sortedSections.map((s) => s.id) : [...new Set((tdash?.assignments || []).map((a) => a.section_id))]).map((id) => ({ value: id, label: sectionLabel(id) }));
  const subjectItems = !cfg ? [] : (isManager ? cfg.subjects.map((s) => s.id) : (tdash?.assignments || []).filter((a) => a.section_id === section).map((a) => a.subject_id))
    .filter((id) => !sec || (cfg.subjects.find((s) => s.id === id)?.grade_ids || []).includes(sec.grade_id)).map((id) => ({ value: id, label: subjectName(id) }));
  const examItems = !cfg || !exams ? [] : exams.filter((e) => !sec || e.grade_id === sec.grade_id).map((e) => ({ value: e.id, label: `${e.name} (${cfg.academic_years.find((y) => y.id === e.academic_year_id)?.name})` }));
  const firstSection = sectionItems[0]?.value || "";
  const firstSubject = subjectItems[0]?.value || "";
  const firstExam = examItems[0]?.value || "";
  const hasSubject = subjectItems.some((x) => x.value === subject);
  const hasExam = examItems.some((x) => x.value === exam);
  useEffect(() => {
    if (!section && firstSection) setSection(firstSection);
  }, [section, firstSection]);
  useEffect(() => {
    if (section && (!subject || !hasSubject) && firstSubject) setSubject(firstSubject);
  }, [section, subject, hasSubject, firstSubject]);
  useEffect(() => {
    if (section && (!exam || !hasExam) && firstExam) setExam(firstExam);
  }, [section, exam, hasExam, firstExam]);
  if (!cfg || !exams) return <Loader />;
  const lock = async (e) => {
    await api.post(`/exams/${e.id}/status/${e.status === "Locked" ? "unlock" : "lock"}`).catch((x) => toast.error(errMsg(x)));
    mutate();
  };
  return (
    <div>
      <PageHeader eyebrow="Examinations" title="Exams & marks entry" subtitle="Teachers enter marks only for their assigned subjects. Locked exams cannot be edited." actions={isManager && <NewExam cfg={cfg} onDone={mutate} />} />
      <div className="mb-6 flex flex-wrap gap-3">
        <Pick testid="marks-section-select" value={section} onChange={(v) => { setSection(v); setExam(""); }} placeholder="Section" items={sectionItems} />
        <Pick testid="marks-subject-select" value={subject} onChange={setSubject} placeholder="Subject" items={subjectItems} />
        <Pick testid="marks-exam-select" value={exam} onChange={setExam} placeholder="Exam" items={examItems} className="w-60" />
      </div>
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3"><MarksGrid exam={exam} section={section} subject={subject} key={`${exam}-${section}-${subject}`} /></div>
        <Panel title="All exams" className="lg:col-span-2" testid="exams-list">
          {exams.length === 0 ? <Empty /> : exams.map((e) => (
            <div key={e.id} className="flex items-center justify-between border-b border-indigo-50 py-2.5 text-sm last:border-0" data-testid={`exam-row-${e.id}`}>
              <div><div className="font-medium">{e.name} · {gradeName(e.grade_id)}</div><div className="text-xs text-slate-500">{e.type} · max {e.max_marks} · weight {e.weightage} · {fmtDate(e.start_date)}</div></div>
              <div className="flex items-center gap-2"><StatusPill status={e.status} />{isManager && <DatesheetDialog exam={e} cfg={cfg} onDone={mutate} />}{isManager && <button data-testid={`exam-lock-${e.id}`} onClick={() => lock(e)} className="rounded-lg p-1.5 text-slate-500 hover:bg-indigo-50" aria-label="Toggle lock">{e.status === "Locked" ? <Unlock className="h-4 w-4" /> : <Lock className="h-4 w-4" />}</button>}</div>
            </div>
          ))}
        </Panel>
      </div>
    </div>
  );
}
