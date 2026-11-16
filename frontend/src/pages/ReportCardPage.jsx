import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, Printer, Sparkles, Loader2, Save } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Loader, Panel, StatusPill } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import ReportSheet from "@/components/ReportSheet";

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
        <div className={canEdit ? "xl:col-span-2" : "mx-auto max-w-4xl"}><ReportSheet c={c} /></div>
        {canEdit && <RemarkEditor c={c} reload={mutate} />}
      </div>
    </div>
  );
}
