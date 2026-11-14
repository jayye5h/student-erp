import { useState } from "react";
import { toast } from "sonner";
import { LifeBuoy } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { PageHeader, Panel, Loader, Empty, Field, StatusPill, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

export default function Support() {
  const { data, mutate } = useApi("/support/tickets");
  const [f, setF] = useState({ title: "", description: "", priority: "Medium" });
  const submit = async () => {
    try {
      await api.post("/support/tickets", f);
      toast.success("Ticket raised with Biglyp");
      setF({ title: "", description: "", priority: "Medium" });
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <div>
      <PageHeader eyebrow="Help" title="Biglyp support" subtitle="Raise an issue with the Biglyp team and track its progress." />
      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title={<span className="flex items-center gap-2"><LifeBuoy className="h-4 w-4" /> New ticket</span>} testid="support-new">
          <div className="grid gap-3">
            <Field label="Subject"><Input data-testid="ticket-title-input" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
            <Field label="Details"><Textarea data-testid="ticket-desc-input" rows={4} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
            <Field label="Priority"><Select value={f.priority} onValueChange={(v) => setF({ ...f, priority: v })}><SelectTrigger data-testid="ticket-priority-select"><SelectValue /></SelectTrigger>
              <SelectContent>{["Low", "Medium", "High", "Critical"].map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent></Select></Field>
            <Button onClick={submit} disabled={!f.title.trim()} className="bg-indigo-600" data-testid="ticket-submit-btn">Raise ticket</Button>
          </div>
        </Panel>
        <Panel className="lg:col-span-2" title="My tickets" testid="support-list">
          {!data ? <Loader /> : data.length === 0 ? <Empty text="No tickets yet" /> : data.map((t) => (
            <div key={t.id} className="border-b border-indigo-50 py-2.5 text-sm last:border-0" data-testid={`my-ticket-${t.id}`}>
              <div className="flex items-center justify-between gap-2"><b>{t.number} · {t.title}</b><StatusPill status={t.status} /></div>
              <div className="text-xs text-slate-500">{t.priority}{t.escalated ? " · escalated" : ""} · SLA {fmtDateTime(t.sla_due)}{t.overdue ? " · overdue" : ""}{t.assignee ? ` · ${t.assignee}` : ""}</div>
              {t.comments.map((c, i) => <div key={i} className="mt-1 rounded bg-slate-50 px-2 py-1 text-xs"><b>{c.by}:</b> {c.text}</div>)}
            </div>
          ))}
        </Panel>
      </div>
    </div>
  );
}
