import { useState } from "react";
import { toast } from "sonner";
import { Plus, ArrowUpCircle } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { Panel, Loader, Empty, Field, StatusPill, fmtDate, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Checkbox } from "@/components/ui/checkbox";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

export const SERVICES = ["Admissions", "SIS", "Fees", "Career Hub", "Fee Financing", "Wellbeing", "Full ERP"];
const STAGES = ["New", "Contacted", "Demo", "Proposal", "Won", "Lost"];
const TYPES = ["School", "College", "University", "Coaching Institute", "Vocational Institute"];
const inr = (n) => `₹${Number(n || 0).toLocaleString("en-IN")}`;

function Pick({ value, onChange, items, testid, className = "" }) {
  return (
    <Select value={value} onValueChange={onChange}><SelectTrigger data-testid={testid} className={className}><SelectValue /></SelectTrigger>
      <SelectContent>{items.map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent></Select>
  );
}

function Services({ value, onChange, tid }) {
  return (
    <div className="flex flex-wrap gap-3">{SERVICES.map((s) => (
      <label key={s} className="flex items-center gap-1.5 text-xs"><Checkbox data-testid={`${tid}-svc-${s.replace(/\s/g, "-")}`} checked={value.includes(s)} onCheckedChange={(c) => onChange(c ? [...value, s] : value.filter((x) => x !== s))} />{s}</label>
    ))}</div>
  );
}

export function TenantCRM({ t, reload }) {
  const [f, setF] = useState({
    spoc: { name: "", email: "", mobile: "", designation: "", ...(t.spoc || {}) },
    subscription: (t.subscription || []).filter((s) => SERVICES.includes(s)),
    compliance: { dpdpa: false, rte: false, ugc_aicte: false, notes: "", ...(t.compliance || {}) },
    agreement: { status: "Not sent", signatory: "", signed_on: "", ...(t.agreement || {}) },
    billing: { setup_fee: 0, monthly_fee: 0, cycle: "Monthly", ...(t.billing || {}) },
    data_import: t.data_import || "Pending", comm_tested: !!t.comm_tested, fee_test_done: !!t.fee_test_done,
  });
  const set = (k, sub) => (v) => setF({ ...f, [k]: sub ? { ...f[k], [sub]: v?.target ? v.target.value : v } : v });
  const save = async () => {
    try {
      await api.patch(`/platform/tenants/${t.id}/crm`, f);
      toast.success("Institution CRM saved");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const invoice = async () => {
    const amount = window.prompt("Invoice amount (₹):", f.billing.monthly_fee || "");
    if (!amount) return;
    try {
      await api.post(`/platform/tenants/${t.id}/invoices`, { kind: "Recurring", amount: Number(amount), period: new Date().toISOString().slice(0, 7) });
      toast.success("Invoice generated");
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <div className="grid gap-3 rounded-xl border border-indigo-100 p-4" data-testid={`tenant-crm-${t.id}`}>
      <div className="text-sm font-bold text-[#1e1b4b]">CRM, compliance & billing</div>
      <div className="grid gap-2 sm:grid-cols-4">
        {["name", "designation", "email", "mobile"].map((k) => <Field key={k} label={`SPOC ${k}`}><Input data-testid={`crm-spoc-${k}`} value={f.spoc[k]} onChange={set("spoc", k)} /></Field>)}
      </div>
      <Field label="Biglyp services subscribed"><Services value={f.subscription} onChange={set("subscription")} tid="crm" /></Field>
      <div className="flex flex-wrap gap-4 text-xs">{[["dpdpa", "DPDPA"], ["rte", "RTE"], ["ugc_aicte", "UGC / AICTE"]].map(([k, l]) => (
        <label key={k} className="flex items-center gap-1.5"><Checkbox data-testid={`crm-compliance-${k}`} checked={f.compliance[k]} onCheckedChange={set("compliance", k)} />{l} compliant</label>
      ))}</div>
      <div className="grid gap-2 sm:grid-cols-3">
        <Field label="Agreement"><Pick value={f.agreement.status} onChange={set("agreement", "status")} items={["Not sent", "Sent", "Signed"]} testid="crm-agreement-status" /></Field>
        <Field label="Signatory"><Input data-testid="crm-agreement-signatory" value={f.agreement.signatory} onChange={set("agreement", "signatory")} /></Field>
        <Field label="Signed on"><Input type="date" data-testid="crm-agreement-date" value={f.agreement.signed_on} onChange={set("agreement", "signed_on")} /></Field>
        <Field label="Setup fee (₹)"><Input type="number" data-testid="crm-setup-fee" value={f.billing.setup_fee} onChange={set("billing", "setup_fee")} /></Field>
        <Field label="Recurring fee (₹)"><Input type="number" data-testid="crm-monthly-fee" value={f.billing.monthly_fee} onChange={set("billing", "monthly_fee")} /></Field>
        <Field label="Billing cycle"><Pick value={f.billing.cycle} onChange={set("billing", "cycle")} items={["Monthly", "Quarterly", "Annual"]} testid="crm-cycle" /></Field>
        <Field label="Data import"><Pick value={f.data_import} onChange={set("data_import")} items={["Pending", "Done", "Not required"]} testid="crm-data-import" /></Field>
      </div>
      <div className="flex flex-wrap items-center gap-4 text-xs">
        <label className="flex items-center gap-2">Communication channel tested <Switch data-testid="crm-comm-tested" checked={f.comm_tested} onCheckedChange={set("comm_tested")} /></label>
        {f.subscription.includes("Fees") && <label className="flex items-center gap-2">Test transaction validated <Switch data-testid="crm-fee-test" checked={f.fee_test_done} onCheckedChange={set("fee_test_done")} /></label>}
        <div className="ml-auto flex gap-2">
          <Button size="sm" variant="outline" onClick={invoice} data-testid="crm-invoice-btn">Generate invoice</Button>
          <Button size="sm" onClick={save} className="bg-indigo-600" data-testid="crm-save-btn">Save CRM</Button>
        </div>
      </div>
    </div>
  );
}

const EMPTY_P = { name: "", type: "School", city: "", spoc_name: "", spoc_email: "", spoc_mobile: "", stage: "New", services: [], notes: "", next_follow_up: "" };

function ProspectDialog({ p, onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState(p || EMPTY_P);
  const set = (k) => (v) => setF({ ...f, [k]: v?.target ? v.target.value : v });
  const save = async () => {
    try {
      const { id, created_at, owner, ...body } = f;
      if (p) await api.put(`/platform/prospects/${p.id}`, body);
      else await api.post("/platform/prospects", body);
      toast.success("Prospect saved");
      setOpen(false);
      if (!p) setF(EMPTY_P);
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>{p ? <Button size="sm" variant="ghost" data-testid={`prospect-edit-${p.id}`}>Edit</Button> : <Button size="sm" className="bg-indigo-600" data-testid="new-prospect-btn"><Plus className="mr-1 h-4 w-4" /> Prospect</Button>}</DialogTrigger>
      <DialogContent className="max-w-xl">
        <DialogHeader><DialogTitle>{p ? "Edit prospect" : "New prospect"}</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Institution"><Input data-testid="prospect-name-input" value={f.name} onChange={set("name")} /></Field>
          <Field label="Type"><Pick value={f.type} onChange={set("type")} items={TYPES} testid="prospect-type-select" /></Field>
          <Field label="City"><Input value={f.city} onChange={set("city")} data-testid="prospect-city-input" /></Field>
          <Field label="Stage"><Pick value={f.stage} onChange={set("stage")} items={STAGES} testid="prospect-stage-select" /></Field>
          <Field label="SPOC name"><Input value={f.spoc_name} onChange={set("spoc_name")} data-testid="prospect-spoc-input" /></Field>
          <Field label="SPOC mobile"><Input value={f.spoc_mobile} onChange={set("spoc_mobile")} /></Field>
          <Field label="SPOC email"><Input value={f.spoc_email} onChange={set("spoc_email")} /></Field>
          <Field label="Next follow-up"><Input type="date" value={f.next_follow_up} onChange={set("next_follow_up")} /></Field>
          <div className="sm:col-span-2"><Field label="Interested in"><Services value={f.services} onChange={set("services")} tid="prospect" /></Field></div>
          <div className="sm:col-span-2"><Field label="Notes"><Textarea rows={2} value={f.notes} onChange={set("notes")} /></Field></div>
        </div>
        <Button onClick={save} disabled={!f.name} className="bg-indigo-600" data-testid="prospect-save-btn">Save</Button>
      </DialogContent>
    </Dialog>
  );
}

export function Prospects() {
  const { data, mutate } = useApi("/platform/prospects");
  return (
    <Panel title="Prospect pipeline" testid="prospects-panel" action={<ProspectDialog onDone={mutate} />}>
      {!data ? <Loader /> : data.length === 0 ? <Empty text="No prospects" /> : (
        <table className="w-full text-sm">
          <thead><tr className="text-left text-xs text-slate-500"><th className="py-1.5">Institution</th><th>SPOC</th><th>Stage</th><th>Follow-up</th><th /></tr></thead>
          <tbody>{data.map((p) => (
            <tr key={p.id} className="border-t border-indigo-50" data-testid={`prospect-row-${p.id}`}>
              <td className="py-2"><b>{p.name}</b><div className="text-xs text-slate-500">{p.type} · {p.city} · {p.services.join(", ")}</div></td>
              <td className="text-xs">{p.spoc_name}<div className="text-slate-400">{p.spoc_mobile}</div></td>
              <td><StatusPill status={p.stage} /></td>
              <td className="text-xs">{fmtDate(p.next_follow_up)}</td>
              <td className="text-right"><ProspectDialog p={p} onDone={mutate} /></td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </Panel>
  );
}

function TicketRow({ t, reload }) {
  const act = async (body) => {
    try {
      await api.patch(`/platform/tickets/${t.id}`, body);
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const comment = () => {
    const c = window.prompt("Reply to the institution:");
    if (c) act({ comment: c });
  };
  const assign = () => {
    const a = window.prompt("Assign to (team member):", t.assignee);
    if (a !== null) act({ assignee: a, status: t.status === "Open" ? "In Progress" : t.status });
  };
  return (
    <div className={`border-b border-indigo-50 py-2.5 text-sm last:border-0 ${t.overdue ? "bg-rose-50/40" : ""}`} data-testid={`ticket-row-${t.id}`}>
      <div className="flex flex-wrap items-center gap-2">
        <b>{t.number}</b> {t.title} <span className="text-xs text-slate-500">· {t.tenant_name}</span>
        <span className="ml-auto flex items-center gap-1.5"><StatusPill status={t.priority} />{t.escalated && <StatusPill status="Escalated" />}{t.overdue && <span className="text-xs font-semibold text-rose-600" data-testid={`ticket-overdue-${t.id}`}>SLA breached</span>}</span>
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
        SLA {fmtDateTime(t.sla_due)} · {t.assignee || "Unassigned"} · raised by {t.raised_by}
        <div className="ml-auto flex gap-1">
          <Pick value={t.status} onChange={(v) => act({ status: v })} items={["Open", "In Progress", "Resolved", "Closed"]} testid={`ticket-status-${t.id}`} className="h-7 w-32 text-xs" />
          <Button size="sm" variant="outline" className="h-7" onClick={assign} data-testid={`ticket-assign-${t.id}`}>Assign</Button>
          <Button size="sm" variant="outline" className="h-7" onClick={comment} data-testid={`ticket-reply-${t.id}`}>Reply</Button>
          {!t.escalated && <Button size="sm" variant="outline" className="h-7 text-rose-600" onClick={() => act({ escalate: true })} data-testid={`ticket-escalate-${t.id}`}><ArrowUpCircle className="h-3.5 w-3.5" /></Button>}
        </div>
      </div>
    </div>
  );
}

export function Tickets() {
  const { data, mutate } = useApi("/platform/tickets");
  return <Panel title="Support tickets" testid="tickets-panel">{!data ? <Loader /> : data.length === 0 ? <Empty text="No tickets" /> : data.map((t) => <TicketRow key={t.id} t={t} reload={mutate} />)}</Panel>;
}

export function Invoices() {
  const { data, mutate } = useApi("/platform/invoices");
  const mark = async (id, status) => {
    await api.patch(`/platform/invoices/${id}`, { status }).catch((e) => toast.error(errMsg(e)));
    mutate();
  };
  return (
    <Panel title="SaaS billing" testid="invoices-panel">
      {!data ? <Loader /> : data.length === 0 ? <Empty text="No invoices yet — generate one from an institution's Configure dialog" /> : data.map((i) => (
        <div key={i.id} className="flex items-center justify-between border-b border-indigo-50 py-2 text-sm last:border-0" data-testid={`invoice-row-${i.id}`}>
          <div><b className="font-mono-ui">{i.number}</b> · {i.tenant_name}<div className="text-xs text-slate-500">{i.kind} · {i.period} · {inr(i.amount)}</div></div>
          <div className="flex items-center gap-2"><StatusPill status={i.status} />{i.status === "Unpaid" && <Button size="sm" variant="outline" onClick={() => mark(i.id, "Paid")} data-testid={`invoice-paid-${i.id}`}>Mark paid</Button>}</div>
        </div>
      ))}
    </Panel>
  );
}

export const fmtInr = inr;
