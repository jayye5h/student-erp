import { useState, useEffect } from "react";
import { toast } from "sonner";
import { FileText, Download, Printer, KeyRound, CheckCircle2, Circle, Upload, Trash2, Clock, Award, Loader2 } from "lucide-react";
import { useApi, api, errMsg, assetUrl } from "@/lib/api";
import { PageHeader, Panel, Loader, Empty, Field } from "@/components/common";
import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";

const sel = "h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm focus:border-indigo-400 focus:outline-none";

async function uploadPdf(file) {
  if (!file) return "";
  if (file.type !== "application/pdf") throw new Error("Please choose a PDF file");
  if (file.size > 5_000_000) throw new Error("PDF must be under 5 MB");
  const fd = new FormData();
  fd.append("file", file);
  const { data } = await api.post("/uploads", fd, { headers: { "Content-Type": "multipart/form-data" } });
  return data.url;
}

export function printPdf(url) {
  const f = document.createElement("iframe");
  f.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0";
  f.src = assetUrl(url);
  f.onload = () => { try { f.contentWindow.focus(); f.contentWindow.print(); } catch { window.open(assetUrl(url), "_blank"); } setTimeout(() => f.remove(), 60000); };
  document.body.appendChild(f);
}

function UploadDialog({ groups, examTypes, onDone }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [f, setF] = useState({ group_id: "", subject: "", year: String(new Date().getFullYear() - 1), exam: examTypes[0], title: "", max_marks: "", duration_min: "" });
  const [file, setFile] = useState(null);
  const [sol, setSol] = useState(null);
  const g = groups.find((x) => x.id === f.group_id);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    if (!file) return toast.error("Choose the question paper PDF");
    setBusy(true);
    try {
      const file_url = await uploadPdf(file);
      const solution_url = await uploadPdf(sol);
      await api.post("/question-papers", { ...f, max_marks: f.max_marks ? Number(f.max_marks) : null, duration_min: f.duration_min ? Number(f.duration_min) : null, file_url, file_name: file.name, solution_url });
      toast.success("Question paper uploaded");
      setOpen(false); setFile(null); setSol(null); onDone();
    } catch (err) { toast.error(err.response ? errMsg(err) : err.message); } finally { setBusy(false); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button className="bg-indigo-600 hover:bg-indigo-700" data-testid="qp-upload-btn"><Upload className="mr-2 h-4 w-4" />Upload paper</Button></DialogTrigger>
      <DialogContent className="max-w-lg" data-testid="qp-upload-dialog">
        <DialogHeader><DialogTitle>Upload a past question paper</DialogTitle></DialogHeader>
        <form onSubmit={submit} className="grid gap-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Class / course"><select required className={sel} value={f.group_id} onChange={(e) => setF({ ...f, group_id: e.target.value, subject: "" })} data-testid="qp-group"><option value="">Select…</option>{groups.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></Field>
            <Field label="Subject"><select required className={sel} value={f.subject} onChange={set("subject")} data-testid="qp-subject"><option value="">Select…</option>{(g?.subjects || []).map((s) => <option key={s}>{s}</option>)}</select></Field>
            <Field label="Year / session"><Input required value={f.year} onChange={set("year")} placeholder="2025-26" data-testid="qp-year" /></Field>
            <Field label="Exam"><select className={sel} value={f.exam} onChange={set("exam")} data-testid="qp-exam">{examTypes.map((x) => <option key={x}>{x}</option>)}</select></Field>
            <Field label="Max marks"><Input type="number" min="1" value={f.max_marks} onChange={set("max_marks")} data-testid="qp-marks" /></Field>
            <Field label="Duration (min)"><Input type="number" min="5" value={f.duration_min} onChange={set("duration_min")} data-testid="qp-duration" /></Field>
          </div>
          <Field label="Title (optional)"><Input value={f.title} onChange={set("title")} placeholder="Auto: Subject — Exam Year" data-testid="qp-title" /></Field>
          <Field label="Question paper (PDF, max 5 MB)"><Input type="file" accept="application/pdf" onChange={(e) => setFile(e.target.files?.[0] || null)} data-testid="qp-file" /></Field>
          <Field label="Answer key / solutions (optional PDF)"><Input type="file" accept="application/pdf" onChange={(e) => setSol(e.target.files?.[0] || null)} data-testid="qp-solution-file" /></Field>
          <Button disabled={busy} className="bg-indigo-600" data-testid="qp-submit">{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}{busy ? "Uploading…" : "Upload"}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function SolutionUpload({ paper, onDone }) {
  const [busy, setBusy] = useState(false);
  const pick = async (e) => {
    setBusy(true);
    try { await api.put(`/question-papers/${paper.id}/solution`, { solution_url: await uploadPdf(e.target.files?.[0]) }); toast.success("Answer key added"); onDone(); }
    catch (err) { toast.error(err.response ? errMsg(err) : err.message); } finally { setBusy(false); e.target.value = ""; }
  };
  return (
    <label className="inline-flex cursor-pointer items-center gap-1 rounded-full border border-dashed border-indigo-300 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-50" data-testid={`qp-add-solution-${paper.id}`}>
      {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <KeyRound className="h-3.5 w-3.5" />} Add answer key
      <input type="file" accept="application/pdf" className="hidden" onChange={pick} />
    </label>
  );
}

function PaperCard({ x, manage, onToggle, onRemove, onDone }) {
  return (
    <div className={`surface flex flex-col gap-3 p-4 transition-colors ${x.practised ? "border-emerald-200 bg-emerald-50/40" : ""}`} data-testid={`qp-card-${x.id}`}>
      <div className="flex items-start gap-3">
        <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-indigo-50 text-indigo-600"><FileText className="h-5 w-5" /></div>
        <div className="min-w-0 flex-1">
          <div className="truncate font-semibold text-[#1e1b4b]" title={x.title}>{x.exam} · {x.year}</div>
          <div className="text-xs text-slate-500">{x.group_name}</div>
        </div>
        {x.practised && <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-700" data-testid={`qp-practised-badge-${x.id}`}>Practised</span>}
      </div>
      <div className="flex flex-wrap gap-3 text-xs text-slate-500">
        {x.max_marks && <span className="flex items-center gap-1"><Award className="h-3.5 w-3.5" />{x.max_marks} marks</span>}
        {x.duration_min && <span className="flex items-center gap-1"><Clock className="h-3.5 w-3.5" />{[Math.floor(x.duration_min / 60) && `${Math.floor(x.duration_min / 60)}h`, x.duration_min % 60 && `${x.duration_min % 60}m`].filter(Boolean).join(" ")}</span>}
        <span className={x.solution_url ? "text-emerald-600" : ""}>{x.solution_url ? "Answer key available" : "No answer key yet"}</span>
      </div>
      <div className="mt-auto flex flex-wrap gap-2">
        <a href={assetUrl(x.file_url)} download={x.file_name || `${x.title}.pdf`} data-testid={`qp-download-${x.id}`}><Button size="sm" variant="outline" className="h-8"><Download className="mr-1 h-3.5 w-3.5" />Download</Button></a>
        <Button size="sm" variant="outline" className="h-8" onClick={() => printPdf(x.file_url)} data-testid={`qp-print-${x.id}`}><Printer className="mr-1 h-3.5 w-3.5" />Print</Button>
        {x.solution_url && <a href={assetUrl(x.solution_url)} target="_blank" rel="noreferrer" data-testid={`qp-solution-${x.id}`}><Button size="sm" variant="outline" className="h-8 border-emerald-200 text-emerald-700"><KeyRound className="mr-1 h-3.5 w-3.5" />Answer key</Button></a>}
        {!manage && <Button size="sm" variant={x.practised ? "outline" : "default"} className={`h-8 ${x.practised ? "" : "bg-indigo-600"}`} onClick={() => onToggle(x)} data-testid={`qp-practise-${x.id}`}>
          {x.practised ? <><Circle className="mr-1 h-3.5 w-3.5" />Undo</> : <><CheckCircle2 className="mr-1 h-3.5 w-3.5" />Mark practised</>}</Button>}
        {manage && !x.solution_url && <SolutionUpload paper={x} onDone={onDone} />}
        {manage && <Button size="sm" variant="ghost" className="h-8 text-rose-600" onClick={() => onRemove(x)} data-testid={`qp-remove-${x.id}`}><Trash2 className="h-3.5 w-3.5" /></Button>}
      </div>
    </div>
  );
}

export default function QuestionPapers() {
  const cf = useChildFilter();
  const [flt, setFlt] = useState({ group_id: "", subject: "", year: "", exam: "" });
  useEffect(() => { setFlt({ group_id: "", subject: "", year: "", exam: "" }); }, [cf.childId]);
  const qs = new URLSearchParams(Object.entries({ ...flt, student_id: cf.isParent ? cf.childId : "" }).filter(([, v]) => v)).toString();
  const { data, mutate } = useApi(cf.ready ? `/question-papers${qs ? `?${qs}` : ""}` : null);
  if (!data) return <Loader />;
  const manage = data.can_manage;
  const bySubject = data.papers.reduce((m, x) => ((m[x.subject] = m[x.subject] || []).push(x), m), {});
  const toggle = async (x) => {
    try { await api.post(`/question-papers/${x.id}/practised`, { student_id: data.student?.id, done: !x.practised }); mutate(); } catch (e) { toast.error(errMsg(e)); }
  };
  const remove = async (x) => {
    if (!window.confirm(`Remove "${x.title}"?`)) return;
    try { await api.delete(`/question-papers/${x.id}`); toast.success("Removed"); mutate(); } catch (e) { toast.error(errMsg(e)); }
  };
  const pct = data.stats.total ? Math.round((100 * data.stats.practised) / data.stats.total) : 0;
  const F = (k, label, opts) => (
    <select className={sel} value={flt[k]} onChange={(e) => setFlt({ ...flt, [k]: e.target.value })} data-testid={`qp-filter-${k}`}>
      <option value="">{label}</option>{opts.map((o) => (typeof o === "string" ? <option key={o}>{o}</option> : <option key={o.id} value={o.id}>{o.name}</option>))}
    </select>
  );
  return (
    <div data-testid="question-papers-page">
      <PageHeader eyebrow="Exam prep" title="Question papers" subtitle={manage ? "Past papers with answer keys for every class and subject. Students and parents see the papers for their own class." : `Previous years' papers for ${data.student?.name ? `${data.student.name.split(" ")[0]}'s` : "your"} subjects — practise, then check the answer key.`}
        actions={manage && <UploadDialog groups={data.groups} examTypes={data.exam_types} onDone={mutate} />} />
      <ChildFilter f={cf} />
      <div className="mb-5 flex flex-wrap items-center gap-2" data-testid="qp-filters">
        {manage && F("group_id", "All classes / courses", data.groups)}
        {F("subject", "All subjects", data.filters.subjects)}
        {F("year", "All years", data.filters.years)}
        {F("exam", "All exams", data.filters.exams)}
        {Object.values(flt).some(Boolean) && <Button size="sm" variant="ghost" onClick={() => setFlt({ group_id: "", subject: "", year: "", exam: "" })} data-testid="qp-clear">Clear</Button>}
        {!manage && <div className="ml-auto flex items-center gap-3 rounded-full border border-indigo-100 bg-white px-4 py-1.5 text-sm" data-testid="qp-progress">
          <span className="text-slate-500">Practised</span><b className="text-[#1e1b4b]">{data.stats.practised}/{data.stats.total}</b>
          <span className="h-1.5 w-24 overflow-hidden rounded-full bg-slate-100"><span className="block h-full rounded-full bg-emerald-500 transition-[width]" style={{ width: `${pct}%` }} /></span>
        </div>}
      </div>
      {data.papers.length === 0 ? <Empty text="No question papers match these filters" testid="qp-empty" /> : Object.entries(bySubject).map(([sub, list]) => (
        <Panel key={sub} title={`${sub} · ${list.length} paper${list.length > 1 ? "s" : ""}`} className="mb-5" testid={`qp-subject-${sub.replace(/\s+/g, "-").toLowerCase()}`}>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{list.map((x) => <PaperCard key={x.id} x={x} manage={manage} onToggle={toggle} onRemove={remove} onDone={mutate} />)}</div>
        </Panel>
      ))}
    </div>
  );
}
