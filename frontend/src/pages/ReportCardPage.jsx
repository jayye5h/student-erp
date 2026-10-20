import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, Printer, Sparkles, Loader2, Save } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Loader, Panel, StatusPill } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

function Sheet({ c }) {
  const exams = c.subjects[0]?.exams || [];
  const icse = c.format === "ICSE";
  return (
    <div className="print-area border-2 border-[#1e1b4b] bg-white p-6 text-slate-900 shadow-xl sm:p-8" data-testid="report-card-sheet">
      <div className="border-b-2 border-[#1e1b4b] pb-4 text-center">
        <div className="font-display text-2xl font-extrabold uppercase tracking-wide text-[#1e1b4b]">{c.institution?.name}</div>
        <div className="text-xs">{c.institution?.address || c.institution?.city} · Affiliated to {c.institution?.board}</div>
        {c.institution?.motto && <div className="text-xs italic">“{c.institution.motto}”</div>}
        <div className="mt-3 inline-block bg-[#1e1b4b] px-4 py-1 text-sm font-bold uppercase tracking-widest text-white">{icse ? "Progress Report" : "Record of Academic Performance"} · {c.academic_year}</div>
      </div>
      <div className="mt-4 grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-3">
        {[["Student", c.student_name], ["Admission no.", c.admission_no], ["Class", `${c.grade}-${c.section}`], ["Roll no.", c.roll_no], ["Date of birth", c.dob], ["Parent", c.parent_name]].map(([l, v]) => <div key={l}><span className="text-slate-500">{l}: </span><b>{v}</b></div>)}
      </div>
      <div className="mt-5 overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="bg-indigo-50">
              <th className="border border-slate-400 p-2 text-left">Subject</th>
              {exams.map((e) => <th key={e.exam} className="border border-slate-400 p-2">{e.exam}<div className="text-[10px] font-normal">/{e.max}</div></th>)}
              <th className="border border-slate-400 p-2">%</th>
              <th className="border border-slate-400 p-2">{icse ? "Result" : "Grade"}</th>
            </tr>
          </thead>
          <tbody>
            {c.subjects.map((s) => (
              <tr key={s.subject}>
                <td className="border border-slate-400 p-2 font-medium">{s.subject}</td>
                {s.exams.map((e) => <td key={e.exam} className="border border-slate-400 p-2 text-center">{e.absent ? "AB" : e.marks ?? "—"}</td>)}
                <td className="border border-slate-400 p-2 text-center">{s.percentage ?? "—"}</td>
                <td className={`border border-slate-400 p-2 text-center font-bold ${s.grade === "E" || s.result === "Fail" ? "text-rose-600" : ""}`}>{icse ? s.result : s.grade}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-5">
        {[["Overall", `${c.overall.percentage ?? "—"}%`], [icse ? "Result" : "Grade", icse ? c.overall.result : c.overall.grade], ["CGPA", c.overall.cgpa ?? "—"], ["Rank", c.rank ? `${c.rank}/${c.class_size}` : "—"], ["Attendance", `${c.attendance?.percentage ?? "—"}%`]].map(([l, v]) => (
          <div key={l} className="border border-slate-400 p-2 text-center"><div className="text-[10px] uppercase text-slate-500">{l}</div><div className="font-display text-lg font-extrabold">{v}</div></div>
        ))}
      </div>
      {c.incomplete_subjects?.length > 0 && <div className="no-print mt-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800" data-testid="rc-incomplete-warning">Marks missing for: {c.incomplete_subjects.join(", ")} — percentages use only the exams entered so far.</div>}
      <div className="mt-4 border border-slate-400 p-3 text-sm"><div className="mb-1 text-[10px] font-bold uppercase text-slate-500">Class teacher's remarks</div>{c.ai_remark || c.teacher_remark || "—"}</div>
      {!icse && <div className="mt-3 text-[10px] text-slate-500">Grading: A1 91-100 · A2 81-90 · B1 71-80 · B2 61-70 · C1 51-60 · C2 41-50 · D 33-40 · E below 33 (needs improvement)</div>}
      <div className="mt-10 flex justify-between text-xs"><span>Class teacher: {c.class_teacher}</span><span>Parent</span><span>Principal</span></div>
    </div>
  );
}

function RemarkEditor({ c, reload }) {
  const [t, setT] = useState(c.teacher_remark || "");
  const [a, setA] = useState(c.ai_remark || "");
  const [busy, setBusy] = useState(false);
  useEffect(() => { setA(c.ai_remark || ""); }, [c.ai_remark]);
  const save = async () => {
    try {
      await api.patch(`/report-cards/${c.id}`, { teacher_remark: t, ai_remark: a });
      toast.success("Remarks saved");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const gen = async () => {
    setBusy(true);
    try {
      await api.post(`/report-cards/${c.id}/ai-remark`);
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Panel title="Remarks" className="no-print" testid="remark-editor">
      <label className="text-xs text-slate-500">Teacher notes (fed to AI)</label>
      <Textarea data-testid="teacher-remark-input" value={t} onChange={(e) => setT(e.target.value)} className="mb-3 mt-1" />
      <label className="flex items-center gap-1 text-xs text-violet-700"><Sparkles className="h-3 w-3" /> Final remark printed on the card (editable)</label>
      <Textarea data-testid="ai-remark-input" value={a} onChange={(e) => setA(e.target.value)} className="mt-1 min-h-[120px] border-violet-200" />
      <div className="mt-3 flex gap-2">
        <Button data-testid="ai-remark-btn" onClick={gen} disabled={busy} className="bg-violet-600 hover:bg-violet-700">{busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Sparkles className="mr-2 h-4 w-4" />} Draft with AI</Button>
        <Button data-testid="remark-save-btn" onClick={save} variant="outline"><Save className="mr-2 h-4 w-4" /> Save</Button>
      </div>
      <p className="mt-2 text-[10px] text-slate-400">AI drafts from marks, attendance and your notes — review before publishing.</p>
    </Panel>
  );
}

export default function ReportCardPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { has } = useAuth();
  const { data: c, mutate, error } = useApi(`/report-cards/${id}`);
  if (error) return <div className="text-slate-500" data-testid="rc-not-found">Report card not found.</div>;
  if (!c) return <Loader />;
  const canEdit = has("institution_admin", "principal", "teacher");
  return (
    <div>
      <div className="no-print mb-4 flex flex-wrap items-center justify-between gap-3">
        <button onClick={() => navigate(-1)} className="inline-flex items-center gap-1 text-sm text-indigo-600" data-testid="rc-back-btn"><ArrowLeft className="h-4 w-4" /> Back</button>
        <div className="flex items-center gap-2"><StatusPill status={c.status} testid="rc-status" /><Button data-testid="rc-print-btn" variant="outline" onClick={() => window.print()}><Printer className="mr-2 h-4 w-4" /> Print</Button></div>
      </div>
      <div className={`grid gap-6 ${canEdit ? "xl:grid-cols-3" : ""}`}>
        <div className={canEdit ? "xl:col-span-2" : "mx-auto max-w-4xl"}><Sheet c={c} /></div>
        {canEdit && <RemarkEditor c={c} reload={mutate} />}
      </div>
    </div>
  );
}
