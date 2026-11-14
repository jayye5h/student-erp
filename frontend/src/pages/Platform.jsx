import { useState } from "react";
import { toast } from "sonner";
import { Building2, CheckCircle2, Circle, Plus, Globe2, Users } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { PageHeader, StatCard, Panel, Loader, StatusPill, Field, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { AdmissionFormBuilder } from "@/components/AdmissionForm";
import { TenantCRM, Prospects, Tickets, Invoices, fmtInr } from "@/components/OpsCRM";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

const TYPES = ["School", "College", "University", "Coaching Institute", "Vocational Institute"];

function TenantConfig({ t, reload }) {
  const setType = async (type) => {
    try {
      await api.patch(`/platform/tenants/${t.id}/type`, { type });
      toast.success(`Institution type set to ${type}`);
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog>
      <DialogTrigger asChild><Button size="sm" variant="outline" data-testid={`tenant-configure-${t.id}`}>Configure</Button></DialogTrigger>
      <DialogContent className="max-h-[85vh] max-w-4xl overflow-y-auto">
        <DialogHeader><DialogTitle>Configure {t.name}</DialogTitle></DialogHeader>
        <Field label="Institution type (coaching institutes get courses & batches)">
          <Select value={t.type} onValueChange={setType}><SelectTrigger data-testid={`tenant-type-edit-${t.id}`} className="w-64"><SelectValue /></SelectTrigger>
            <SelectContent>{TYPES.map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent></Select>
        </Field>
        <TenantCRM t={t} reload={reload} />
        <AdmissionFormBuilder tenantId={t.id} />
      </DialogContent>
    </Dialog>
  );
}

const EMPTY = { name: "", type: "School", board: "CBSE", city: "", code: "", spoc_name: "", spoc_email: "", spoc_mobile: "", admin_name: "", admin_email: "", admin_password: "" };

function NewTenant({ onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState(EMPTY);
  const set = (k) => (e) => setF({ ...f, [k]: e.target ? e.target.value : e });
  const submit = async () => {
    try {
      await api.post("/platform/tenants", { ...f, admin_password: f.admin_password || null });
      toast.success("Institution created — onboarding started");
      setOpen(false);
      setF(EMPTY);
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-tenant-btn" className="rounded-xl bg-indigo-600"><Plus className="mr-2 h-4 w-4" /> Onboard institution</Button></DialogTrigger>
      <DialogContent className="max-w-2xl">
        <DialogHeader><DialogTitle>Onboard a new institution</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Institution name"><Input data-testid="tenant-name-input" value={f.name} onChange={set("name")} /></Field>
          <Field label="Short code (SMS sender ID)"><Input data-testid="tenant-code-input" value={f.code} onChange={set("code")} placeholder="e.g. GISPUN" /></Field>
          <Field label="Type">
            <Select value={f.type} onValueChange={set("type")}><SelectTrigger data-testid="tenant-type-select"><SelectValue /></SelectTrigger>
              <SelectContent>{TYPES.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent></Select>
          </Field>
          <Field label="Board / affiliation">
            <Select value={f.board} onValueChange={set("board")}><SelectTrigger data-testid="tenant-board-select"><SelectValue /></SelectTrigger>
              <SelectContent>{["CBSE", "ICSE", "State Board", "IB", "IGCSE", "University-affiliated", "Autonomous", "None"].map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent></Select>
          </Field>
          <Field label="City"><Input data-testid="tenant-city-input" value={f.city} onChange={set("city")} /></Field>
          <Field label="SPOC name"><Input data-testid="tenant-spoc-name-input" value={f.spoc_name} onChange={set("spoc_name")} /></Field>
          <Field label="SPOC email"><Input value={f.spoc_email} onChange={set("spoc_email")} /></Field>
          <Field label="SPOC mobile"><Input value={f.spoc_mobile} onChange={set("spoc_mobile")} /></Field>
          <Field label="Institution admin name"><Input data-testid="tenant-admin-name-input" value={f.admin_name} onChange={set("admin_name")} /></Field>
          <Field label="Institution admin email"><Input data-testid="tenant-admin-email-input" value={f.admin_email} onChange={set("admin_email")} /></Field>
          <Field label="Admin password (optional — Google sign-in works without)"><Input data-testid="tenant-admin-password-input" type="password" value={f.admin_password} onChange={set("admin_password")} /></Field>
        </div>
        <Button data-testid="tenant-submit-btn" onClick={submit} disabled={!f.name || !f.code || !f.admin_email || !f.admin_name} className="mt-2 bg-indigo-600">Create institution</Button>
      </DialogContent>
    </Dialog>
  );
}

function TenantCard({ t, reload }) {
  const act = async (status) => {
    try {
      await api.patch(`/platform/tenants/${t.id}/status`, { status });
      toast.success("Status updated");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <div className="surface p-5" data-testid={`tenant-card-${t.id}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 font-display text-lg font-bold text-[#1e1b4b]"><Building2 className="h-4 w-4 text-indigo-500" /> {t.name}</div>
          <div className="text-xs text-slate-500">{[t.type, t.board !== "None" && t.board, t.city, t.code].filter(Boolean).join(" · ")} · since {fmtDate(t.created_at)}</div>
        </div>
        <div className="flex gap-2"><StatusPill status={t.status} testid={`tenant-status-${t.id}`} /><StatusPill status={`KYC: ${t.kyc_status}`} /></div>
      </div>
      <div className="mt-4 flex items-center gap-3 text-xs text-slate-500"><Progress value={t.progress} className="h-2 flex-1" /> {t.progress}% ready</div>
      <div className="mt-4 grid gap-1.5 sm:grid-cols-2">
        {t.checklist.map((c) => (
          <div key={c.item} className="flex items-center gap-2 text-xs">{c.done ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" /> : <Circle className="h-3.5 w-3.5 text-slate-300" />} {c.item}</div>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-indigo-50 pt-4">
        <span className="mr-auto text-xs text-slate-500">{t.students} students · {t.users} users</span>
        <TenantConfig t={t} reload={reload} />
        {t.kyc_status !== "Verified" && <Button size="sm" variant="outline" data-testid={`tenant-verify-${t.id}`} onClick={() => act("Verified")}>Verify KYC</Button>}
        {t.status !== "Live" && <Button size="sm" data-testid={`tenant-golive-${t.id}`} disabled={t.progress < 100} onClick={() => act("Live")} className="bg-emerald-600 hover:bg-emerald-700">Mark live</Button>}
      </div>
    </div>
  );
}

export default function Platform() {
  const { data: stats } = useApi("/platform/stats");
  const { data, mutate } = useApi("/platform/tenants");
  return (
    <div>
      <PageHeader eyebrow="Biglyp operations" title="Institution CRM & onboarding" subtitle="Prospects, KYC, agreements, subscriptions, support and the go-live checklist." actions={<NewTenant onDone={mutate} />} />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-6">
        <StatCard testid="ops-stat-tenants" label="Institutions" value={stats?.tenants} icon={Building2} hint={stats && Object.entries(stats.by_status).map(([k, v]) => `${v} ${k}`).join(" · ")} />
        <StatCard testid="ops-stat-live" label="Live" value={stats?.live} icon={Globe2} tone="emerald" />
        <StatCard testid="ops-stat-kyc" label="KYC pending" value={stats?.kyc_pending} icon={Building2} tone="amber" />
        <StatCard testid="ops-stat-prospects" label="Open prospects" value={stats?.prospects} icon={Users} tone="violet" />
        <StatCard testid="ops-stat-tickets" label="Open tickets" value={stats?.open_tickets} icon={Users} tone="rose" hint={stats && `${stats.overdue_tickets} past SLA`} />
        <StatCard testid="ops-stat-mrr" label="Live recurring fees" value={stats ? fmtInr(stats.mrr) : undefined} icon={Globe2} tone="sky" hint={stats && `${stats.unpaid_invoices} unpaid invoices`} />
      </div>
      <Tabs defaultValue="institutions">
        <TabsList className="mb-4 bg-white p-1">{[["institutions", "Institutions"], ["prospects", "Prospects"], ["tickets", "Support tickets"], ["billing", "Billing"]].map(([v, l]) => <TabsTrigger key={v} value={v} data-testid={`ops-tab-${v}`}>{l}</TabsTrigger>)}</TabsList>
        <TabsContent value="institutions">{!data ? <Loader /> : <div className="grid gap-4 xl:grid-cols-2">{data.map((t) => <TenantCard key={t.id} t={t} reload={mutate} />)}</div>}</TabsContent>
        <TabsContent value="prospects"><Prospects /></TabsContent>
        <TabsContent value="tickets"><Tickets /></TabsContent>
        <TabsContent value="billing"><Invoices /></TabsContent>
      </Tabs>
      <Panel className="mt-6" title="Note"><p className="text-sm text-slate-500">Biglyp Ops sees institution-level metadata only. Student records stay inside each institution.</p></Panel>
    </div>
  );
}
