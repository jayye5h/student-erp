import { useState, useEffect } from "react";
import { toast } from "sonner";
import { Save, RotateCcw, Trash2, CheckCircle2, Circle } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Panel, Loader, Field, Empty } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const SERIES = { admission_no: "Admission number", student_id: "Student ID", staff_id: "Staff ID", tc: "Transfer certificate", certificate: "Certificates", receipt: "Fee receipt", invoice: "Invoice" };

export function NumberingPanel() {
  const { data, mutate } = useApi("/numbering");
  const [f, setF] = useState(null);
  useEffect(() => {
    if (data) setF(data.numbering);
  }, [data]);
  if (!data || !f) return <Loader />;
  const save = async () => {
    try {
      await api.put("/numbering", { numbering: f });
      toast.success("Numbering formats saved");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title="Document numbering" testid="numbering-panel" action={<Button size="sm" onClick={save} className="bg-indigo-600" data-testid="numbering-save-btn"><Save className="mr-1 h-3.5 w-3.5" /> Save</Button>}>
      <p className="mb-3 text-xs text-slate-500">Use {"{CODE}"} (institution code), {"{YYYY}"} / {"{YY}"} (year) and {"{SEQ:4}"} (running number, 4 digits).</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {Object.entries(SERIES).map(([k, l]) => (
          <Field key={k} label={l}>
            <Input data-testid={`numbering-${k}-input`} value={f[k] || ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
            <div className="mt-1 font-mono-ui text-[11px] text-slate-400" data-testid={`numbering-${k}-preview`}>e.g. {data.preview[k]}</div>
          </Field>
        ))}
      </div>
    </Panel>
  );
}

function CertTemplate({ t, reload }) {
  const [f, setF] = useState({ title: t.title, body: t.body });
  const save = async () => {
    try {
      await api.put(`/certificates/templates/${t.type}`, f);
      toast.success(`${f.title} saved`);
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const reset = async () => {
    await api.delete(`/certificates/templates/${t.type}`);
    toast.success("Reset to default");
    reload();
  };
  return (
    <div className="border-b border-indigo-50 py-3 last:border-0" data-testid={`cert-template-${t.type}`}>
      <div className="mb-2 flex items-center gap-2">
        <Input className="h-8 max-w-xs font-semibold" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} data-testid={`cert-title-${t.type}`} />
        {t.customised && <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] text-indigo-600">customised</span>}
        <div className="ml-auto flex gap-1">
          {t.customised && <Button size="sm" variant="ghost" onClick={reset} data-testid={`cert-reset-${t.type}`}><RotateCcw className="h-3.5 w-3.5" /></Button>}
          <Button size="sm" onClick={save} className="bg-indigo-600" data-testid={`cert-save-${t.type}`}><Save className="h-3.5 w-3.5" /></Button>
        </div>
      </div>
      <Textarea rows={4} className="text-xs" value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} data-testid={`cert-body-${t.type}`} />
    </div>
  );
}

export function CertTemplatesPanel() {
  const { data, mutate } = useApi("/certificates/templates");
  return (
    <Panel title="Certificate templates" testid="cert-templates-panel">
      <p className="mb-2 text-xs text-slate-500">Placeholders: {"{{student_name}} {{parent_name}} {{admission_no}} {{apaar_id}} {{dob}} {{class}} {{academic_year}} {{institution}} {{purpose}} {{details}} {{date}}"}</p>
      {!data ? <Loader /> : data.map((t) => <CertTemplate key={`${t.type}-${t.customised}`} t={t} reload={mutate} />)}
    </Panel>
  );
}

export function CommTemplatesPanel() {
  const { data, mutate } = useApi("/comm-templates");
  const [f, setF] = useState({ event: "attendance.absent", language: "en", body: "", enabled: true });
  useEffect(() => {
    if (data) setF((x) => (x.body ? x : { ...x, body: data.suggested[x.event] || "" }));
  }, [data]);
  if (!data) return <Loader />;
  const save = async () => {
    try {
      await api.post("/comm-templates", f);
      toast.success("Template saved");
      setF({ ...f, body: "" });
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const del = async (id) => {
    await api.delete(`/comm-templates/${id}`);
    mutate();
  };
  const toggle = async (t) => {
    await api.post("/comm-templates", { event: t.event, language: t.language, body: t.body, enabled: !t.enabled }).catch((e) => toast.error(errMsg(e)));
    mutate();
  };
  return (
    <Panel title="Message templates" testid="comm-templates-panel">
      <div className="mb-4 grid gap-2 rounded-xl bg-indigo-50/40 p-3 md:grid-cols-[1fr_140px]">
        <Field label="Event">
          <Select value={f.event} onValueChange={(v) => setF({ ...f, event: v, body: data.suggested[v] || f.body })}><SelectTrigger data-testid="comm-event-select"><SelectValue /></SelectTrigger>
            <SelectContent>{Object.entries(data.events).map(([k, c]) => <SelectItem key={k} value={k}>{c} · {k}</SelectItem>)}</SelectContent></Select>
        </Field>
        <Field label="Language">
          <Select value={f.language} onValueChange={(v) => setF({ ...f, language: v })}><SelectTrigger data-testid="comm-lang-select"><SelectValue /></SelectTrigger>
            <SelectContent>{Object.entries(data.languages).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent></Select>
        </Field>
        <div className="md:col-span-2">
          <Textarea rows={3} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} placeholder="Message text" data-testid="comm-body-input" />
          <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500">
            <span>Variables: {data.variables.map((v) => `{{${v}}}`).join(" ")}</span>
            <Button size="sm" onClick={save} disabled={!f.body.trim()} className="bg-indigo-600" data-testid="comm-save-btn"><Save className="mr-1 h-3.5 w-3.5" /> Save template</Button>
          </div>
        </div>
      </div>
      {data.templates.length === 0 ? <Empty text="No custom templates — built-in messages are used" /> : data.templates.map((t) => (
        <div key={t.id} className="flex items-start gap-3 border-b border-indigo-50 py-2 text-sm last:border-0" data-testid={`comm-row-${t.event}-${t.language}`}>
          <div className="min-w-0 flex-1"><div className="text-xs font-semibold text-indigo-700">{t.category} · {t.event} · {data.languages[t.language]}</div><div className="text-slate-700">{t.body}</div></div>
          <Switch checked={t.enabled} onCheckedChange={() => toggle(t)} data-testid={`comm-toggle-${t.event}-${t.language}`} />
          <button onClick={() => del(t.id)} className="rounded p-1 text-slate-400 hover:text-rose-600" aria-label="Delete" data-testid={`comm-del-${t.event}-${t.language}`}><Trash2 className="h-4 w-4" /></button>
        </div>
      ))}
    </Panel>
  );
}

export function GoLivePanel() {
  const { data, mutate } = useApi("/go-live");
  const { has } = useAuth();
  if (!data) return <Loader />;
  const confirm = async () => {
    try {
      await api.post("/go-live/confirm");
      toast.success("Readiness confirmed");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title={`Go-live checklist · ${data.status}`} testid="golive-panel" action={has("institution_admin") && !data.admin_ready && <Button size="sm" onClick={confirm} className="bg-emerald-600" data-testid="golive-confirm-btn">Confirm we are ready</Button>}>
      {data.checklist.map((c) => <div key={c.item} className="flex items-center gap-2 py-1 text-sm">{c.done ? <CheckCircle2 className="h-4 w-4 text-emerald-500" /> : <Circle className="h-4 w-4 text-slate-300" />} {c.item}</div>)}
      <p className="mt-2 text-xs text-slate-500">Biglyp marks the institution Live once every item is complete.</p>
    </Panel>
  );
}
