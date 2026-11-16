import { useState, useMemo } from "react";
import { toast } from "sonner";
import { Plus, Trash2, Megaphone, CheckCheck } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, Field, fmtDate } from "@/components/common";
import { AttachmentInput, AttachmentList } from "@/components/Attachments";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const AUD_LABEL = { all: "Everyone", staff: "Staff", parents: "All parents", students: "All students", grade: "Grades", section: "Sections" };

function NewCircular({ cfg, isTeacher, scope, onDone }) {
  const [open, setOpen] = useState(false);
  const blank = { title: "", content: "", from_date: "", to_date: "", audience: isTeacher ? "section" : "all", target_ids: [] };
  const [f, setF] = useState(blank);
  const [attachments, setAttachments] = useState([]);
  const audiences = isTeacher ? ["grade", "section"] : ["all", "staff", "parents", "students", "grade", "section"];
  const allGrades = cfg.grades.map((g) => [g.id, g.name]);
  const allSecs = cfg.sortedSections.map((s) => [s.id, cfg.sectionLabel(s.id)]);
  const gradeTargets = isTeacher && scope ? allGrades.filter(([id]) => scope.gradeIds.includes(id)) : allGrades;
  const secTargets = isTeacher && scope ? allSecs.filter(([id]) => scope.secIds.includes(id)) : allSecs;
  const targets = f.audience === "grade" ? gradeTargets : f.audience === "section" ? secTargets : [];
  const submit = async () => {
    try {
      await api.post("/circulars", { ...f, attachments });
      toast.success("Circular published");
      setOpen(false); setF(blank); setAttachments([]); onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-circular-btn" className="rounded-xl bg-indigo-600"><Plus className="mr-2 h-4 w-4" /> New circular</Button></DialogTrigger>
      <DialogContent className="max-w-xl">
        <DialogHeader><DialogTitle>Publish circular</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Title"><Input data-testid="circular-title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label="Content"><Textarea data-testid="circular-content" value={f.content} onChange={(e) => setF({ ...f, content: e.target.value })} className="min-h-[120px]" /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="From (optional)"><Input data-testid="circular-from" type="date" value={f.from_date} onChange={(e) => setF({ ...f, from_date: e.target.value })} /></Field>
            <Field label="To (optional)"><Input data-testid="circular-to" type="date" value={f.to_date} onChange={(e) => setF({ ...f, to_date: e.target.value })} /></Field>
          </div>
          <Field label="Audience"><Select value={f.audience} onValueChange={(v) => setF({ ...f, audience: v, target_ids: [] })}><SelectTrigger data-testid="circular-audience"><SelectValue /></SelectTrigger><SelectContent>{audiences.map((a) => <SelectItem key={a} value={a}>{AUD_LABEL[a]}</SelectItem>)}</SelectContent></Select></Field>
          {targets.length > 0 && (
            <div className="flex flex-wrap gap-3 rounded-lg border border-indigo-50 p-3">
              {targets.map(([v, l]) => <label key={v} className="flex items-center gap-1.5 text-xs"><Switch checked={f.target_ids.includes(v)} onCheckedChange={(c) => setF({ ...f, target_ids: c ? [...f.target_ids, v] : f.target_ids.filter((x) => x !== v) })} data-testid={`circular-target-${v}`} />{l}</label>)}
            </div>
          )}
          <Field label="Attachments"><AttachmentInput attachments={attachments} setAttachments={setAttachments} testid="circular-attach" /></Field>
          <Button data-testid="circular-submit" onClick={submit} disabled={!f.title || !f.content} className="bg-indigo-600">Publish</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function CircularCard({ c, cfg, canManage, canDelete, mine, reload }) {
  const del = async () => {
    if (!window.confirm("Delete this circular?")) return;
    try { await api.delete(`/circulars/${c.id}`); toast.success("Deleted"); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  const markRead = async () => {
    try { await api.post(`/circulars/${c.id}/read`); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  const audLabel = c.audience === "grade" ? `Grades: ${c.target_ids.map(cfg.gradeName).join(", ")}`
    : c.audience === "section" ? `Sections: ${c.target_ids.map(cfg.sectionLabel).join(", ")}` : AUD_LABEL[c.audience];
  return (
    <Panel testid={`circular-${c.id}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="font-display text-sm font-bold text-[#1e1b4b]">{c.title}</div>
          <div className="text-xs text-slate-500">{c.author} · {fmtDate(c.published_at)} · {audLabel}</div>
        </div>
        <div className="flex items-center gap-2">
          {canManage && <span className="text-[11px] text-slate-400" data-testid={`circular-reads-${c.id}`}>{c.read_count} read</span>}
          {canDelete && <button onClick={del} data-testid={`circular-del-${c.id}`} className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 className="h-4 w-4" /></button>}
        </div>
      </div>
      <p className="mt-2 whitespace-pre-wrap text-sm text-slate-600">{c.content}</p>
      {(c.from_date || c.to_date) && <div className="mt-1 text-[11px] text-slate-400">Valid {c.from_date || "…"} → {c.to_date || "…"}</div>}
      <AttachmentList attachments={c.attachments} testid={`circular-attach-${c.id}`} />
      {!canManage && (
        <div className="mt-3">
          {mine ? null : c.read ? <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600" data-testid={`circular-readmark-${c.id}`}><CheckCheck className="h-3.5 w-3.5" /> Read</span>
            : <Button size="sm" variant="outline" data-testid={`circular-markread-${c.id}`} onClick={markRead}>Mark as read</Button>}
        </div>
      )}
    </Panel>
  );
}

export default function Circulars() {
  const { cfg: raw, isLoading, sortedSections, sectionLabel, subjectName, gradeName } = useConfig();
  const cfg = raw ? { ...raw, sortedSections, sectionLabel, subjectName, gradeName } : null;
  const { has, user } = useAuth();
  const isAdmin = has("institution_admin", "principal", "vice_principal", "campus_admin");
  const isTeacher = has("teacher") && !isAdmin;
  const canCreate = isAdmin || isTeacher;
  const canManage = isAdmin;
  const scope = useMemo(() => {
    if (!raw || !isTeacher) return null;
    const asg = (raw.assignments || []).filter((a) => a.teacher_id === user?.user_id);
    const classSecs = (raw.sections || []).filter((s) => s.class_teacher_id === user?.user_id).map((s) => s.id);
    const secIds = [...new Set([...asg.map((a) => a.section_id), ...classSecs])];
    const gradeIds = [...new Set(secIds.map((id) => (raw.sections.find((s) => s.id === id) || {}).grade_id).filter(Boolean))];
    return { secIds, gradeIds };
  }, [raw, isTeacher, user]);
  const { data, mutate } = useApi("/circulars");
  if (isLoading || !cfg) return <Loader />;
  return (
    <div>
      <PageHeader eyebrow="Communication" title={<span className="inline-flex items-center gap-2"><Megaphone className="h-5 w-5 text-indigo-500" /> Circulars & notices</span>}
        subtitle={canCreate ? "Publish notices to the right audience and track who has read them." : "Notices and circulars from the institution."}
        actions={canCreate && <NewCircular cfg={cfg} isTeacher={isTeacher} scope={scope} onDone={mutate} />} />
      {!data ? <Loader /> : data.length === 0 ? <Empty text="No circulars yet" testid="circulars-empty" /> : (
        <div className="grid gap-4 lg:grid-cols-2" data-testid="circulars-list">
          {data.map((c) => <CircularCard key={c.id} c={c} cfg={cfg} canManage={canManage} canDelete={canManage || c.author_id === user?.user_id} mine={c.author_id === user?.user_id} reload={mutate} />)}
        </div>
      )}
    </div>
  );
}
