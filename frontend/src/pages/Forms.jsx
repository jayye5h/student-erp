import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { useState, useEffect } from "react";
import { toast } from "sonner";
import { FileText, Check, X, Stamp } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, Field, StatusPill, fmtDateTime } from "@/components/common";
import { AttachmentInput, AttachmentList } from "@/components/Attachments";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

function NewRequest({ types, onDone, studentId = "" }) {
  const [open, setOpen] = useState(false);
  const { data: students } = useApi(open ? "/students" : null);
  const [f, setF] = useState({ student_id: studentId, type: types[0], details: "" });
  useEffect(() => { setF((x) => ({ ...x, student_id: studentId })); }, [studentId]);
  const submit = async () => {
    try {
      await api.post("/forms/requests", f);
      toast.success("Request submitted");
      setOpen(false); setF({ student_id: studentId, type: types[0], details: "" }); onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-form-btn" className="bg-indigo-600"><FileText className="mr-1 h-4 w-4" /> Request a document</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Request a certificate / letter</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Student"><Select value={f.student_id} onValueChange={(v) => setF({ ...f, student_id: v })}><SelectTrigger data-testid="form-student"><SelectValue placeholder="Select student" /></SelectTrigger><SelectContent>{(students || []).map((s) => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Document type"><Select value={f.type} onValueChange={(v) => setF({ ...f, type: v })}><SelectTrigger data-testid="form-type"><SelectValue /></SelectTrigger><SelectContent>{types.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Reason / details"><Textarea data-testid="form-details" value={f.details} onChange={(e) => setF({ ...f, details: e.target.value })} placeholder="Why do you need this document?" /></Field>
          <Button data-testid="form-submit" onClick={submit} disabled={!f.student_id} className="bg-indigo-600">Submit request</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function IssueDialog({ req, onDone }) {
  const [open, setOpen] = useState(false);
  const [att, setAtt] = useState([]);
  const issue = async () => {
    if (!att.length) return toast.error("Attach or link the issued document");
    try {
      await api.post(`/forms/requests/${req.id}/action`, { action: "issue", document_url: att[0].url, remark: "Issued" });
      toast.success("Document issued"); setOpen(false); onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button size="sm" data-testid={`form-issue-${req.id}`} className="bg-emerald-600"><Stamp className="mr-1 h-3.5 w-3.5" /> Issue</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Issue {req.type}</DialogTitle></DialogHeader>
        <p className="text-sm text-slate-500">Attach the signed {req.type} for {req.student_name}.</p>
        <AttachmentInput attachments={att} setAttachments={setAtt} testid="issue-doc" />
        <Button data-testid={`form-issue-confirm-${req.id}`} onClick={issue} className="bg-emerald-600">Mark as issued</Button>
      </DialogContent>
    </Dialog>
  );
}

function RequestCard({ r, canManage, onDone }) {
  const act = async (action) => {
    const remark = action === "reject" ? window.prompt("Reason for rejection:", "") : "";
    if (action === "reject" && remark === null) return;
    try { await api.post(`/forms/requests/${r.id}/action`, { action, remark }); toast.success("Updated"); onDone(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="surface p-4" data-testid={`form-req-${r.id}`}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="font-semibold text-[#1e1b4b]">{r.type}</div>
          <div className="text-xs text-slate-500">{r.student_name} · requested by {r.requested_by} · {fmtDateTime(r.created_at)}</div>
        </div>
        <StatusPill status={r.status} testid={`form-status-${r.id}`} />
      </div>
      {r.details && <p className="mt-2 text-sm text-slate-600">{r.details}</p>}
      {r.document_url && <AttachmentList attachments={[{ name: `${r.type} (issued)`, url: r.document_url }]} testid={`form-doc-${r.id}`} />}
      {canManage && (
        <div className="mt-3 flex flex-wrap gap-2">
          {r.status === "Pending" && <><Button size="sm" data-testid={`form-approve-${r.id}`} onClick={() => act("approve")} className="bg-indigo-600"><Check className="mr-1 h-3.5 w-3.5" /> Approve</Button>
            <Button size="sm" variant="outline" data-testid={`form-reject-${r.id}`} onClick={() => act("reject")} className="text-rose-600"><X className="mr-1 h-3.5 w-3.5" /> Reject</Button></>}
          {r.status === "Approved" && <IssueDialog req={r} onDone={onDone} />}
        </div>
      )}
    </div>
  );
}

export default function Forms() {
  const { has } = useAuth();
  const canManage = has("institution_admin", "principal", "campus_admin", "vice_principal");
  const [status, setStatus] = useState("");
  const { data: raw, mutate } = useApi(`/forms/requests${status ? `?status=${status}` : ""}`);
  const cf = useChildFilter();
  if (!raw) return <Loader />;
  const data = cf.isParent && cf.childId ? { ...raw, requests: raw.requests.filter((r) => r.student_id === cf.childId) } : raw;
  return (
    <div>
      <PageHeader eyebrow="Documents & Forms" title="Certificate & form requests"
        subtitle={canManage ? "Review requests from families and issue signed documents." : "Request bonafide, character and authority letters, and track their status."}
        actions={<div className="flex items-center gap-2">
          <Select value={status || "all"} onValueChange={(v) => setStatus(v === "all" ? "" : v)}>
            <SelectTrigger data-testid="form-status-filter" className="h-10 w-40 bg-white"><SelectValue placeholder="All statuses" /></SelectTrigger>
            <SelectContent><SelectItem value="all">All statuses</SelectItem>{["Pending", "Approved", "Issued", "Rejected"].map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent>
          </Select>
          <NewRequest types={data.types} onDone={mutate} studentId={cf.childId} />
        </div>} />
      <ChildFilter f={cf} />
      {data.requests.length === 0 ? <Empty text="No requests yet" testid="forms-empty" /> : (
        <div className="grid gap-3 lg:grid-cols-2" data-testid="forms-list">
          {data.requests.map((r) => <RequestCard key={r.id} r={r} canManage={canManage} onDone={mutate} />)}
        </div>
      )}
    </div>
  );
}
