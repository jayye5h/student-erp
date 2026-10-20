import { useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, Sparkles, Loader2, GraduationCap, Save } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { Loader, Panel, StatusPill, Field, fmtDateTime, Empty } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { CustomAnswers } from "@/components/AdmissionForm";

const DOC_STATUS = ["Pending", "Submitted", "Verified", "Rejected"];

function Actions({ lead, meta, reload, sections }) {
  const [stage, setStage] = useState("");
  const [section, setSection] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const move = async () => {
    try {
      const { data } = await api.post(`/admissions/leads/${lead.id}/stage`, { stage });
      toast.success(`Moved to ${stage}${data.auto_offered ? ` · auto-offer sent to ${data.auto_offered}` : ""}`);
      setStage("");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const enrol = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/admissions/leads/${lead.id}/enrol`, { section_id: section || null });
      toast.success(`Enrolled · ${data.admission_no}`);
      navigate(`/app/students/${data.id}`);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  if (lead.stage === "Enrolled") return <Panel title="Enrolled"><Link to={`/app/students/${lead.student_id}`} className="font-semibold text-indigo-600" data-testid="view-enrolled-student">Open student profile →</Link></Panel>;
  return (
    <Panel title="Actions" testid="applicant-actions">
      <Field label="Move to stage">
        <div className="flex gap-2">
          <Select value={stage} onValueChange={setStage}>
            <SelectTrigger data-testid="stage-select"><SelectValue placeholder="Choose stage" /></SelectTrigger>
            <SelectContent>{[...meta.stages, ...meta.side_stages].filter((s) => s !== "Enrolled" && s !== lead.stage).map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent>
          </Select>
          <Button data-testid="stage-move-btn" onClick={move} disabled={!stage}>Move</Button>
        </div>
      </Field>
      {["Offer", "Accepted"].includes(lead.stage) && (
        <div className="mt-5 rounded-xl bg-emerald-50 p-4">
          <div className="mb-2 text-sm font-semibold text-emerald-800">Enrol this applicant</div>
          <Select value={section} onValueChange={setSection}>
            <SelectTrigger data-testid="enrol-section-select" className="bg-white"><SelectValue placeholder="Auto-assign section" /></SelectTrigger>
            <SelectContent>{sections.map((s) => <SelectItem key={s.id} value={s.id}>{s.label}</SelectItem>)}</SelectContent>
          </Select>
          <Button data-testid="enrol-btn" onClick={enrol} disabled={busy} className="mt-3 w-full bg-emerald-600 hover:bg-emerald-700">
            {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <GraduationCap className="mr-2 h-4 w-4" />} Enrol & create student ID
          </Button>
        </div>
      )}
    </Panel>
  );
}

function Scores({ lead, reload }) {
  const [t, setT] = useState(lead.test_score ?? "");
  const [i, setI] = useState(lead.interview_score ?? "");
  const [busy, setBusy] = useState(false);
  const save = async () => {
    await api.patch(`/admissions/leads/${lead.id}`, { test_score: t === "" ? null : Number(t), interview_score: i === "" ? null : Number(i) }).catch((e) => toast.error(errMsg(e)));
    toast.success("Scores saved");
    reload();
  };
  const ai = async () => {
    setBusy(true);
    try {
      await api.post(`/admissions/leads/${lead.id}/ai-score`);
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Panel title="Evaluation" testid="applicant-scores">
      <div className="grid grid-cols-2 gap-3">
        <Field label="Entrance test (0-100)"><Input data-testid="test-score-input" type="number" value={t} onChange={(e) => setT(e.target.value)} /></Field>
        <Field label="Interview (0-100)"><Input data-testid="interview-score-input" type="number" value={i} onChange={(e) => setI(e.target.value)} /></Field>
      </div>
      <div className="mt-3 flex items-center justify-between">
        <span className="text-sm text-slate-600">Composite (60/40): <b data-testid="composite-score">{lead.composite_score ?? "—"}</b></span>
        <Button size="sm" variant="outline" onClick={save} data-testid="save-scores-btn"><Save className="mr-1 h-3 w-3" /> Save</Button>
      </div>
      <div className="mt-4 rounded-xl border border-violet-200 bg-violet-50/60 p-4">
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-2 text-sm font-semibold text-violet-800"><Sparkles className="h-4 w-4" /> AI lead score</span>
          <span data-testid="ai-lead-score" className="font-display text-2xl font-extrabold text-violet-700">{lead.ai_score ?? "—"}</span>
        </div>
        {lead.ai_reason && <p className="mt-2 text-xs text-violet-900/80" data-testid="ai-lead-reason">{lead.ai_reason}</p>}
        <Button size="sm" data-testid="ai-score-btn" onClick={ai} disabled={busy} className="mt-3 bg-violet-600 hover:bg-violet-700">{busy ? <Loader2 className="mr-1 h-3 w-3 animate-spin" /> : <Sparkles className="mr-1 h-3 w-3" />} {lead.ai_score != null ? "Re-score" : "Score with AI"}</Button>
        <p className="mt-2 text-[10px] text-violet-700/70">Advisory only — decisions remain with admission staff.</p>
      </div>
    </Panel>
  );
}

function Documents({ lead, reload }) {
  const setDoc = async (idx, status) => {
    const docs = lead.documents.map((d, i) => (i === idx ? { ...d, status } : d));
    await api.patch(`/admissions/leads/${lead.id}`, { documents: docs }).catch((e) => toast.error(errMsg(e)));
    reload();
  };
  const done = lead.documents.filter((d) => d.status === "Verified").length;
  return (
    <Panel title={`Documents · ${done}/${lead.documents.length} verified`} testid="applicant-documents">
      {lead.documents.map((d, i) => (
        <div key={d.name} className="flex items-center justify-between border-b border-indigo-50 py-2 text-sm last:border-0">
          <span>{d.name}</span>
          <Select value={d.status} onValueChange={(v) => setDoc(i, v)}>
            <SelectTrigger className="h-8 w-32 text-xs" data-testid={`doc-status-${i}`}><SelectValue /></SelectTrigger>
            <SelectContent>{DOC_STATUS.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent>
          </Select>
        </div>
      ))}
    </Panel>
  );
}

function Timeline({ lead }) {
  const h = lead.stage_history || [];
  return (
    <Panel title="Applicant timeline" testid="applicant-timeline">
      <ol className="relative ml-2 border-l-2 border-indigo-100">
        {h.map((s, i) => {
          const next = h[i + 1]?.at ? new Date(h[i + 1].at) : new Date();
          const days = Math.max(0, Math.round((next - new Date(s.at)) / 86400000));
          return (
            <li key={i} className="mb-4 ml-4">
              <span className={`absolute -left-[7px] mt-1 h-3 w-3 rounded-full ${i === h.length - 1 ? "bg-indigo-600" : "bg-indigo-300"}`} />
              <div className="text-sm font-semibold">{s.stage} <span className={`ml-2 text-xs font-normal ${days > 5 ? "text-rose-600" : "text-slate-400"}`}>{days}d in stage</span></div>
              <div className="text-xs text-slate-500">{fmtDateTime(s.at)} · {s.by}{s.note ? ` · ${s.note}` : ""}</div>
            </li>
          );
        })}
      </ol>
    </Panel>
  );
}

function Remarks({ lead, reload }) {
  const [t, setT] = useState("");
  const add = async () => {
    await api.post(`/admissions/leads/${lead.id}/remarks`, { text: t });
    setT("");
    reload();
  };
  return (
    <Panel title="Staff remarks" testid="applicant-remarks">
      <div className="flex gap-2"><Textarea data-testid="remark-input" value={t} onChange={(e) => setT(e.target.value)} placeholder="Add a remark…" className="min-h-[40px]" /><Button data-testid="remark-add-btn" onClick={add} disabled={!t}>Add</Button></div>
      <div className="mt-3 space-y-2">{(lead.remarks || []).map((r, i) => <div key={i} className="rounded-lg bg-slate-50 p-2 text-sm">{r.text}<div className="text-[10px] text-slate-400">{r.by} · {fmtDateTime(r.at)}</div></div>)}</div>
    </Panel>
  );
}

export default function ApplicantDetail() {
  const { id } = useParams();
  const { data: lead, mutate } = useApi(`/admissions/leads/${id}`);
  const { data: meta } = useApi("/admissions/meta");
  const { gradeName, sectionLabel, cfg } = useConfig();
  if (!lead || !meta || !cfg) return <Loader />;
  const sections = cfg.sections.filter((s) => s.grade_id === lead.grade_id).map((s) => ({ id: s.id, label: sectionLabel(s.id) }));
  const prev = lead.previous_school || {};
  return (
    <div>
      <Link to="/app/admissions" className="mb-4 inline-flex items-center gap-1 text-sm text-indigo-600" data-testid="back-to-pipeline"><ArrowLeft className="h-4 w-4" /> Pipeline</Link>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="font-mono-ui text-xs text-indigo-600">{lead.ref}</div>
          <h1 className="text-3xl font-extrabold text-[#1e1b4b]" data-testid="applicant-name">{lead.student_name}</h1>
          <div className="text-sm text-slate-500">{[gradeName(lead.grade_id), `DOB ${lead.dob}`, lead.gender, `Source: ${lead.source}`, `Counsellor: ${lead.assigned_to}`].filter(Boolean).join(" · ")}</div>
        </div>
        <StatusPill status={lead.stage} testid="applicant-stage" />
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Panel title="Family & previous school" testid="applicant-family">
            <div className="grid gap-3 text-sm sm:grid-cols-2">
              <div><div className="text-xs text-slate-500">Parent / guardian</div>{lead.parent_name}</div>
              <div><div className="text-xs text-slate-500">Contact</div>{lead.parent_mobile} {lead.parent_email && `· ${lead.parent_email}`}</div>
              <div><div className="text-xs text-slate-500">Previous school</div>{prev.school || "—"} {prev.board && `(${prev.board})`}</div>
              <div><div className="text-xs text-slate-500">Last class</div>{prev.last_class || "—"}</div>
              <div className="sm:col-span-2"><div className="text-xs text-slate-500">Linked siblings in school</div>{lead.siblings.length ? lead.siblings.map((s) => <Link key={s.id} className="mr-3 text-indigo-600" to={`/app/students/${s.id}`}>{s.name} ({s.admission_no})</Link>) : "None"}</div>
            </div>
          </Panel>
          <CustomAnswers answers={lead.custom} />
          <div className="grid gap-6 md:grid-cols-2"><Documents lead={lead} reload={mutate} /><Timeline lead={lead} /></div>
          <Panel title="Communication history" testid="applicant-comms">
            {lead.communications.length === 0 ? <Empty /> : lead.communications.map((c) => (
              <div key={c.id} className="border-b border-indigo-50 py-2 text-sm last:border-0"><span className="mr-2 rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-bold uppercase text-indigo-700">{c.channel}</span>{c.message}<div className="text-[10px] text-slate-400">{fmtDateTime(c.created_at)} · {c.status}</div></div>
            ))}
          </Panel>
        </div>
        <div className="space-y-6">
          <Actions lead={lead} meta={meta} reload={mutate} sections={sections} />
          <Scores lead={lead} reload={mutate} />
          <Remarks lead={lead} reload={mutate} />
        </div>
      </div>
    </div>
  );
}
