import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { FileBadge, Printer } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { Panel, Loader, Empty, Field, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const TYPES = [["bonafide", "Bonafide"], ["character", "Character"], ["conduct", "Conduct"], ["sports", "Sports"], ["achievement", "Achievement"], ["authority_letter", "Authority letter"], ["transfer", "Transfer certificate"]];
const LANGS = [["en", "English"], ["hi", "Hindi"], ["mr", "Marathi"], ["gu", "Gujarati"], ["bn", "Bengali"], ["ta", "Tamil"], ["te", "Telugu"], ["kn", "Kannada"]];

function IssueDialog({ sid, onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ type: "bonafide", purpose: "", details: "" });
  const submit = async () => {
    try {
      await api.post("/certificates", { student_id: sid, ...f });
      toast.success("Certificate issued");
      setOpen(false);
      setF({ type: "bonafide", purpose: "", details: "" });
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button size="sm" className="bg-indigo-600" data-testid="issue-cert-btn"><FileBadge className="mr-1 h-4 w-4" /> Issue certificate</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Issue certificate</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Type"><Select value={f.type} onValueChange={(v) => setF({ ...f, type: v })}><SelectTrigger data-testid="cert-type-select"><SelectValue /></SelectTrigger>
            <SelectContent>{TYPES.map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent></Select></Field>
          <Field label={f.type === "transfer" ? "Reason for leaving" : "Purpose"}><Input data-testid="cert-purpose-input" value={f.purpose} onChange={(e) => setF({ ...f, purpose: e.target.value })} placeholder="e.g. passport application" /></Field>
          {["sports", "achievement", "authority_letter"].includes(f.type) && <Field label={f.type === "authority_letter" ? "Authorised person" : "Event / achievement"}><Input data-testid="cert-details-input" value={f.details} onChange={(e) => setF({ ...f, details: e.target.value })} /></Field>}
          <Button onClick={submit} className="bg-indigo-600" data-testid="cert-submit-btn">Issue</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function CertificatesPanel({ sid, canIssue }) {
  const { data, mutate } = useApi(`/certificates?student_id=${sid}`);
  return (
    <Panel title="Certificates" testid="student-certificates" action={canIssue && <IssueDialog sid={sid} onDone={mutate} />}>
      {!data ? <Loader /> : data.length === 0 ? <Empty text="No certificates issued" /> : data.map((c) => (
        <div key={c.id} className="flex items-center justify-between border-b border-indigo-50 py-2 text-sm last:border-0" data-testid={`cert-row-${c.id}`}>
          <div><b>{c.title}</b> <span className="font-mono-ui text-xs text-slate-500">{c.number}</span><div className="text-xs text-slate-400">{fmtDate(c.issued_on)} · {c.issued_by}</div></div>
          <Link to={`/app/certificates/${c.id}`} className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600" data-testid={`cert-print-${c.id}`}><Printer className="h-3.5 w-3.5" /> View / print</Link>
        </div>
      ))}
    </Panel>
  );
}

export function ConsentPanel({ sid }) {
  const { data: s, mutate } = useApi(`/students/${sid}`);
  if (!s) return <Loader />;
  const out = s.comm_opt_out || [];
  const save = async (patch) => {
    try {
      await api.patch(`/students/${sid}/consent`, { comm_opt_out: out, preferred_language: s.preferred_language || "en", ...patch });
      toast.success("Communication preferences saved");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title="Communication preferences" testid="consent-panel">
      <div className="space-y-2 text-sm">
        {[["sms", "SMS alerts"], ["email", "Email"], ["whatsapp", "WhatsApp"]].map(([k, l]) => (
          <label key={k} className="flex items-center gap-2"><Checkbox data-testid={`consent-${k}`} checked={!out.includes(k)} onCheckedChange={(v) => save({ comm_opt_out: v ? out.filter((x) => x !== k) : [...out, k] })} /> {l}</label>
        ))}
        <Field label="Preferred language for messages">
          <Select value={s.preferred_language || "en"} onValueChange={(v) => save({ preferred_language: v })}><SelectTrigger data-testid="consent-language"><SelectValue /></SelectTrigger>
            <SelectContent>{LANGS.map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent></Select>
        </Field>
        <p className="text-xs text-slate-400">In-app notices are always delivered. {s.consent_updated && `Last changed by ${s.consent_updated.by}.`}</p>
      </div>
    </Panel>
  );
}
